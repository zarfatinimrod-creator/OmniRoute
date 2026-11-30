"""Picks and controls: a seeded stratified draw, and a week recorded whole or not at all."""
import tempfile
import unittest
from collections import Counter
from datetime import date
from pathlib import Path
from unittest import mock

from shopbot import gate, grade, journal, picks, pool
from shopbot.config import load_config
from shopbot.journal import TornJournal
from shopbot.picks import draw_controls, prompt_sha, record
from shopbot.sources.aliexpress import Unreadable
from shopbot.sources.zap import ZapCount

WEEK = date(2026, 11, 30)
CFG = load_config()
MODEL = CFG["picker"]["model"]
PAUSE = CFG["zap_min_seconds_between_calls"]
STRATA = [("<1000", "<10"), ("1000-10000", "10-25"), ("10000+", "25-75")]


def pool_row(pid: str, stratum=STRATA[0], query: str = "phone stand", page: int = 1) -> dict:
    return {
        "product_id": pid,
        "title": f"Stand {pid}",
        "sold_floor": 500,
        "queries": {"same_item": f"Stand {pid}", "same_type": query},
        "query": query,
        "page": page,
        "sold_band": stratum[0],
        "price_band": stratum[1],
    }


def week_pool(per_stratum: int = 20) -> list[dict]:
    """A pool of three strata, ids "0".."59": stratum k holds the ids k*20 .. k*20+19."""
    return [pool_row(str(k * per_stratum + i), stratum) for k, stratum in enumerate(STRATA) for i in range(per_stratum)]


def stratum(row: dict) -> tuple:
    return row["sold_band"], row["price_band"]


class WatchedFile:
    """Stands in for the file journal opens: keeps every write, and with `cut` set writes only the
    start of the data (ending inside a row) and fails, as a write that died part way."""

    def __init__(self, file, writes: list, cut: bool):
        self.file, self.writes, self.cut = file, writes, cut

    def write(self, data: bytes):
        self.writes.append(data)
        if self.cut:
            self.file.write(data[: data.index(b"\n", len(data) // 2) + 20])
            self.file.flush()
            raise OSError("the write was cut")
        return self.file.write(data)

    def __getattr__(self, name):
        return getattr(self.file, name)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.file.close()
        return False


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


class DrawTest(unittest.TestCase):
    def test_controls_never_overlap_picks_and_match_strata(self):
        rows = week_pool()
        chosen = {str(i) for i in range(9)} | {str(i) for i in range(20, 25)} | {"40"}  # 9, 5 and 1 a stratum
        controls = draw_controls(rows, chosen, 15, "2026-11-30")
        ids = [row["product_id"] for row in controls]
        self.assertEqual(len(set(ids)), 15)
        self.assertFalse(set(ids) & chosen)
        self.assertEqual(Counter(map(stratum, controls)), {STRATA[0]: 9, STRATA[1]: 5, STRATA[2]: 1})

    def test_short_stratum_is_filled_from_the_nearest_one(self):
        # The picks take 5 of the 6 products of the lowest stratum, so it has 1 control to give.
        rows = [pool_row(str(i), STRATA[0]) for i in range(6)]
        rows += [pool_row(str(i), STRATA[1]) for i in range(20, 30)] + [pool_row(str(i), STRATA[2]) for i in range(40, 50)]
        controls = draw_controls(rows, {"0", "1", "2", "3", "4"}, 5, "2026-11-30")
        self.assertEqual(Counter(map(stratum, controls)), {STRATA[0]: 1, STRATA[1]: 4})  # the neighbour, not the far end

    def test_draw_is_reproducible_for_the_same_week(self):
        rows, chosen = week_pool(), {str(i) for i in range(15)}
        first = draw_controls(rows, chosen, 15, "2026-11-30")
        self.assertEqual(draw_controls(rows, chosen, 15, "2026-11-30"), first)
        self.assertEqual(draw_controls(rows[::-1], chosen, 15, "2026-11-30"), first)  # the file's order plays no part
        self.assertNotEqual(draw_controls(rows, chosen, 15, "2026-12-07"), first)  # another week, another draw

    def test_a_pool_too_small_gives_what_it_has(self):
        rows = week_pool(per_stratum=2)
        self.assertEqual(len(draw_controls(rows, {"0", "1"}, 15, "2026-11-30")), 4)

    def test_controls_match_the_picks_page_by_page(self):
        # One sold band and one price band, three pages of 20: ids 0-19 on page 1, 20-39 on page 2, 40-59 on page 3.
        rows = [pool_row(str(i), page=1 + i // 20) for i in range(60)]
        chosen = {str(i) for i in range(9)} | {str(i) for i in range(20, 25)} | {"40"}  # 9, 5 and 1 a page
        controls = draw_controls(rows, chosen, 15, "2026-11-30")
        self.assertFalse({row["product_id"] for row in controls} & chosen)
        self.assertEqual(Counter(row["page"] for row in controls), {1: 9, 2: 5, 3: 1})
        # The page is one part of the stratum, beside the two bands.
        rows = [pool_row(str(i), STRATA[i % 2], page=1 + i // 20) for i in range(60)]
        chosen = {"0", "2", "4", "21", "23", "25", "41"}  # page 1 low band x3, page 2 middle band x3, page 3 middle band x1
        controls = draw_controls(rows, chosen, 7, "2026-11-30")
        cells = Counter((row["sold_band"], row["price_band"], row["page"]) for row in controls)
        self.assertEqual(cells, {(*STRATA[0], 1): 3, (*STRATA[1], 2): 3, (*STRATA[1], 3): 1})

    def test_a_short_page_is_filled_from_the_nearest_page(self):
        # The picks take 5 of the 6 products of page 1, so page 1 has 1 control to give.
        rows = [pool_row(str(i), page=1) for i in range(6)]
        rows += [pool_row(str(i), page=2) for i in range(20, 30)] + [pool_row(str(i), page=3) for i in range(40, 50)]
        controls = draw_controls(rows, {"0", "1", "2", "3", "4"}, 5, "2026-11-30")
        self.assertEqual(Counter(row["page"] for row in controls), {1: 1, 2: 4})  # page 2, not page 3


class RecordTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        self.picks_path = self.dir / "picks.jsonl"
        self.registration = self.dir / "registration.json"
        self.prompt = self.dir / "picker.md"
        self.prompt.write_text("Pick the products most likely to become hits.\n", encoding="utf-8")
        for target, name, value in (
            (pool, "POOL_DIR", self.dir / "pool"),
            (picks, "PICKS_PATH", self.picks_path),
            (picks, "REGISTRATION_PATH", self.registration),
        ):
            patch = mock.patch.object(target, name, value)
            patch.start()
            self.addCleanup(patch.stop)
        journal.write_once(pool.pool_path(WEEK), week_pool())
        self.ids = [str(i) for i in range(15)]
        self.zap = FakeZap()
        self.slept = []

    def recorded_earlier(self, ids, week=date(2026, 11, 23)):
        """These products were recorded in an earlier week: the first half as picks, the rest as controls."""
        for place, pid in enumerate(ids):
            journal.append(self.picks_path, {"week": week.isoformat(), "arm": "pick" if place < len(ids) / 2 else "control",
                                             "product_id": pid, "model": MODEL, "counted": False})

    def record(self, ids=None, week=WEEK, model=MODEL):
        return record(week, self.ids if ids is None else ids, model, self.prompt, CFG, zap=self.zap, sleep=self.slept.append)

    def rows(self):
        return journal.read(self.picks_path)

    def register(self, sha: str):
        journal.write_once(self.registration, [{"zap_reading": "same_type", "n_per_group": 60, "prompt_sha": sha, "model": MODEL}])

    def test_prompt_sha_is_the_start_of_the_files_sha256(self):
        self.prompt.write_bytes(b"abc")
        self.assertEqual(prompt_sha(self.prompt), "ba7816bf8f01")

    def test_record_writes_one_row_per_pick_and_control(self):
        self.assertEqual(self.record(), (15, 15))
        rows = self.rows()
        chosen = [row for row in rows if row["arm"] == "pick"]
        controls = [row for row in rows if row["arm"] == "control"]
        self.assertEqual(len(rows), 30)
        self.assertEqual([row["product_id"] for row in chosen], self.ids)
        self.assertEqual([row["rank"] for row in chosen], list(range(1, 16)))  # 1 = best, the order given
        self.assertFalse(any("rank" in row for row in controls))
        self.assertFalse({row["product_id"] for row in controls} & set(self.ids))
        self.assertEqual(len({row["product_id"] for row in controls}), 15)
        for row in rows:
            self.assertEqual(row["week"], "2026-11-30")
            self.assertEqual(row["model"], MODEL)
            self.assertEqual(row["prompt_sha"], prompt_sha(self.prompt))
            self.assertEqual(row["readings"], pool_row(row["product_id"], stratum(row["readings"])))

    def test_record_refuses_unknown_id_and_second_week_write(self):
        with self.assertRaisesRegex(ValueError, "refused.*999"):
            self.record(self.ids[:-1] + ["999"])
        self.assertFalse(self.picks_path.exists())
        self.assertEqual(self.zap.asked, [])  # refused before Zap is asked anything
        self.record()
        written = self.picks_path.read_bytes()
        with self.assertRaisesRegex(ValueError, "refused.*2026-11-30"):
            self.record([str(i) for i in range(20, 35)])
        self.assertEqual(self.picks_path.read_bytes(), written)

    def test_record_refuses_a_wrong_count_a_repeated_id_and_a_week_without_a_pool(self):
        refusals = (
            (self.ids[:14], WEEK),  # under picks_min
            ([str(i) for i in range(21)], WEEK),  # over picks_max
            (self.ids[:14] + ["0"], WEEK),  # one product twice
            (self.ids, date(2026, 12, 7)),  # no pool for that week
        )
        for ids, week in refusals:
            with self.assertRaisesRegex(ValueError, "refused"):
                self.record(ids, week)
        self.assertFalse(self.picks_path.exists())
        self.assertEqual(self.zap.asked, [])

    def test_record_refuses_a_pool_too_small_for_the_controls(self):
        small = date(2026, 12, 7)
        journal.write_once(pool.pool_path(small), week_pool(per_stratum=8))  # 24 products: 15 picks leave 9
        with self.assertRaisesRegex(ValueError, "refused.*9"):
            self.record(week=small)
        self.assertFalse(self.picks_path.exists())

    def test_record_refuses_a_torn_pool_or_picks_journal(self):
        with open(pool.pool_path(WEEK), "ab") as f:
            f.write(b'{"product_id": "77", "tit')
        with self.assertRaisesRegex(ValueError, "refused.*torn"):
            self.record()
        self.assertFalse(self.picks_path.exists())

        other = date(2026, 12, 7)
        journal.write_once(pool.pool_path(other), week_pool())
        self.picks_path.write_bytes(b'{"week": "2026-11-23", "arm": "pi\n')
        with self.assertRaisesRegex(ValueError, "refused.*torn"):
            self.record(week=other)
        self.assertEqual(self.picks_path.read_bytes(), b'{"week": "2026-11-23", "arm": "pi\n')
        self.assertEqual(self.zap.asked, [])
        # A torn registration would read as the pilot and turn a counted week into an uncounted one.
        self.picks_path.unlink()
        self.registration.write_bytes(b'{"zap_reading": "same_ty')
        with self.assertRaisesRegex(ValueError, "refused.*torn"):
            self.record(week=other)
        self.assertFalse(self.picks_path.exists())
        self.assertEqual(self.zap.asked, [])
        self.assertFalse(issubclass(TornJournal, ValueError))  # the readers' stop (Task 7), not a refused input

    def test_record_refuses_a_product_recorded_in_an_earlier_week(self):
        self.recorded_earlier(["3", "55"])  # "3" as a pick, "55" as a control
        written = self.picks_path.read_bytes()
        for ids in (self.ids, self.ids[:14] + ["55"]):
            with self.assertRaisesRegex(ValueError, r"refused: one product, one trial.*\b(3|55) \(2026-11-23\)") as refused:
                self.record(ids)
            # The slot reads "already recorded" as "this week's picks are written": these words are not that.
            self.assertNotIn("already recorded", str(refused.exception))
        self.assertEqual(self.picks_path.read_bytes(), written)
        self.assertEqual(self.zap.asked, [])
        self.assertEqual(self.record([str(i) for i in range(20, 35)]), (15, 15))  # other products of the pool are free

    def test_controls_are_drawn_only_from_products_never_recorded(self):
        # Picks 0-14; of the other 45, the 30 products 30-59 were recorded before: 15-29 are all that is left.
        self.recorded_earlier([str(i) for i in range(30, 60)])
        self.assertEqual(self.record(), (15, 15))
        controls = [row["product_id"] for row in self.rows() if row["week"] == "2026-11-30" and row["arm"] == "control"]
        self.assertEqual(sorted(controls, key=int), [str(i) for i in range(15, 30)])

    def test_products_recorded_before_leave_too_few_controls(self):
        self.recorded_earlier([str(i) for i in range(29, 60)])  # 14 products are left for 15 controls
        written = self.picks_path.read_bytes()
        with self.assertRaisesRegex(ValueError, "refused: the pool leaves 14 products for 15 controls"):
            self.record()
        self.assertEqual(self.picks_path.read_bytes(), written)

    def test_a_product_of_this_week_or_a_later_one_is_not_an_earlier_trial(self):
        self.recorded_earlier(["3", "20"], week=date(2026, 12, 7))  # a later week, recorded first
        self.assertEqual(self.record(), (15, 15))

    def watch_the_journal(self, cut: bool = False) -> tuple[list, mock.Mock]:
        """Every write to a journal file from here on is kept; returns the writes and the fsync mock."""
        writes = []
        opened = mock.patch.object(journal, "open", lambda *args: WatchedFile(open(*args), writes, cut), create=True)
        synced = mock.patch.object(journal.os, "fsync")
        opened.start()
        self.addCleanup(opened.stop)
        self.addCleanup(synced.stop)
        return writes, synced.start()

    def test_the_week_is_written_in_one_write_with_one_fsync(self):
        self.recorded_earlier(["55"])
        before = self.picks_path.read_bytes()
        writes, fsync = self.watch_the_journal()
        self.assertEqual(self.record(), (15, 15))
        self.assertEqual((len(writes), fsync.call_count), (1, 1))
        self.assertEqual(writes[0].count(b"\n"), 30)  # the 15 picks and the 15 controls, one line each
        self.assertEqual(self.picks_path.read_bytes(), before + writes[0])
        self.assertEqual(len({row["t"] for row in self.rows() if row["week"] == "2026-11-30"}), 1)  # one moment for the week

    def test_a_write_cut_part_way_leaves_a_torn_line_and_the_gate_refuses(self):
        for target, name in ((grade, "GRADES_PATH"), (gate, "GATE_PATH")):
            patch = mock.patch.object(target, name, self.dir / name)
            patch.start()
            self.addCleanup(patch.stop)
        self.register(prompt_sha(self.prompt))
        self.watch_the_journal(cut=True)
        with self.assertRaises(OSError):
            self.record()
        # Part of the week reached the disk. It is not a short week of whole rows: the last line is torn.
        self.assertTrue(0 < len(self.rows()) < 30)
        self.assertTrue(journal.read_torn(self.picks_path))
        with self.assertRaises(TornJournal):
            gate.gate_status(CFG)
        with self.assertRaisesRegex(ValueError, "refused.*torn"):
            self.record()

    def test_pilot_rows_are_not_counted(self):
        self.record()  # no registration.json: the pilot
        self.assertEqual({row["counted"] for row in self.rows()}, {False})

    def test_rows_are_counted_once_the_prompt_is_registered(self):
        self.register(prompt_sha(self.prompt))
        self.record()
        self.assertEqual({row["counted"] for row in self.rows()}, {True})

    def test_prompt_change_marks_rows_not_counted(self):
        self.register(prompt_sha(self.prompt))
        self.prompt.write_text("Pick the cheapest products.\n", encoding="utf-8")
        self.record()
        self.assertEqual({row["counted"] for row in self.rows()}, {False})

    def test_zap_day0_is_read_for_both_arms_and_once_per_pool_query(self):
        other = date(2026, 12, 7)
        rows = week_pool()
        for row in rows[::2]:
            row["query"] = row["queries"]["same_type"] = "desk organizer"
        journal.write_once(pool.pool_path(other), rows)
        self.zap.counts = {"Stand 0": ZapCount(0, 0, None), "desk organizer": ZapCount(120, 10, "a listing")}
        self.record(week=other)
        written = self.rows()
        self.assertEqual(len(written), 30)
        for row in written:
            item = {"offers": 0, "stores": 0} if row["product_id"] == "0" else {"offers": 7, "stores": 3}
            kind = {"offers": 120, "stores": 10} if row["readings"]["query"] == "desk organizer" else {"offers": 7, "stores": 3}
            self.assertEqual(row["zap_day0"], {"same_item": item, "same_type": kind})
        # one same_item count a product, one same_type count a pool query, a pause between counts
        self.assertEqual(sorted(self.zap.asked), sorted([f"Stand {row['product_id']}" for row in written] + ["phone stand", "desk organizer"]))
        self.assertEqual(self.slept, [PAUSE] * 31)

    def test_unreadable_zap_writes_nothing_and_the_rerun_draws_the_same_controls(self):
        ids = lambda arm: [row["product_id"] for row in self.rows() if row["arm"] == arm]
        self.zap.counts = {"phone stand": Unreadable("Zap did not answer")}  # the last count of the run
        with self.assertRaises(Unreadable):
            self.record()
        self.assertFalse(self.picks_path.exists())
        failed = [query for query in self.zap.asked if query != "phone stand"]

        self.zap = FakeZap()
        self.assertEqual(self.record(), (15, 15))
        self.assertEqual(ids("pick"), self.ids)
        asked = [query for query in self.zap.asked if query != "phone stand"]
        self.assertEqual(asked, failed)  # the same products were read: the draw repeated
        self.assertEqual([f"Stand {pid}" for pid in ids("pick") + ids("control")], asked)


class PickerPromptTest(unittest.TestCase):
    def test_the_config_names_the_picker_prompt_in_the_repository(self):
        text = (picks.ROOT / CFG["picker"]["prompt"]).read_text(encoding="utf-8")
        self.assertTrue(text.isascii())  # written in English
        for said in ("28 days", "upper bound", "list price", "one line"):
            self.assertIn(said, text)
        self.assertIn(f"{CFG['picks_min']}-{CFG['picks_max']}", text)


if __name__ == "__main__":
    unittest.main()
