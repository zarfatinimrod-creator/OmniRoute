"""The Telegram sender against a fake Bot API: one request per post, the limits kept, the
token never shown, a second run sends nothing."""
import io
import json
import unittest
import urllib.error
from unittest import mock

from tests.helpers import DAY, FAKE_CHAT, FAKE_TOKEN, TEMPLATE, WEEK, Case, row

ENV = {"DEALS_TELEGRAM_BOT_TOKEN": FAKE_TOKEN, "DEALS_TELEGRAM_CHAT": FAKE_CHAT}


class _Reply:
    def __init__(self, body: dict):
        self._raw = json.dumps(body).encode()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def read(self) -> bytes:
        return self._raw


class FakeTelegram:
    """Stands in for urllib.request.urlopen. `replies` are taken in order, then every call
    succeeds: "ok", an HTTP status with its body, or an exception to raise."""

    def __init__(self, *replies):
        self.requests, self.replies = [], list(replies)

    def __call__(self, request, timeout=None):
        self.requests.append(request)
        reply = self.replies.pop(0) if self.replies else "ok"
        if reply == "ok":
            return _Reply({"ok": True, "result": {"message_id": 100 + len(self.requests)}})
        if isinstance(reply, Exception):
            raise reply
        status, body = reply
        raise urllib.error.HTTPError(request.full_url, status, "error", {}, io.BytesIO(json.dumps(body).encode()))

    def bodies(self) -> list[dict]:
        return [json.loads(request.data.decode()) for request in self.requests]


def too_many(seconds: int):
    return 429, {"ok": False, "error_code": 429, "description": f"Too Many Requests: retry after {seconds}",
                 "parameters": {"retry_after": seconds}}


class Send(Case):
    def setUp(self):
        super().setUp()
        self.write_pool([row("8001", rating=5.0), row("8002", rating=4.9), row("8003", query="laptop stand")])
        self.plan()
        self.run_cli("links", "--file", str(self.write_links(["8001", "8002", "8003"])))

    def send(self, fake, *extra, env=ENV):
        with mock.patch("urllib.request.urlopen", fake), mock.patch("time.sleep") as sleep:
            code, shown, said = self.run_cli("send", "--date", DAY, *extra, env=env)
        return code, shown, said, [call.args[0] for call in sleep.call_args_list]

    def everything_written(self, *texts) -> str:
        return "".join(texts) + "".join(p.read_text(encoding="utf-8") for p in self.out_files())

    def test_one_request_per_post_to_the_channel_of_the_environment(self):
        fake = FakeTelegram()
        code, shown, said, slept = self.send(fake)
        self.assertEqual(code, 0)
        self.assertEqual([r.full_url for r in fake.requests], [f"https://api.telegram.org/bot{FAKE_TOKEN}/sendMessage"] * 3)
        self.assertEqual([r.get_method() for r in fake.requests], ["POST"] * 3)
        bodies = fake.bodies()
        self.assertEqual([b["chat_id"] for b in bodies], [FAKE_CHAT] * 3)
        self.assertEqual([b["disable_notification"] for b in bodies], [False, True, True])
        self.assertEqual([b["link_preview_options"] for b in bodies], [{"is_disabled": False}] * 3)
        self.assertTrue(all("parse_mode" not in b for b in bodies))
        for body, pid in zip(bodies, ["8001", "8002", "8003"]):
            self.assertTrue(body["text"].startswith("פרסומת | קישור שותפים של AliExpress"))
            self.assertTrue(body["text"].endswith(f"https://s.click.aliexpress.com/e/_fixture{pid}"))
        self.assertEqual(slept, [3, 3])  # at least 3 seconds between messages
        sent = [json.loads(line) for line in (self.out / "posted.jsonl").read_text(encoding="utf-8").splitlines()]
        self.assertEqual(sent, [{"date": DAY, "week": WEEK, "product_id": pid, "message_id": 101 + n}
                                for n, pid in enumerate(["8001", "8002", "8003"])])
        self.assertNotIn(FAKE_TOKEN, self.everything_written(shown, said))

    def test_no_preview_turns_the_link_preview_off(self):
        fake = FakeTelegram()
        self.send(fake, "--no-preview")
        self.assertEqual([b["link_preview_options"] for b in fake.bodies()], [{"is_disabled": True}] * 3)

    def test_a_second_run_sends_nothing(self):
        self.send(FakeTelegram())
        fake = FakeTelegram()
        code, shown, _, _ = self.send(fake)
        self.assertEqual(code, 0)
        self.assertEqual(fake.requests, [])
        self.assertEqual(len((self.out / "posted.jsonl").read_text(encoding="utf-8").splitlines()), 3)

    def test_a_run_that_died_part_way_resumes_silently_with_the_rest(self):
        code, _, _, _ = self.send(FakeTelegram("ok", (500, {"ok": False, "description": "Internal"})))
        self.assertEqual(code, 3)
        fake = FakeTelegram()
        self.assertEqual(self.send(fake)[0], 0)
        self.assertEqual([b["disable_notification"] for b in fake.bodies()], [True, True])
        self.assertEqual(len((self.out / "posted.jsonl").read_text(encoding="utf-8").splitlines()), 3)

    def test_a_rate_limit_is_waited_once_and_retried_once(self):
        fake = FakeTelegram(too_many(7))
        code, _, _, slept = self.send(fake)
        self.assertEqual(code, 0)
        self.assertEqual(len(fake.requests), 4)
        self.assertEqual(slept, [7, 3, 3])

    def test_a_second_rate_limit_stops_with_exit_3_and_no_loop(self):
        fake = FakeTelegram(too_many(7), too_many(7))
        code, shown, said, slept = self.send(fake)
        self.assertEqual(code, 3)
        self.assertEqual(len(fake.requests), 2)
        self.assertEqual(slept, [7])
        self.assertFalse((self.out / "posted.jsonl").exists())
        self.assertNotIn(FAKE_TOKEN, self.everything_written(shown, said))

    def test_a_long_wait_is_not_waited(self):
        fake = FakeTelegram(too_many(3600))
        code, _, _, slept = self.send(fake)
        self.assertEqual(code, 3)
        self.assertEqual(len(fake.requests), 1)
        self.assertEqual(slept, [])

    def test_the_token_is_in_no_output_whatever_fails(self):
        address = f"https://api.telegram.org/bot{FAKE_TOKEN}/sendMessage"
        failures = [
            (401, {"ok": False, "description": f"Unauthorized: bad token {FAKE_TOKEN}"}),
            urllib.error.URLError(f"cannot reach {address}"),
            TimeoutError(address),
            ValueError(address),
        ]
        for failure in failures:
            code, shown, said, _ = self.send(FakeTelegram(failure))
            self.assertEqual(code, 3, failure)
            self.assertNotIn(FAKE_TOKEN, self.everything_written(shown, said), failure)
            self.assertNotIn("bot1", shown + said)
        self.assertFalse((self.out / "posted.jsonl").exists())

    def test_an_answer_without_a_message_id_is_a_failure(self):
        class Odd(FakeTelegram):
            def __call__(self, request, timeout=None):
                self.requests.append(request)
                return _Reply({"ok": True, "result": {}})
        self.assertEqual(self.send(Odd())[0], 3)
        self.assertFalse((self.out / "posted.jsonl").exists())

    def test_dry_run_prints_the_posts_and_opens_no_connection(self):
        boom = mock.Mock(side_effect=AssertionError("network opened in a dry run"))
        code, shown, said, slept = self.send(boom, "--dry-run")
        self.assertEqual(code, 0)
        boom.assert_not_called()
        self.assertEqual(slept, [])
        self.assertIn("ריצה יבשה", shown)
        for post in self.posts():
            self.assertIn(post["title_he"], shown)
            self.assertIn(post["link"], shown)
            self.assertNotIn(post["listing_title"], shown)
        self.assertFalse((self.out / "posted.jsonl").exists())
        self.assertNotIn(FAKE_TOKEN, shown + said)

    def test_without_a_token_or_a_channel_the_run_is_refused_not_dry(self):
        """A run meant to post that cannot post is exit 2, so a scheduled run that lost its
        environment does not report success."""
        for env in ({}, {"DEALS_TELEGRAM_BOT_TOKEN": FAKE_TOKEN}, {"DEALS_TELEGRAM_CHAT": FAKE_CHAT},
                    {"DEALS_TELEGRAM_BOT_TOKEN": "  ", "DEALS_TELEGRAM_CHAT": FAKE_CHAT}):
            boom = mock.Mock(side_effect=AssertionError("network opened without a token and a channel"))
            code, shown, said, _ = self.send(boom, env=env)
            self.assertEqual(code, 2, env)
            boom.assert_not_called()
            self.assertEqual(shown, "")
            self.assertIn("סירוב", said)
            self.assertIn("DEALS_TELEGRAM_BOT_TOKEN", said)
            self.assertIn("DEALS_TELEGRAM_CHAT", said)
            self.assertNotIn(FAKE_TOKEN, shown + said)
        self.assertFalse((self.out / "posted.jsonl").exists())

    def test_a_dry_run_needs_no_token_and_no_channel(self):
        boom = mock.Mock(side_effect=AssertionError("network opened in a dry run"))
        code, shown, said, _ = self.send(boom, "--dry-run", env={})
        self.assertEqual(code, 0)
        boom.assert_not_called()
        self.assertIn("ריצה יבשה", shown)
        self.assertEqual(said, "")
        self.assertFalse((self.out / "posted.jsonl").exists())

    def test_a_token_or_channel_of_the_wrong_shape_is_refused_without_being_shown(self):
        for env in ({**ENV, "DEALS_TELEGRAM_BOT_TOKEN": "not-a-token-value"}, {**ENV, "DEALS_TELEGRAM_CHAT": "channel"}):
            boom = mock.Mock(side_effect=AssertionError)
            code, shown, said, _ = self.send(boom, env=env)
            self.assertEqual(code, 2)
            boom.assert_not_called()
            self.assertNotIn("not-a-token-value", shown + said)


class SendWithoutLinks(Case):
    def setUp(self):
        super().setUp()
        self.write_pool([row("8101", rating=5.0), row("8102", rating=4.9), row("8103", query="laptop stand")])
        self.plan()

    def send(self, fake, *extra, env=ENV):
        with mock.patch("urllib.request.urlopen", fake), mock.patch("time.sleep"):
            return self.run_cli("send", "--date", DAY, *extra, env=env)

    def test_a_post_without_a_link_is_not_sent(self):
        self.run_cli("links", "--file", str(self.write_links(["8101", "8103"])))
        fake = FakeTelegram()
        code, _, said = self.send(fake)
        self.assertEqual(code, 0)
        self.assertEqual(len(fake.requests), 2)
        self.assertFalse(any("8102" in body["text"] for body in fake.bodies()))
        self.assertIn("1 פוסטים בלי קישור שותפים", said)

    def test_with_no_link_at_all_nothing_is_sent_and_the_run_is_refused(self):
        fake = FakeTelegram()
        code, _, _ = self.send(fake)
        self.assertEqual(code, 2)
        self.assertEqual(fake.requests, [])

    def test_dry_run_marks_a_missing_link(self):
        code, shown, _ = self.send(mock.Mock(side_effect=AssertionError), "--dry-run")
        self.assertEqual(code, 0)
        self.assertEqual(shown.count("[אין עדיין מזהה שותפים: הקישור יתווסף לפני השליחה]"), 3)
        self.assertNotIn("https://", shown)

    def test_links_from_the_tracking_id_and_template_of_the_environment(self):
        env = {**ENV, "DEALS_AE_TRACKING_ID": "fixtureid77", "DEALS_AE_LINK_TEMPLATE": TEMPLATE}
        fake = FakeTelegram()
        code, shown, said = self.send(fake, env=env)
        self.assertEqual(code, 0)
        links = [body["text"].splitlines()[-1] for body in fake.bodies()]
        self.assertEqual(links[0], "https://s.click.aliexpress.com/x?k=fixtureid77"
                                   "&u=https%3A%2F%2Fwww.aliexpress.com%2Fitem%2F8101.html")
        self.assertEqual(len(links), 3)
        # The tracking id goes out only inside the links: not to the screen, not to a file.
        written = shown + said + "".join(p.read_text(encoding="utf-8") for p in self.out_files())
        self.assertNotIn("fixtureid77", written)

    def test_dry_run_hides_the_tracking_id(self):
        env = {"DEALS_AE_TRACKING_ID": "fixtureid77", "DEALS_AE_LINK_TEMPLATE": TEMPLATE}
        code, shown, said = self.send(mock.Mock(side_effect=AssertionError), "--dry-run", env=env)
        self.assertEqual(code, 0)
        self.assertNotIn("fixtureid77", shown + said)
        self.assertIn("https://s.click.aliexpress.com/x?k=***&u=https%3A%2F%2Fwww.aliexpress.com%2Fitem%2F8101.html", shown)

    def test_a_tracking_id_without_a_template_builds_no_link(self):
        env = {**ENV, "DEALS_AE_TRACKING_ID": "fixtureid77"}
        fake = FakeTelegram()
        self.assertEqual(self.send(fake, env=env)[0], 2)
        self.assertEqual(fake.requests, [])

    def test_a_template_that_leaves_aliexpress_is_refused(self):
        for template in ("https://example.com/?k={tracking_id}&u={url}", "http://s.click.aliexpress.com/?k={tracking_id}&u={url}",
                         "https://s.click.aliexpress.com/?u={url}", "{url}?k={tracking_id}"):
            env = {**ENV, "DEALS_AE_TRACKING_ID": "fixtureid77", "DEALS_AE_LINK_TEMPLATE": template}
            fake = FakeTelegram()
            code, shown, said = self.send(fake, env=env)
            self.assertEqual(code, 2, template)
            self.assertEqual(fake.requests, [])
            self.assertNotIn("fixtureid77", shown + said)


if __name__ == "__main__":
    unittest.main()
