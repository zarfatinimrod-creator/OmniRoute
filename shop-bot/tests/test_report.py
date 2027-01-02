"""The weekly Hebrew report and the plan sheet, read from journals in a temporary folder."""
import json
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path
from unittest import mock

from shopbot import gate, grade, journal, picks, pool, report
from shopbot.config import load_config
from shopbot.journal import TornJournal
from shopbot.sources import aliexpress, fx, zap

CFG = load_config()
MODEL = CFG["picker"]["model"]
WEEK = date(2026, 11, 29)  # a Sunday
DAY0 = WEEK - timedelta(days=CFG["grade_after_days"])  # the week whose grades mature on WEEK
MATURED = f"{WEEK}T07:00:00+00:00"  # the Sunday's own grading, an hour before the report


def written(days: int) -> str:
    """The write time of a grade written this many days from the report's Sunday."""
    return f"{WEEK + timedelta(days=days)}T07:00:00+00:00"
COST_LINE = 'עלות השבוע: 0 ש"ח'


def pool_row(pid: str, **changes) -> dict:
    """A pool row: a USD 12.00 card with assumed shipping, planned at 99 ILS."""
    row = {
        "product_id": pid,
        "title": f"Stand {pid}",
        "price_usd": 12.0,
        "price_kind": "regular",
        "ship_usd": 5.0,
        "ship_assumed": True,
        "landed_usd": 17.0,
        "sold_floor": 500,
        "usd_ils": 3.7,
        "planned_price_ils": 99.0,
        "margin": 0.3329,
        "queries": {"same_item": f"Stand {pid}", "same_type": "phone stand"},
        "query": "phone stand",
        "page": 1,
        "sold_band": "<1000",
        "price_band": "10-25",
        "rating": 4.7,
        "url_path": f"/item/{pid}.html",
    }
    return {**row, **changes}


def pick_row(pid: str, arm: str, week: date, counted: bool, rank: int | None = None, model: str = MODEL, page: int = 1, **more) -> dict:
    row = {"week": week.isoformat(), "arm": arm, "product_id": pid, "model": model, "counted": counted,
           "readings": pool_row(pid, page=page), **more}
    return {**row, "rank": rank} if rank else row


def grade_row(pid: str, arm: str, counted: bool, status: str = "graded", a=False, item=False, kind=False, t: str = MATURED) -> dict:
    if status != "graded":
        a, item, kind = (False if status == "missing" else None), None, None
    return {"week": DAY0.isoformat(), "arm": arm, "product_id": pid, "counted": counted, "a": a,
            "b_same_item": item, "b_same_type": kind, "status": status, "t": t}


class StateCase(unittest.TestCase):
    """Every journal the report reads lives in a temporary folder."""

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

    def write_week(self, week: date, counted: bool, n: int = 6):
        """A pool of 2n products; the first n are the picks (best first), the rest the controls."""
        ids = [f"{week.day:02d}{i:02d}" for i in range(2 * n)]
        journal.write_once(pool.pool_path(week), [pool_row(pid) for pid in ids])
        for place, pid in enumerate(ids):
            arm, rank = ("pick", place + 1) if place < n else ("control", None)
            journal.append(picks.PICKS_PATH, pick_row(pid, arm, week, counted, rank))
        return ids

    def register(self, n_per_group: int, reading: str = "same_type"):
        journal.write_once(picks.REGISTRATION_PATH, [{"zap_reading": reading, "n_per_group": n_per_group, "model": MODEL, "prompt_sha": "x"}])


class ReportTest(StateCase):
    def test_report_pilot_week_says_pilot(self):
        ids = self.write_week(WEEK, counted=False)
        (self.dir / "aliexpress_pages.json").write_text(json.dumps({"week": WEEK.isoformat(), "pages": 20, "last": 0.0}), encoding="utf-8")
        text = report.build(WEEK, CFG)
        self.assertIn("פיילוט", text)
        self.assertIn("מאגר: 12 מוצרים", text)
        self.assertIn(f"דפי AliExpress השבוע: 20 מתוך {CFG['max_pages_per_week']}", text)
        self.assertIn("בחירות: 6, ביקורת: 6", text)
        top = [f"{rank}. Stand {pid}" for rank, pid in enumerate(ids[: CFG["full_plans"]], 1)]
        self.assertEqual([line for line in text.splitlines() if line[:2] in {"1.", "2.", "3.", "4.", "5.", "6."}], top)
        self.assertNotIn("שיעורי פגיעה", text)  # nothing is counted in the pilot

    def test_report_pilot_shows_matured_hits_under_both_readings(self):
        for row in (
            grade_row("a", "pick", False, a=True, item=True, kind=True),
            grade_row("b", "pick", False, a=True, item=False, kind=True),
            grade_row("c", "control", False, a=True, item=False, kind=False),
            grade_row("d", "control", False, status="missing"),
            grade_row("e", "control", False, status="unreadable"),
            grade_row("f", "pick", False, a=True, item=True, kind=True, t=written(-7)),  # in last Sunday's report
        ):
            journal.append(grade.GRADES_PATH, row)
        text = report.build(WEEK, CFG)
        self.assertIn("- בחירות: 2 ציונים, פגיעות לפי same_item 1, לפי same_type 2, חסרים 0, לא קריאים 0", text)
        self.assertIn("- ביקורת: 3 ציונים, פגיעות לפי same_item 0, לפי same_type 0, חסרים 1, לא קריאים 1", text)
        self.assertIn("חסרים עד כה: בחירות 0, ביקורת 1.", text)
        self.assertIn("לא קריאים עד כה: בחירות 0, ביקורת 1.", text)

    def test_report_shows_grades_written_on_retry_days_once(self):
        """The Sunday report holds the grades of the six days before it too: a hit graded on a
        retry Monday and a product given up as unreadable on the Friday. Each is in one report."""
        for row in (
            grade_row("a", "pick", False, a=True, item=True, kind=True, t=written(-6)),  # the Monday retry
            grade_row("b", "control", False, status="unreadable", t=written(-2)),  # the Friday, retries spent
            grade_row("c", "pick", False, a=True, item=True, kind=True, t=written(1)),  # the next Monday
        ):
            journal.append(grade.GRADES_PATH, row)
        text = report.build(WEEK, CFG)
        self.assertIn("- בחירות: 1 ציונים, פגיעות לפי same_item 1, לפי same_type 1, חסרים 0, לא קריאים 0", text)
        self.assertIn("- ביקורת: 1 ציונים, פגיעות לפי same_item 0, לפי same_type 0, חסרים 0, לא קריאים 1", text)
        self.assertIn("לא קריאים עד כה: בחירות 0, ביקורת 1.", text)
        before, after = report.build(WEEK - timedelta(days=7), CFG), report.build(WEEK + timedelta(days=7), CFG)
        self.assertIn("ציונים שהבשילו השבוע: אין.", before)
        self.assertIn("- בחירות: 1 ציונים", after)  # only the next Monday's
        self.assertIn("- ביקורת: 0 ציונים", after)

    def test_report_counted_week_shows_rates_and_progress(self):
        self.register(4)
        for pid, arm in (("a", "pick"), ("b", "pick"), ("c", "control"), ("d", "control")):
            journal.append(picks.PICKS_PATH, pick_row(pid, arm, DAY0, counted=True))
        for row in (
            grade_row("a", "pick", True, a=True, item=False, kind=True),
            grade_row("b", "pick", True, status="missing"),
            grade_row("c", "control", True, a=True, item=True, kind=False),  # a hit only under the other reading
            grade_row("d", "control", True, a=False, kind=True),
        ):
            journal.append(grade.GRADES_PATH, row)
        text = report.build(WEEK, CFG)
        self.assertIn("- בחירות: פגיעות 1 מתוך 2 (50.0%)", text)
        self.assertIn("- ביקורת: פגיעות 0 מתוך 2 (0.0%)", text)
        self.assertIn("התקדמות: בחירות 2/4, ביקורת 2/4", text)
        self.assertIn("- בחירות: 2 ציונים, פגיעות 1, חסרים 1, לא קריאים 0", text)
        self.assertIn("חסרים עד כה: בחירות 1, ביקורת 0", text)
        self.assertIn("השער: טרם נקרא", text)
        self.assertNotIn("פיילוט", text)

    def test_report_shows_the_gate_result_once_it_exists(self):
        self.register(2)
        for pid, arm in (("a", "pick"), ("b", "pick"), ("c", "control"), ("d", "control")):
            journal.append(picks.PICKS_PATH, pick_row(pid, arm, DAY0, counted=True))
            journal.append(grade.GRADES_PATH, grade_row(pid, arm, True, a=True, kind=arm == "pick"))
        text = report.build(WEEK, CFG)  # 2/2 against 0/2: twice the rate, but Fisher's p is 1/6
        self.assertIn("השער: לא עבר (p = 0.167)", text)
        self.assertTrue(gate.GATE_PATH.exists())

    def test_report_reads_the_gate_again_without_a_week_on_another_model(self):
        self.register(2)
        for pid, arm, model in (("a", "pick", MODEL), ("b", "pick", MODEL), ("c", "control", MODEL), ("d", "control", MODEL),
                                ("e", "pick", "another-model"), ("f", "control", "another-model")):
            journal.append(picks.PICKS_PATH, pick_row(pid, arm, DAY0, counted=True, model=model))
            journal.append(grade.GRADES_PATH, grade_row(pid, arm, True, a=True, kind=arm == "pick"))
        text = report.build(WEEK, CFG)
        self.assertIn("- בחירות: פגיעות 3 מתוך 3 (100.0%)", text)
        # Two a group is all that is left: read as it is, with its own verdict and p, never "not read".
        self.assertIn("בלי שבועות על מודל אחר, פגיעות: בחירות 2/2, ביקורת 0/2, לא עבר (p = 0.167).", text)
        self.assertNotIn("קטן מהגודל", text)

    def test_report_states_the_pool_rows_left_out_as_already_recorded(self):
        journal.append(picks.PICKS_PATH, pick_row("0700", "pick", WEEK - timedelta(days=7), counted=False, rank=1))
        journal.append(picks.PICKS_PATH, pick_row("0701", "control", WEEK - timedelta(days=7), counted=False))
        cards = [aliexpress.Product(pid, f"Phone Stand {pid}", 8.0, "sale", 0.0, 5000, 4.5, f"/item/{pid}.html") for pid in ("0700", "0701", "0702")]
        pool.build_pool(WEEK, {**CFG, "queries": ["phone stand"]}, search=lambda query, page: cards if page == 1 else [], fx=lambda day: 3.7)
        text = report.build(WEEK, CFG)
        self.assertIn("מאגר: 1 מוצרים.", text)
        self.assertIn("הושמטו מהמאגר, נרשמו כבר בשבוע קודם: 2.", text)
        self.write_week(WEEK + timedelta(days=7), counted=False)  # a pool with no repeat says so
        self.assertIn("הושמטו מהמאגר, נרשמו כבר בשבוע קודם: 0.", report.build(WEEK + timedelta(days=7), CFG))
        self.assertNotIn("הושמטו", report.build(WEEK + timedelta(days=14), CFG))  # no pool, nothing to say

    def test_report_shows_missing_products_per_page_per_arm(self):
        rows = (("a", "pick", 1, "missing"), ("b", "pick", 1, "missing"), ("c", "control", 1, "graded"),
                ("d", "pick", 3, "graded"), ("e", "control", 3, "missing"), ("f", "control", 2, "unreadable"))
        for pid, arm, page, status in rows:
            journal.append(picks.PICKS_PATH, pick_row(pid, arm, DAY0, counted=False, page=page))
            journal.append(grade.GRADES_PATH, grade_row(pid, arm, False, status=status))
        text = report.build(WEEK, CFG)
        self.assertIn("חסרים עד כה: בחירות 2, ביקורת 1.", text)
        self.assertIn("חסרים לפי דף: דף 1 - בחירות 2, ביקורת 0; דף 3 - בחירות 0, ביקורת 1.", text)

    def test_report_without_a_missing_product_has_no_page_line(self):
        journal.append(picks.PICKS_PATH, pick_row("a", "pick", DAY0, counted=False))
        journal.append(grade.GRADES_PATH, grade_row("a", "pick", False, a=True, kind=True))
        self.assertNotIn("חסרים לפי דף", report.build(WEEK, CFG))

    def test_report_states_each_week_recorded_but_not_counted_and_why(self):
        pilot, counted, changed = WEEK - timedelta(days=14), WEEK - timedelta(days=7), WEEK
        registered_at = f"{pilot + timedelta(days=3)}T09:00:00+00:00"
        journal.write_once(picks.REGISTRATION_PATH, [{"zap_reading": "same_type", "n_per_group": 60, "model": MODEL,
                                                      "prompt_sha": "aaaaaaaaaaaa", "registered_at": registered_at}])
        for week, is_counted, sha in ((pilot, False, "aaaaaaaaaaaa"), (counted, True, "aaaaaaaaaaaa"), (changed, False, "bbbbbbbbbbbb")):
            for pid, arm in (("1", "pick"), ("2", "control")):
                journal.append(picks.PICKS_PATH, pick_row(f"{week.day:02d}{pid}", arm, week, is_counted, rank=1 if arm == "pick" else None, prompt_sha=sha, t=f"{week}T08:00:00+00:00"))
        lines = report.build(WEEK, CFG).splitlines()
        start = lines.index("שבועות שנרשמו ולא נספרים:")
        self.assertEqual(lines[start + 1 : start + 3], [
            f"- {pilot}: נרשם לפני הרישום",
            f"- {changed}: קובץ ההנחיות של הבוחר שונה מזה שנרשם",
        ])
        self.assertFalse(lines[start + 3].startswith("- 2026"))  # the counted week is not in the list
        self.assertNotIn("!", "\n".join(lines))

    def test_report_of_the_pilot_states_its_weeks_are_not_counted(self):
        self.write_week(WEEK, counted=False)
        lines = report.build(WEEK, CFG).splitlines()
        self.assertEqual(lines[lines.index("שבועות שנרשמו ולא נספרים:") + 1], f"- {WEEK}: נרשם לפני הרישום")

    def test_report_with_every_week_counted_has_no_such_list(self):
        self.register(4)
        journal.append(picks.PICKS_PATH, pick_row("a", "pick", WEEK, counted=True, rank=1))
        self.assertNotIn("ולא נספרים", report.build(WEEK, CFG))

    def test_report_has_no_exclamation_and_states_cost_zero(self):
        self.write_week(WEEK, counted=False)
        empty = report.build(WEEK + timedelta(days=7), CFG)  # a week with no pool and no picks
        self.assertIn("מאגר: לא נבנה", empty)
        for text in (report.build(WEEK, CFG), empty):
            self.assertNotIn("!", text)
            self.assertIn(COST_LINE, text)
            self.assertIn("כסף נייר", text)

    def test_report_states_a_torn_journal(self):
        self.write_week(WEEK, counted=False)
        with open(picks.PICKS_PATH, "a", encoding="utf-8") as f:
            f.write('{"week": "2026-11-2')
        text = report.build(WEEK, CFG)
        self.assertIn("יומן קרוע: picks.jsonl", text)
        self.assertNotIn("בחירות:", text)  # no number is read from a torn journal
        self.assertIn(COST_LINE, text)
        self.assertEqual(report.torn(WEEK), ["picks.jsonl"])

    def test_write_puts_the_report_under_its_week(self):
        path = report.write(WEEK, "שורה\n")
        self.assertEqual(path, self.dir / "reports" / "weekly-2026-11-29.md")
        self.assertEqual(path.read_text(encoding="utf-8"), "שורה\n")


class PlanSheetTest(StateCase):
    def pool_of_picks(self, *rows: dict):
        """A pool of these rows, each of them recorded as a pick of the week."""
        journal.write_once(pool.pool_path(WEEK), list(rows))
        for rank, row in enumerate(rows, 1):
            journal.append(picks.PICKS_PATH, pick_row(row["product_id"], "pick", WEEK, counted=False, rank=rank))

    def test_plan_sheet_prints_the_pool_numbers(self):
        self.pool_of_picks(pool_row("1"), pool_row("2", price_kind="sale", ship_usd=0.0, ship_assumed=False, landed_usd=12.0))
        sheet = report.plan_sheet(WEEK, "1", CFG)
        days = CFG["delivery_days"]
        for line in (
            "Stand 1 (1)",
            "מחיר בכרטיס: 12.00 דולר (מחיר רגיל)",
            "משלוח משוער: 5.00 דולר, הכרטיס לא מציג משלוח",
            'עלות כוללת: 17.00 דולר, 62.90 ש"ח לפי שער 3.7000',
            'מחיר מתוכנן: 99 ש"ח',
            "רווח אחרי עמלות: 33.3%",
            f"בדיקת {CFG['landed_max_usd']} דולר: עובר",
            f"אספקה לישראל: חציון {days['median']} ימים, טווח {days['low']}-{days['high']}, בזעזוע מלחמה עד {days['shock']}",
        ):
            self.assertIn(line, sheet)
        other = report.plan_sheet(WEEK, "2", CFG)
        self.assertIn("מחיר בכרטיס: 12.00 דולר (מחיר מבצע)", other)
        self.assertIn("משלוח: 0.00 דולר, לפי הכרטיס", other)
        self.assertNotIn("משוער", other)
        self.assertNotIn("!", sheet + other)

    def test_plan_sheet_prints_the_supplier_link_and_the_rating_and_fetches_nothing(self):
        self.pool_of_picks(pool_row("1005001"), pool_row("1005002", rating=None))
        fetchers = [(aliexpress, "fetch_url"), (aliexpress, "_urlopen"), (aliexpress, "search"), (fx, "fetch_url"), (fx, "_urlopen"),
                    (zap, "post_json"), (zap, "_urlopen")]
        mocks = []
        for module, name in fetchers:
            patch = mock.patch.object(module, name, side_effect=AssertionError(f"plan-sheet called {name}"))
            mocks.append(patch.start())
            self.addCleanup(patch.stop)
        sheet = report.plan_sheet(WEEK, "1005001", CFG).splitlines()
        self.assertIn("קישור לספק, לא נפתח: https://www.aliexpress.com/item/1005001.html", sheet)
        self.assertIn("rating: 4.7", sheet)
        other = report.plan_sheet(WEEK, "1005002", CFG).splitlines()
        self.assertIn("קישור לספק, לא נפתח: https://www.aliexpress.com/item/1005002.html", other)
        self.assertIn("rating: none", other)
        self.assertEqual([m.call_count for m in mocks], [0] * len(fetchers))

    def test_plan_sheet_refuses_a_week_without_a_pool_and_an_unknown_id(self):
        with self.assertRaisesRegex(ValueError, "refused: .*no pool"):
            report.plan_sheet(WEEK, "1", CFG)
        self.pool_of_picks(pool_row("1"))
        with self.assertRaisesRegex(ValueError, "refused: .*not a recorded pick"):
            report.plan_sheet(WEEK, "9", CFG)

    def test_plan_sheet_refuses_a_product_that_is_not_a_recorded_pick_of_the_week(self):
        journal.write_once(pool.pool_path(WEEK), [pool_row("1"), pool_row("2"), pool_row("3")])
        with self.assertRaisesRegex(ValueError, "refused: not a recorded pick of 2026-11-29: 1"):
            report.plan_sheet(WEEK, "1", CFG)  # in the pool, and no pick is recorded yet
        journal.append(picks.PICKS_PATH, pick_row("1", "pick", WEEK, counted=False, rank=1))
        journal.append(picks.PICKS_PATH, pick_row("2", "control", WEEK, counted=False))
        journal.append(picks.PICKS_PATH, pick_row("3", "pick", WEEK + timedelta(days=7), counted=False, rank=1))
        self.assertIn("Stand 1 (1)", report.plan_sheet(WEEK, "1", CFG))
        for other in ("2", "3"):  # a control of the week, and a pick of another week
            with self.assertRaisesRegex(ValueError, f"refused: not a recorded pick of 2026-11-29: {other}"):
                report.plan_sheet(WEEK, other, CFG)

    def test_plan_sheet_stops_on_a_torn_picks_journal(self):
        self.pool_of_picks(pool_row("1"))
        with open(picks.PICKS_PATH, "a", encoding="utf-8") as f:
            f.write('{"week": "2026-11-2')
        with self.assertRaises(TornJournal):
            report.plan_sheet(WEEK, "1", CFG)

    def test_plan_sheet_stops_on_a_torn_pool(self):
        pool.POOL_DIR.mkdir()
        pool.pool_path(WEEK).write_text(json.dumps(pool_row("1")) + '\n{"product_id": "2', encoding="utf-8")
        with self.assertRaises(TornJournal):
            report.plan_sheet(WEEK, "1", CFG)


if __name__ == "__main__":
    unittest.main()
