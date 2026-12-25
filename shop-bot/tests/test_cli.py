"""The command line: exit 0, 2 (refused) or 3 (unreadable, torn), one Hebrew line on stderr, no traceback."""
import contextlib
import io
import re
import subprocess
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

from shopbot import __main__ as cli
from shopbot import gate, grade, journal, picks, pool, report
from shopbot.config import ROOT, load_config
from shopbot.journal import AlreadyWritten, TornJournal
from shopbot.sources import aliexpress, fx
from shopbot.sources.aliexpress import Unreadable

CFG = load_config()
WEEK = date(2026, 11, 29)
HEBREW = re.compile(r"[א-ת]")


def run(*argv: str) -> tuple[int, str, str]:
    """The exit code, stdout and stderr of one command, run in this process."""
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = cli.main(list(argv))
    return code, out.getvalue(), err.getvalue()


class CliTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        for target, name, value in (
            (pool, "POOL_DIR", self.dir / "pool"),
            (picks, "PICKS_PATH", self.dir / "picks.jsonl"),
            (picks, "REGISTRATION_PATH", self.dir / "registration.json"),
            (grade, "GRADES_PATH", self.dir / "grades.jsonl"),
            (gate, "GATE_PATH", self.dir / "gate.json"),
            (aliexpress, "PAGES_PATH", self.dir / "aliexpress_pages.json"),
            (report, "REPORTS_DIR", self.dir / "reports"),
        ):
            patch = mock.patch.object(target, name, value)
            patch.start()
            self.addCleanup(patch.stop)

    def assert_one_hebrew_line(self, err: str):
        self.assertEqual(err.count("\n"), 1, err)
        self.assertTrue(err.endswith("\n"))
        self.assertRegex(err, HEBREW)
        self.assertNotIn("Traceback", err)
        self.assertNotIn("!", err)

    def test_cli_exit_codes(self):
        ids = ",".join(str(n) for n in range(CFG["picks_min"]))
        code, out, err = run("pick", "--week", "2026-11-29", "--ids", ids)  # the real refusal: the week has no pool
        self.assertEqual((code, out), (2, ""))
        self.assert_one_hebrew_line(err)
        self.assertIn("no pool", err)
        self.assertFalse(picks.PICKS_PATH.exists())

        with mock.patch.object(pool, "build_pool", side_effect=Unreadable("no AliExpress page showed a product")):
            code, out, err = run("pool", "--week", "2026-11-29")
        self.assertEqual((code, out), (3, ""))
        self.assert_one_hebrew_line(err)
        self.assertIn("הנתונים מ-AliExpress אינם קריאים", err)
        self.assertNotIn("שער הדולר", err)

    def test_a_dollar_rate_that_cannot_be_read_is_named_apart_from_aliexpress(self):
        def down(request, timeout):
            raise OSError("no route")

        asked = mock.Mock(side_effect=AssertionError("an AliExpress page was asked for without a rate"))
        with mock.patch.object(fx, "CACHE_PATH", self.dir / "fx.json"), mock.patch.object(fx, "_urlopen", down), \
                mock.patch.object(aliexpress, "_urlopen", asked):
            code, out, err = run("pool", "--week", "2026-11-29")  # the bank does not answer and no rate is kept
        self.assertEqual((code, out), (3, ""))
        self.assert_one_hebrew_line(err)
        self.assertIn("שער הדולר של בנק ישראל", err)
        self.assertNotIn("AliExpress", err)
        self.assertEqual(asked.call_count, 0)
        self.assertFalse((self.dir / "pool").exists())

    def test_unreadable_zap_names_zap(self):
        with mock.patch.object(picks, "record", side_effect=Unreadable("Zap did not answer: TimeoutError")):
            code, out, err = run("pick", "--week", "2026-11-29", "--ids", "1,2")
        self.assertEqual((code, out), (3, ""))
        self.assert_one_hebrew_line(err)
        self.assertIn("הנתונים מזאפ אינם קריאים", err)

    def test_a_torn_journal_exits_3(self):
        picks.PICKS_PATH.write_text('{"week": "2026-11-2', encoding="utf-8")
        for argv in (("grade", "--today", "2026-12-27"), ("gate",)):
            code, out, err = run(*argv)  # the real TornJournal of grade_due and gate_status
            self.assertEqual((code, out), (3, ""), argv)
            self.assert_one_hebrew_line(err)
            self.assertIn("יומן קרוע", err)
        self.assertFalse(grade.GRADES_PATH.exists())

    def test_a_torn_journal_under_the_report_is_written_into_it_and_exits_3(self):
        picks.PICKS_PATH.write_text('{"week": "2026-11-2', encoding="utf-8")
        code, out, err = run("report", "--week", "2026-11-29")
        self.assertEqual(code, 3)
        self.assertIn("יומן קרוע: picks.jsonl", out)
        self.assert_one_hebrew_line(err)

    def test_bad_arguments_are_refused_with_one_line(self):
        for argv in ((), ("fly",), ("pool",), ("pool", "--week", "next sunday"), ("register", "--zap-reading", "same_item", "--n-per-group", "many", "--by", "x")):
            code, out, err = run(*argv)
            self.assertEqual((code, out), (2, ""), argv)
            self.assert_one_hebrew_line(err)

    def test_a_fault_is_not_dressed_as_a_refusal(self):
        with mock.patch.object(pool, "build_pool", side_effect=ValueError("math domain error")):
            with self.assertRaisesRegex(ValueError, "math domain"), contextlib.redirect_stderr(io.StringIO()):
                cli.main(["pool", "--week", "2026-11-29"])

    def test_an_existing_pool_is_refused_without_its_path(self):
        with mock.patch.object(pool, "build_pool", side_effect=AlreadyWritten(f"{self.dir}/pool/2026-11-29.jsonl is already written")):
            code, _, err = run("pool", "--week", "2026-11-29")
        self.assertEqual(code, 2)
        self.assert_one_hebrew_line(err)
        self.assertNotIn(str(self.dir), err)

    def test_pool_and_pick_pass_their_arguments_and_say_what_was_written(self):
        with mock.patch.object(pool, "build_pool", return_value=[{}, {}, {}]) as build:
            code, out, err = run("pool", "--week", "2026-11-29")
        self.assertEqual((code, err), (0, ""))
        self.assertEqual(build.call_args.args[0], WEEK)
        self.assertIn("3", out)
        with mock.patch.object(picks, "record", return_value=(15, 15)) as record:
            code, out, err = run("pick", "--week", "2026-11-29", "--ids", "a, b,c")
        self.assertEqual((code, err), (0, ""))
        week, ids, model, prompt = record.call_args.args[:4]
        self.assertEqual((week, ids, model, prompt), (WEEK, ["a", "b", "c"], CFG["picker"]["model"], ROOT / CFG["picker"]["prompt"]))
        with mock.patch.object(picks, "record", return_value=(15, 15)) as record:
            run("pick", "--week", "2026-11-29", "--ids", "a", "--model", "another-model")
        self.assertEqual(record.call_args.args[2], "another-model")

    def test_grade_with_nothing_due_and_the_pilot_gate_succeed(self):
        code, out, err = run("grade", "--today", "2026-12-27")
        self.assertEqual((code, err), (0, ""))
        self.assertIn("0", out)
        code, out, err = run("gate")
        self.assertEqual((code, err), (0, ""))
        self.assertIn("פיילוט", out)

    def test_register_writes_once_then_refuses(self):
        argv = ("register", "--zap-reading", "same_type", "--n-per-group", "157", "--by", "controller")
        code, out, err = run(*argv)
        self.assertEqual((code, err), (0, ""))
        row = journal.read(picks.REGISTRATION_PATH)[0]
        self.assertEqual((row["zap_reading"], row["n_per_group"], row["by"]), ("same_type", 157, "controller"))
        code, _, err = run(*argv)
        self.assertEqual(code, 2)
        self.assert_one_hebrew_line(err)
        code, _, err = run("register", "--zap-reading", "same_shop", "--n-per-group", "157", "--by", "controller")
        self.assertEqual(code, 2)

    def test_report_is_printed_and_written(self):
        code, out, err = run("report", "--week", "2026-11-29")
        self.assertEqual((code, err), (0, ""))
        self.assertIn('עלות השבוע: 0 ש"ח', out)
        self.assertEqual((self.dir / "reports" / "weekly-2026-11-29.md").read_text(encoding="utf-8"), out)

    def test_plan_sheet_prints_a_pool_product_and_refuses_an_unknown_one(self):
        row = {"product_id": "1", "title": "Stand 1", "price_usd": 12.0, "price_kind": "sale", "ship_usd": 5.0, "ship_assumed": True,
               "landed_usd": 17.0, "usd_ils": 3.7, "planned_price_ils": 99.0, "margin": 0.3329}
        journal.write_once(pool.pool_path(WEEK), [row, {**row, "product_id": "2"}])
        journal.append(picks.PICKS_PATH, {"week": "2026-11-29", "arm": "pick", "product_id": "1", "rank": 1})
        journal.append(picks.PICKS_PATH, {"week": "2026-11-29", "arm": "control", "product_id": "2"})
        code, out, err = run("plan-sheet", "--week", "2026-11-29", "--id", "1")
        self.assertEqual((code, err), (0, ""))
        self.assertIn("משלוח משוער: 5.00 דולר", out)
        for not_a_pick in ("2", "9"):  # a control of the week (in its pool), and an id the week never saw
            code, out, err = run("plan-sheet", "--week", "2026-11-29", "--id", not_a_pick)
            self.assertEqual((code, out), (2, ""))
            self.assert_one_hebrew_line(err)
            self.assertIn("not a recorded pick", err)

    def test_the_module_runs_as_a_command(self):
        done = subprocess.run([sys.executable, "-m", "shopbot", "pool", "--week", "next sunday"], cwd=ROOT, capture_output=True, encoding="utf-8")
        self.assertEqual((done.returncode, done.stdout), (2, ""))
        self.assert_one_hebrew_line(done.stderr)


if __name__ == "__main__":
    unittest.main()
