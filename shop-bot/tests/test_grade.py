"""Day-28 grading: the hit rules, one page read per query and page, and no miss from missing data."""
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path
from unittest import mock

from shopbot import grade, journal, picks
from shopbot.config import load_config
from shopbot.grade import grade_due, hit_a, hit_b
from shopbot.journal import TornJournal
from shopbot.sources.aliexpress import Product, Unreadable
from shopbot.sources.zap import ZapCount

WEEK = date(2026, 11, 29)
CFG = load_config()
DUE = WEEK + timedelta(days=CFG["grade_after_days"])
LAST_TRY = DUE + timedelta(days=CFG["grade_retry_days"])
PAUSE = CFG["zap_min_seconds_between_calls"]
QUERY = "phone stand"


def pick_row(pid: str, arm: str = "pick", sold: int = 500, query: str = QUERY, page: int = 1, week: date = WEEK) -> dict:
    """A picks.jsonl row with what grading reads: 7 offers in 3 stores on day 0, for both readings."""
    return {
        "week": week.isoformat(),
        "arm": arm,
        "product_id": pid,
        "model": CFG["picker"]["model"],
        "counted": True,
        "readings": {
            "product_id": pid,
            "sold_floor": sold,
            "queries": {"same_item": f"Stand {pid}", "same_type": query},
            "query": query,
            "page": page,
        },
        "zap_day0": {"same_item": {"offers": 7, "stores": 3}, "same_type": {"offers": 7, "stores": 3}},
    }


def product(pid: str, sold: int | None) -> Product:
    """A card of the day-28 page. It shows no shipping text, as most cards do: the "sold" floor is read all the same."""
    return Product(pid, f"Stand {pid}", 8.0, "sale", None, sold, 4.5, f"/item/{pid}.html")


class FakeSearch:
    """Stands in for aliexpress.search: a page per (query, page); a page that is an exception is
    raised. Keeps what was asked for, in order."""

    def __init__(self, pages: dict):
        self.pages = pages
        self.asked = []

    def __call__(self, query, page):
        self.asked.append((query, page))
        found = self.pages[(query, page)]
        if isinstance(found, Exception):
            raise found
        return found


class FakeZap:
    """Stands in for zap_count: every query has 7 offers in 3 stores, except the ones given.
    A query given an exception raises it. Keeps what was asked for, in order."""

    def __init__(self, counts: dict | None = None):
        self.counts = counts or {}
        self.asked = []

    def __call__(self, query):
        self.asked.append(query)
        found = self.counts.get(query, ZapCount(7, 3, "a listing"))
        if isinstance(found, Exception):
            raise found
        return found


class HitTest(unittest.TestCase):
    def test_hit_a_rules(self):
        cfg = load_config()
        self.assertTrue(hit_a(100, 200, cfg) and hit_a(500, 1500, cfg) and not hit_a(50, 120, cfg) and not hit_a(1000, 1500, cfg))

    def test_hit_a_edges(self):
        self.assertFalse(hit_a(99, 198, CFG))  # doubled, from a base under 100
        self.assertFalse(hit_a(100, 199, CFG))
        self.assertTrue(hit_a(50, 1050, CFG))  # rose by 1,000, whatever the base
        self.assertFalse(hit_a(5000, 5999, CFG))

    def test_hit_b_is_more_offers_and_stores_never_decide(self):
        self.assertTrue(hit_b({"offers": 7, "stores": 3}, {"offers": 8, "stores": 3}))
        self.assertFalse(hit_b({"offers": 7, "stores": 3}, {"offers": 7, "stores": 9}))
        self.assertFalse(hit_b({"offers": 7, "stores": 3}, {"offers": 6, "stores": 3}))


class GradeTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        self.picks_path = self.dir / "picks.jsonl"
        self.grades_path = self.dir / "grades.jsonl"
        for target, name, value in ((picks, "PICKS_PATH", self.picks_path), (grade, "GRADES_PATH", self.grades_path)):
            patch = mock.patch.object(target, name, value)
            patch.start()
            self.addCleanup(patch.stop)
        self.search = FakeSearch({(QUERY, 1): [product("1", 1200), product("2", 600)]})
        self.zap = FakeZap()
        self.slept = []

    def picked(self, *rows: dict):
        for row in rows:
            journal.append(self.picks_path, row)

    def grade(self, today: date = DUE) -> list[dict]:
        return grade_due(today, CFG, search=self.search, zap=self.zap, sleep=self.slept.append)

    def grades(self) -> list[dict]:
        return [{key: value for key, value in row.items() if key != "t"} for row in journal.read(self.grades_path)]

    def test_nothing_is_graded_before_day_28(self):
        self.picked(pick_row("1"))
        self.assertEqual(self.grade(DUE - timedelta(days=1)), [])
        self.assertEqual((self.search.asked, self.zap.asked), ([], []))
        self.assertFalse(self.grades_path.exists())
        self.assertEqual(len(self.grade(DUE)), 1)

    def test_a_grade_holds_the_day_28_readings_and_both_zap_readings(self):
        self.picked(pick_row("1"), pick_row("2", arm="control"))
        self.zap.counts = {"Stand 1": ZapCount(7, 9, "a listing"), QUERY: ZapCount(9, 3, "a listing")}
        written = self.grade()
        same_item, same_type = {"offers": 7, "stores": 9}, {"offers": 9, "stores": 3}
        self.assertEqual(written, [
            {
                "week": "2026-11-29", "arm": "pick", "product_id": "1", "counted": True, "sold_day28": 1200,
                "zap_day28": {"same_item": same_item, "same_type": same_type},
                "a": True, "b_same_item": False, "b_same_type": True, "status": "graded",
            },
            {
                "week": "2026-11-29", "arm": "control", "product_id": "2", "counted": True, "sold_day28": 600,
                "zap_day28": {"same_item": {"offers": 7, "stores": 3}, "same_type": same_type},
                "a": False, "b_same_item": False, "b_same_type": True, "status": "graded",
            },
        ])
        self.assertEqual(self.grades(), written)

    def test_counted_is_copied_from_the_pick(self):
        self.picked({**pick_row("1"), "counted": False})
        self.assertEqual([row["counted"] for row in self.grade()], [False])

    def test_one_page_read_per_query_and_page_and_one_same_type_count_per_query(self):
        self.search.pages[(QUERY, 2)] = [product("3", 900)]
        self.search.pages[("desk organizer", 1)] = [product("4", 900)]
        self.picked(pick_row("1"), pick_row("2", arm="control"), pick_row("3", page=2), pick_row("4", query="desk organizer"))
        self.assertEqual(len(self.grade()), 4)
        self.assertEqual(self.search.asked, [("desk organizer", 1), (QUERY, 1), (QUERY, 2)])  # sorted, not as picked
        self.assertEqual(sorted(self.zap.asked), sorted(["Stand 1", "Stand 2", "Stand 3", "Stand 4", QUERY, "desk organizer"]))
        self.assertEqual(self.slept, [PAUSE] * 5)  # a pause between counts, none before the first

    def test_pages_are_read_in_sorted_order_so_a_spent_budget_falls_on_pages_not_on_an_arm(self):
        spent = Unreadable("the week's 40 AliExpress pages are spent")
        on_page = {1: ["11", "12"], 2: ["21", "22"], 3: ["31", "32"], 4: ["41", "42"]}  # a pick and a control a page
        # The journal holds the picks first, those of the last pages at the top: read in that order, the
        # budget would go to the picks' pages and leave the controls of pages 1 and 2 unread.
        for arm, place in (("pick", 0), ("control", 1)):
            self.picked(*(pick_row(on_page[page][place], arm=arm, page=page) for page in (4, 3, 2, 1)))

        class Budget(FakeSearch):
            """The page counter runs out after two pages: every later read is refused."""

            def __call__(self, query, page):
                self.asked.append((query, page))
                if len(self.asked) > 2:
                    raise spent
                return [product(pid, 1200) for pid in on_page[page]]

        self.search = Budget({})
        written = self.grade()
        self.assertEqual(self.search.asked, [(QUERY, 1), (QUERY, 2), (QUERY, 3), (QUERY, 4)])
        self.assertEqual(sorted((row["product_id"], row["arm"]) for row in written),
                         [("11", "pick"), ("12", "control"), ("21", "pick"), ("22", "control")])
        self.assertEqual({row["status"] for row in written}, {"graded"})
        # The rows of pages 3 and 4 wait, a pick and a control of each, and are read on the next day.
        self.search = FakeSearch({(QUERY, page): [product(pid, 1200) for pid in ids] for page, ids in on_page.items()})
        later = self.grade(DUE + timedelta(days=1))
        self.assertEqual(self.search.asked, [(QUERY, 3), (QUERY, 4)])
        self.assertEqual(sorted((row["product_id"], row["arm"]) for row in later),
                         [("31", "pick"), ("32", "control"), ("41", "pick"), ("42", "control")])

    def test_a_page_no_due_row_sits_on_is_not_read(self):
        self.picked(pick_row("1"), pick_row("3", page=2, week=WEEK + timedelta(days=7)))  # page 2 is not due yet
        self.assertEqual(len(self.grade()), 1)
        self.assertEqual(self.search.asked, [(QUERY, 1)])

    def test_missing_product_is_not_a_hit_for_either_arm(self):
        self.picked(pick_row("8"), pick_row("9", arm="control"), pick_row("1"))
        written = self.grade()
        for row, arm in zip(written, ("pick", "control")):
            self.assertEqual(row, {
                "week": "2026-11-29", "arm": arm, "product_id": row["product_id"], "counted": True, "sold_day28": None,
                "zap_day28": None, "a": False, "b_same_item": None, "b_same_type": None, "status": "missing",
            })
        self.assertEqual([row["status"] for row in written], ["missing", "missing", "graded"])
        self.assertEqual(self.search.asked, [(QUERY, 1)])  # the search page of day 0, never an item page
        self.assertEqual(self.zap.asked, ["Stand 1", QUERY])  # a product that is gone has nothing to compare

    def test_unreadable_day_retries_then_marks_unreadable(self):
        self.search.pages[(QUERY, 1)] = Unreadable("a login or captcha page came back")
        self.picked(pick_row("1"), pick_row("2", arm="control"))
        day = DUE
        while day < LAST_TRY:
            self.assertEqual(self.grade(day), [])
            day += timedelta(days=1)
        self.assertFalse(self.grades_path.exists())  # no miss from missing data
        self.assertEqual(len(self.search.asked), CFG["grade_retry_days"])
        written = self.grade(LAST_TRY)
        self.assertEqual([(row["arm"], row["status"], row["a"]) for row in written], [("pick", "unreadable", None), ("control", "unreadable", None)])
        self.assertEqual(self.grades(), written)
        self.assertEqual(self.grade(LAST_TRY + timedelta(days=1)), [])  # settled: not read again

    def test_a_page_that_comes_back_on_a_retry_day_is_graded(self):
        self.search.pages[(QUERY, 1)] = Unreadable("AliExpress did not answer: TimeoutError")
        self.picked(pick_row("1"))
        self.assertEqual(self.grade(DUE), [])
        self.search.pages[(QUERY, 1)] = [product("1", 1200)]
        self.assertEqual([row["status"] for row in self.grade(DUE + timedelta(days=2))], ["graded"])

    def test_unreadable_zap_holds_back_only_the_rows_it_touches(self):
        self.search.pages[("desk organizer", 1)] = [product("4", 900)]
        self.picked(pick_row("1"), pick_row("2", arm="control"), pick_row("4", query="desk organizer"))
        self.zap.counts = {"Stand 1": Unreadable("Zap did not answer: TimeoutError")}
        self.assertEqual([row["product_id"] for row in self.grade()], ["2", "4"])
        self.zap = FakeZap()
        self.assertEqual([row["product_id"] for row in self.grade(DUE + timedelta(days=1))], ["1"])
        self.assertEqual(self.zap.asked, ["Stand 1", QUERY])  # the graded rows are not read again
        self.assertEqual([row["product_id"] for row in self.grades()], ["2", "4", "1"])

        # A same_type count that fails holds back every product of that query, and is asked once.
        self.picked(pick_row("1", week=WEEK + timedelta(days=7)), pick_row("2", arm="control", week=WEEK + timedelta(days=7)))
        self.zap = FakeZap({QUERY: Unreadable("Zap's search failed")})
        self.assertEqual(self.grade(DUE + timedelta(days=7)), [])
        self.assertEqual(self.zap.asked.count(QUERY), 1)
        self.zap.counts = {"Stand 2": Unreadable("Zap's search failed")}
        last = self.grade(LAST_TRY + timedelta(days=7))
        self.assertEqual([(row["product_id"], row["status"]) for row in last], [("1", "graded"), ("2", "unreadable")])

    def test_an_empty_page_or_a_card_without_a_sold_count_is_unreadable_not_a_miss(self):
        self.search.pages[(QUERY, 1)] = []  # a page that held products on day 0: a failed read, not 2 removals
        self.picked(pick_row("1"), pick_row("2", arm="control"))
        self.assertEqual(self.grade(), [])
        self.search.pages[(QUERY, 1)] = [product("1", None), product("2", 600)]
        self.assertEqual([row["product_id"] for row in self.grade()], ["2"])
        self.assertEqual([(row["product_id"], row["status"]) for row in self.grade(LAST_TRY)], [("1", "unreadable")])

    def test_a_graded_row_is_not_graded_again(self):
        self.picked(pick_row("1"))
        self.assertEqual(len(self.grade()), 1)
        asked = list(self.search.asked)
        self.assertEqual(self.grade(DUE + timedelta(days=1)), [])
        self.assertEqual(self.search.asked, asked)
        self.assertEqual(len(self.grades()), 1)

    def test_the_same_product_in_two_weeks_is_graded_for_each(self):
        later = WEEK + timedelta(days=7)
        self.picked(pick_row("1"), pick_row("1", arm="control", week=later))
        self.assertEqual([row["week"] for row in self.grade(DUE)], ["2026-11-29"])
        self.assertEqual([(row["week"], row["arm"]) for row in self.grade(DUE + timedelta(days=7))], [("2026-12-06", "control")])

    def test_a_torn_journal_stops_the_grading(self):
        self.picked(pick_row("1"))
        whole = self.picks_path.read_bytes()
        with open(self.picks_path, "ab") as f:
            f.write(b'{"week": "2026-11-29", "arm": "con')
        with self.assertRaises(TornJournal):
            self.grade()
        self.picks_path.write_bytes(whole)
        self.grades_path.write_bytes(b'{"week": "2026-11-29", "arm": "pi\n')
        with self.assertRaises(TornJournal):
            self.grade()
        self.assertEqual((self.search.asked, self.zap.asked), ([], []))
        self.assertEqual(self.grades_path.read_bytes(), b'{"week": "2026-11-29", "arm": "pi\n')


if __name__ == "__main__":
    unittest.main()
