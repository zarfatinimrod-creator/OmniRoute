"""Backlog 88 step 1: notify.send prints why a channel refused an alert, and never a secret."""

import contextlib
import io
import json
import os
import unittest
from unittest import mock

from aitrader import notify

TOPIC = "sekret-topic-xyz"
TOKEN = "987654:AAtokenSECRETvalue"
CHAT = "5550001234"
TITLE = "Title-not-to-leak"
BODY = "Body-not-to-leak"
NTFY = {"AITRADER_NTFY_TOPIC": TOPIC}
TELEGRAM = {"AITRADER_TELEGRAM_TOKEN": TOKEN, "AITRADER_TELEGRAM_CHAT": CHAT}


class _Reply:
    """Shaped like requests.Response: the url, the request and the body text all carry what a real reply carries."""

    def __init__(self, status, payload=None, ok=False):
        self.status_code, self.ok, self._payload = status, ok, payload
        self.url = f"https://api.telegram.org/bot{TOKEN}/sendMessage?topic={TOPIC}&chat_id={CHAT}"
        self.request = mock.Mock(url=self.url, body=f"{TOPIC} {CHAT} {TITLE} {BODY}")
        self.reason = "Refused"
        self.text = f"<html>{self.url}</html>" if payload is None else json.dumps(payload)
        self.content = self.text.encode()
        self.headers = {"Location": self.url}

    def json(self):
        if self._payload is None:
            raise ValueError(f"not JSON: {self.text}")
        return self._payload


def _send(env, reply):
    """(return value, captured stdout) of one forced send with only env's channels configured and no network."""
    clean = {k: v for k, v in os.environ.items() if not k.startswith("AITRADER_")}
    out = io.StringIO()
    with mock.patch.dict(os.environ, {**clean, **env}, clear=True), \
            mock.patch.object(notify.requests, "post", return_value=reply), \
            contextlib.redirect_stdout(out):
        sent = notify.send(TITLE, BODY, {}, force=True)
    return sent, out.getvalue()


def _failures(text):
    return [ln for ln in text.splitlines() if "failed" in ln]


class NotifyFailureReason(unittest.TestCase):
    def test_ntfy_429_prints_status_code_and_clipped_error(self):
        long_error = "limit reached:\n too many\x07 requests " + "x" * 300
        sent, text = _send(NTFY, _Reply(429, {"code": 42901, "http": 429, "error": long_error}))
        self.assertEqual(sent, [])
        (line,) = _failures(text)
        self.assertTrue(line.startswith("[notify] ntfy failed: HTTP 429 code 42901 - limit reached: too many requests x"))
        self.assertEqual(len(line.split(" - ", 1)[1]), notify.REASON_MAX_CHARS)
        self.assertNotIn("\x07", text)

    def test_non_json_500_prints_only_the_status(self):
        sent, text = _send(NTFY, _Reply(500))
        self.assertEqual(sent, [])
        self.assertEqual(_failures(text), ["[notify] ntfy failed: HTTP 500"])

    def test_json_body_that_is_not_an_object_prints_only_the_status(self):
        sent, text = _send(NTFY, _Reply(502, ["bad gateway"]))
        self.assertEqual(sent, [])
        self.assertEqual(_failures(text), ["[notify] ntfy failed: HTTP 502"])

    def test_telegram_400_prints_status_and_description(self):
        reply = _Reply(400, {"ok": False, "error_code": 400, "description": "Bad Request: chat not found"})
        sent, text = _send(TELEGRAM, reply)
        self.assertEqual(sent, [])
        self.assertEqual(_failures(text), ["[notify] telegram failed: HTTP 400 - Bad Request: chat not found"])

    def test_secrets_never_reach_stdout(self):
        cases = ((NTFY, {"code": 40001, "error": f"topic {TOPIC} refused"}),  # a reply that echoes what it was sent
                 (TELEGRAM, {"description": f"token {TOKEN} chat {CHAT} refused"}))
        for env, payload in cases:
            _, text = _send(env, _Reply(400, payload))
            (line,) = _failures(text)
            for secret in (TOPIC, TOKEN, CHAT):
                self.assertNotIn(secret, text)
            for private in (TITLE, BODY, "api.telegram.org", "ntfy.sh"):
                self.assertNotIn(private, line)

    def test_secret_split_by_an_invisible_character_is_still_blanked(self):
        def split(secret, ch):
            return secret[:6] + ch + secret[6:]

        for ch in ("\n", "\u200b", "\ufeff", "\x00", "\u00a0"):
            cases = ((NTFY, {"error": f"topic {split(TOPIC, ch)} refused"}, "topic *** refused"),
                     (TELEGRAM, {"description": f"bad {split(TOKEN, ch)} chat {split(CHAT, ch)}"}, "bad *** chat ***"))
            for env, payload, want in cases:
                _, text = _send(env, _Reply(400, payload))
                (line,) = _failures(text)
                self.assertTrue(line.endswith(" - " + want), repr(line))
                for secret in (TOPIC, TOKEN, CHAT):
                    self.assertNotIn(secret, text)

    def test_secret_configured_with_an_invisible_character_is_still_blanked(self):
        for ch in ("\r", "\n", "\u200b"):  # e.g. a topic pasted with its line ending; the reply text loses it first
            _, text = _send({"AITRADER_NTFY_TOPIC": TOPIC + ch}, _Reply(400, {"error": f"topic {TOPIC} refused"}))
            self.assertEqual(_failures(text), ["[notify] ntfy failed: HTTP 400 - topic *** refused"], repr(ch))
            self.assertNotIn(TOPIC, text)

    def test_secret_of_only_invisible_characters_blanks_nothing(self):
        cases = (({"AITRADER_NTFY_TOPIC": "\u200b"}, {"error": "limit reached"}, "ntfy"),
                 ({"AITRADER_TELEGRAM_TOKEN": "\u200b", "AITRADER_TELEGRAM_CHAT": "\r\n"},
                  {"description": "limit reached"}, "telegram"))
        for env, payload, channel in cases:
            _, text = _send(env, _Reply(429, payload))
            self.assertEqual(_failures(text), [f"[notify] {channel} failed: HTTP 429 - limit reached"])

    def test_secret_cut_by_the_clip_leaves_no_prefix(self):
        pad = "x" * (notify.REASON_MAX_CHARS - 10)  # the secret straddles the clip
        cases = ((NTFY, {"error": f"{pad} {TOPIC} refused"}, TOPIC),
                 (TELEGRAM, {"description": f"{pad} {TOKEN} refused"}, TOKEN),
                 (TELEGRAM, {"description": f"{pad} {CHAT} refused"}, CHAT))
        for env, payload, secret in cases:
            _, text = _send(env, _Reply(400, payload))
            (line,) = _failures(text)
            self.assertNotIn(secret[:5], line)
            self.assertIn(pad + " ***", line)

    def test_code_prints_only_as_a_plain_number_in_range(self):
        for code in (True, 0, -5, notify.CODE_MAX, 10 ** 4000, "42901", 429.5, None):
            _, text = _send(NTFY, _Reply(429, {"code": code, "error": "limit reached"}))
            self.assertEqual(_failures(text), ["[notify] ntfy failed: HTTP 429 - limit reached"], repr(code)[:20])

    def test_ok_reply_prints_no_failure_line(self):
        sent, text = _send(NTFY, _Reply(200, {"id": "abc"}, ok=True))
        self.assertEqual(sent, ["ntfy"])
        self.assertEqual(_failures(text), [])


if __name__ == "__main__":
    unittest.main()
