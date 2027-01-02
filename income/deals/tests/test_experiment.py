"""Experiment safety: a product the shop bot's experiment recorded is never planned, sent or
shown; an unrecorded week and a torn journal stop the tool before anything is written."""
import json
import unittest
from unittest import mock

from tests.helpers import DAY, FAKE_CHAT, FAKE_TOKEN, Case, pick, row

QUERIES = ["phone stand", "laptop stand", "desk organizer", "drawer organizer", "kitchen storage rack",
           "shoe organizer", "car seat organizer", "pet grooming brush", "travel packing cubes", "bike phone holder"]
ENV = {"DEALS_TELEGRAM_BOT_TOKEN": FAKE_TOKEN, "DEALS_TELEGRAM_CHAT": FAKE_CHAT}


class Exclusion(Case):
    def test_recorded_products_are_never_planned_whatever_the_count(self):
        # The four best rows of the pool are all in the journal: a pick and a control of this
        # week, a control of an earlier week, and a pick that is recorded but not counted.
        best = {"1001": pick("1001"), "1002": pick("1002", arm="control"),
                "1003": pick("1003", arm="control", week="2026-11-22"), "1004": pick("1004", counted=False)}
        rows = [row(pid, rating=5.0, sold_floor=10000, query=QUERIES[n]) for n, pid in enumerate(best)]
        rows += [row(str(2000 + n), rating=4.7, sold_floor=600, query=QUERIES[n % 10]) for n in range(16)]
        self.write_pool(rows)
        self.add_picks(list(best.values()))
        for count in range(1, len(rows) + 1):
            code, _, _ = self.plan("--count", str(count))
            self.assertEqual(code, 0)
            self.assertEqual(set(self.ids()) & set(best), set(), f"count {count}")
            self.assertEqual(len(self.ids()), min(count, 16))
            written = "".join(p.read_text(encoding="utf-8") for p in self.out_files())
            for product_id in best:
                self.assertNotIn(product_id, written, f"count {count}")

    def test_product_ids_compare_as_text_even_when_the_journal_holds_a_number(self):
        self.write_pool([row("3001", rating=5.0), row("3002")])
        self.add_picks([{**pick("x"), "product_id": 3001}])
        self.assertEqual(self.plan()[0], 0)
        self.assertEqual(self.ids(), ["3002"])

    def test_a_product_recorded_after_the_plan_is_not_sent_and_not_on_the_page(self):
        self.write_pool([row("4001", rating=5.0), row("4002", rating=4.9), row("4003", query="laptop stand")])
        self.assertEqual(self.plan()[0], 0)
        self.assertEqual(self.ids(), ["4001", "4002", "4003"])
        self.run_cli("links", "--file", str(self.write_links(["4001", "4002", "4003"])))
        self.add_picks([pick("4001", arm="control", week="2026-12-06")])  # the next week draws it

        code, shown, said = self.run_cli("send", "--date", DAY, "--dry-run")
        self.assertEqual(code, 0)
        self.assertNotIn("4001", shown + said)
        self.assertIn("4002", shown)

        from tests.test_send import FakeTelegram
        fake = FakeTelegram()
        with mock.patch("urllib.request.urlopen", fake), mock.patch("time.sleep"):
            code, shown, said = self.run_cli("send", "--date", DAY, env=ENV)
        self.assertEqual(code, 0)
        self.assertEqual(len(fake.requests), 2)
        self.assertFalse(any("4001" in body["text"] for body in fake.bodies()))
        self.assertNotIn("4001", shown + said)
        self.assertNotIn("4001", (self.out / "posted.jsonl").read_text(encoding="utf-8"))

        for extra in ([], ["--preview"]):
            self.assertEqual(self.run_cli("page", *extra)[0], 0)
        for name in ("site", "preview"):
            html = (self.out / name / "index.html").read_text(encoding="utf-8")
            self.assertNotIn("4001", html)
            self.assertIn("4002", html)

    def test_a_product_recorded_after_it_was_sent_leaves_the_page(self):
        self.write_pool([row("5001"), row("5002")])
        self.plan()
        self.run_cli("links", "--file", str(self.write_links(["5001", "5002"])))
        from tests.test_send import FakeTelegram
        with mock.patch("urllib.request.urlopen", FakeTelegram()), mock.patch("time.sleep"):
            self.assertEqual(self.run_cli("send", "--date", DAY, env=ENV)[0], 0)
        self.add_picks([pick("5002", week="2026-12-06")])
        code, _, said = self.run_cli("page")
        self.assertEqual(code, 0)
        html = (self.out / "site" / "index.html").read_text(encoding="utf-8")
        self.assertIn("5001", html)
        self.assertNotIn("5002", html)
        self.assertNotIn("5002", said)  # the count is named, never the product

        code, shown, _ = self.run_cli("overlap")
        self.assertEqual(code, 0)
        self.assertNotIn("5002", shown)
        found = json.loads((self.out / "overlap.json").read_text(encoding="utf-8"))
        self.assertEqual([(f["product_id"], f["experiment_weeks"]) for f in found], [("5002", ["2026-12-06"])])


class WeekOrder(Case):
    def test_a_week_without_controls_is_refused_and_nothing_is_written(self):
        self.write_pool([row("6001")])
        for journal in ([], [pick("900001")], [pick("900002", arm="control")],
                        [pick("900001", week="2026-11-22"), pick("900002", arm="control", week="2026-11-22")]):
            self.write_picks(journal)
            code, shown, said = self.plan()
            self.assertEqual(code, 2, journal)
            self.assertIn("השבוע עוד לא נרשם", said)
            self.assertEqual(self.out_files(), [])

    def test_a_torn_journal_is_unreadable_and_nothing_is_written(self):
        self.write_pool([row("7001")])
        whole = self.picks.read_text(encoding="utf-8")
        for torn in (whole + '{"week": "2026-11-29", "arm": "pick", "product_id": "70', whole + "[1, 2]\n",
                     whole + '{"week": "2026-11-29", "arm": "pick"}\n'):
            self.picks.write_text(torn, encoding="utf-8")
            code, _, said = self.plan()
            self.assertEqual(code, 3)
            self.assertNotIn("900001", said)
            self.assertEqual(self.out_files(), [])

    def test_a_missing_journal_is_unreadable(self):
        self.write_pool([row("7101")])
        self.picks.unlink()
        self.assertEqual(self.plan()[0], 3)
        self.assertEqual(self.out_files(), [])

    def test_a_journal_torn_after_the_plan_stops_send_and_page(self):
        self.write_pool([row("7201")])
        self.plan()
        self.add_picks([])
        with open(self.picks, "a", encoding="utf-8") as f:
            f.write('{"week": "2026-12-06", "arm": "con')
        before = self.out_files()
        self.assertEqual(self.run_cli("send", "--date", DAY, "--dry-run")[0], 3)
        self.assertEqual(self.run_cli("page")[0], 3)
        self.assertEqual(self.run_cli("page", "--preview")[0], 3)
        self.assertEqual(self.run_cli("overlap")[0], 3)
        self.assertEqual(self.out_files(), before)


if __name__ == "__main__":
    unittest.main()
