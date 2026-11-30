"""The gate: the sample size, Fisher's exact test, a registration written once, a gate read once."""
import math
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path
from unittest import mock

from shopbot import gate, grade, journal, picks
from shopbot.config import ROOT, load_config
from shopbot.gate import fisher_one_sided, gate_power, gate_status, register, sample_size, size_for_power
from shopbot.journal import TornJournal

CFG = load_config()
MODEL = CFG["picker"]["model"]
FALLBACK = "another-model"
CAP = CFG["gate"]["cap_weeks"]
NUMBERS = ("counted_picks", "counted_controls", "hits_picks", "hits_controls", "rate_picks", "rate_controls", "p", "ready", "passed")


class MathTest(unittest.TestCase):
    def test_fisher_matches_known_value(self):  # 5/62 vs 0/62
        self.assertEqual(round(fisher_one_sided(5, 62, 0, 62), 4), 0.0287)

    def test_fisher_by_hand(self):
        # 3/4 vs 1/4, 4 hits of 8: P(3) + P(4) = (C(4,3)C(4,1) + C(4,4)C(4,0)) / C(8,4) = 17/70
        self.assertAlmostEqual(fisher_one_sided(3, 4, 1, 4), 17 / 70)
        self.assertEqual(fisher_one_sided(0, 62, 3, 62), 1.0)  # no pick hit is never evidence for the picks
        self.assertEqual(fisher_one_sided(0, 0, 0, 0), 1.0)
        self.assertLess(fisher_one_sided(10, 62, 2, 62), fisher_one_sided(6, 62, 2, 62))

    def test_sample_size_grows_as_edge_shrinks(self):
        self.assertGreater(sample_size(0.10, 2.0, 0.05, 0.8), sample_size(0.10, 3.0, 0.05, 0.8))

    def test_sample_size_by_hand(self):
        # p0 0.10, p1 0.20: ((1.6449 * sqrt(2 * 0.15 * 0.85) + 0.8416 * sqrt(0.09 + 0.16)) / 0.10) ** 2 = 156.6
        self.assertEqual(sample_size(0.10, 2.0, 0.05, 0.8), 157)
        self.assertGreater(sample_size(0.05, 2.0, 0.05, 0.8), 157)  # a rarer hit needs more products

    def test_sample_size_refuses_rates_it_cannot_size(self):
        for p0, ratio in ((0.0, 2.0), (0.6, 2.0), (0.1, 1.0), (-0.1, 2.0)):
            with self.assertRaisesRegex(ValueError, "refused"):
                sample_size(p0, ratio, 0.05, 0.8)

    def test_sample_size_says_it_is_not_the_gates_power(self):
        self.assertIn("not the gate's power", " ".join(sample_size.__doc__.split()))

    def test_gate_power_of_the_full_rule(self):
        # The z-test size "for 80% power at 2x" passes the real gate about half the time: the
        # observed rate must itself be double, and a true 2x edge shows as double half the time.
        self.assertTrue(0.50 <= gate_power(0.10, 2.0, 157, CFG) <= 0.56, gate_power(0.10, 2.0, 157, CFG))
        self.assertTrue(0.79 <= gate_power(0.10, 3.0, 60, CFG) <= 0.85, gate_power(0.10, 3.0, 60, CFG))

    def test_gate_power_matches_the_plain_enumeration_with_fisher(self):
        ratio, alpha = CFG["gate"]["ratio"], CFG["gate"]["alpha"]
        for n, p0, true_ratio in ((12, 0.2, 3.0), (9, 0.5, 2.0), (7, 0.3, 1.0), (1, 0.4, 2.0)):
            p1 = min(1.0, true_ratio * p0)
            term = lambda k, p: math.comb(n, k) * p**k * (1 - p) ** (n - k)
            plain = sum(
                term(a, p1) * term(b, p0)
                for a in range(n + 1)
                for b in range(n + 1)
                if a / n >= ratio * (b / n) and fisher_one_sided(a, n, b, n) < alpha
            )
            with self.subTest(n=n, p0=p0, true_ratio=true_ratio):
                self.assertAlmostEqual(gate_power(p0, true_ratio, n, CFG), plain, places=12)

    def test_gate_power_at_the_edges(self):
        self.assertLess(gate_power(0.10, 1.0, 157, CFG), CFG["gate"]["alpha"])  # no edge: under alpha
        self.assertEqual(gate_power(0.0, 2.0, 60, CFG), 0.0)  # nothing ever hits
        self.assertGreater(gate_power(0.10, 3.0, 60, CFG), gate_power(0.10, 3.0, 30, CFG))
        # The pick rate stops at 1: every pick hits, and the gate passes when 10 or fewer of 20 controls do.
        at_most_half = sum(math.comb(20, b) for b in range(11)) / 2**20
        self.assertAlmostEqual(gate_power(0.5, 3.0, 20, CFG), at_most_half, places=12)
        for p0, true_ratio, n in ((-0.1, 2.0, 60), (1.1, 2.0, 60), (0.1, -1.0, 60), (0.1, 2.0, 0)):
            with self.assertRaisesRegex(ValueError, "refused"):
                gate_power(p0, true_ratio, n, CFG)

    def test_size_for_power_is_the_smallest_size_that_reaches_it(self):
        power = CFG["gate"]["power"]
        n = size_for_power(0.10, 3.0, CFG)
        self.assertTrue(50 <= n <= 62, n)
        self.assertGreaterEqual(gate_power(0.10, 3.0, n, CFG), power)
        self.assertTrue(all(gate_power(0.10, 3.0, smaller, CFG) < power for smaller in range(1, n)))
        self.assertEqual(size_for_power(0.10, 3.0, CFG, power=power), n)
        self.assertLess(size_for_power(0.10, 3.0, CFG, power=0.5), n)
        self.assertIsNone(size_for_power(0.10, 3.0, CFG, n_max=n - 1))
        self.assertEqual(size_for_power(0.10, 3.0, CFG, n_max=n), n)

    def test_no_size_under_the_cap_gives_80_percent_at_a_true_2x_edge(self):
        self.assertEqual(CFG["gate"]["cap_weeks"] * CFG["picks_max"], 240)  # the default n_max
        self.assertIsNone(size_for_power(0.10, 2.0, CFG))


class StateTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        self.paths = {
            "picks": self.dir / "picks.jsonl",
            "registration": self.dir / "registration.json",
            "grades": self.dir / "grades.jsonl",
            "gate": self.dir / "gate.json",
        }
        for target, name, key in (
            (picks, "PICKS_PATH", "picks"),
            (picks, "REGISTRATION_PATH", "registration"),
            (grade, "GRADES_PATH", "grades"),
            (gate, "GATE_PATH", "gate"),
        ):
            patch = mock.patch.object(target, name, self.paths[key])
            patch.start()
            self.addCleanup(patch.stop)
        self.next_id = 0

    def graded(self, arm: str, n: int, hits: int = 0, week: str = "2026-12-06", model: str = MODEL, **changes):
        """n graded products of the arm in that week, the first `hits` of them hits under both readings."""
        for i in range(n):
            self.next_id += 1
            key = {"week": week, "arm": arm, "product_id": str(self.next_id)}
            journal.append(self.paths["picks"], {**key, "model": model, "counted": changes.get("counted", True)})
            journal.append(self.paths["grades"], {
                **key, "counted": True, "sold_day28": 1200, "zap_day28": None,
                "a": i < hits, "b_same_item": i < hits, "b_same_type": i < hits, "status": "graded", **changes,
            })

    def both(self, n: int, hits_picks: int, hits_controls: int, **more):
        self.graded("pick", n, hits_picks, **more)
        self.graded("control", n, hits_controls, **more)

    def waiting(self, arm: str, n: int, week: str = "2026-12-06") -> list[dict]:
        """n counted products of the arm in that week with no grade yet; returns their keys."""
        keys = []
        for _ in range(n):
            self.next_id += 1
            keys.append({"week": week, "arm": arm, "product_id": str(self.next_id)})
            journal.append(self.paths["picks"], {**keys[-1], "model": MODEL, "counted": True})
        return keys

    def weeks(self, n: int) -> list[str]:
        """The first n week dates, a week apart."""
        return [(date(2026, 12, 6) + timedelta(weeks=i)).isoformat() for i in range(n)]

    def clear(self):
        for path in self.paths.values():
            path.unlink(missing_ok=True)


class RegisterTest(StateTest):
    def test_register_writes_the_frozen_numbers(self):
        register("same_type", 62, "the controller")
        (row,) = journal.read(self.paths["registration"])
        self.assertEqual(sorted(row), ["by", "model", "n_per_group", "prompt_sha", "registered_at", "zap_reading"])
        self.assertEqual((row["zap_reading"], row["n_per_group"], row["by"]), ("same_type", 62, "the controller"))
        self.assertEqual(row["model"], MODEL)
        self.assertEqual(row["prompt_sha"], picks.prompt_sha(ROOT / CFG["picker"]["prompt"]))
        self.assertRegex(row["registered_at"], r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\+00:00$")

    def test_register_twice_refused(self):
        register("same_type", 62, "the controller")
        written = self.paths["registration"].read_bytes()
        with self.assertRaisesRegex(ValueError, "refused.*already"):
            register("same_item", 80, "someone else")
        self.assertEqual(self.paths["registration"].read_bytes(), written)

    def test_register_refuses_an_unknown_reading_or_size(self):
        for reading, n in (("stores", 62), ("same_type", 0), ("same_type", -5), ("same_type", 62.5), ("same_type", True)):
            with self.assertRaisesRegex(ValueError, "refused"):
                register(reading, n, "the controller")
        with self.assertRaisesRegex(ValueError, "refused"):
            register("same_type", 62, "  ")
        self.assertFalse(self.paths["registration"].exists())


class GateTest(StateTest):
    def test_the_pilot_has_no_gate(self):
        self.both(70, 9, 1, counted=False)  # no registration: nothing counts
        status = gate_status(CFG)
        self.assertEqual((status["counted_picks"], status["counted_controls"], status["ready"], status["passed"]), (0, 0, False, False))
        self.assertFalse(self.paths["gate"].exists())

    def test_gate_waits_until_both_groups_reach_the_size(self):
        register("same_type", 62, "the controller")
        self.graded("pick", 62, 9)
        self.graded("control", 61, 0)
        status = gate_status(CFG)
        self.assertEqual([status[key] for key in NUMBERS], [62, 61, 9, 0, 9 / 62, 0.0, fisher_one_sided(9, 62, 0, 61), False, False])
        self.assertFalse(self.paths["gate"].exists())  # not ready: nothing is frozen
        self.graded("control", 1, 0)
        status = gate_status(CFG)
        self.assertEqual((status["ready"], status["passed"]), (True, True))
        self.assertEqual(journal.read(self.paths["gate"]), [status])

    def test_gate_read_once_and_frozen(self):
        register("same_type", 62, "the controller")
        self.both(62, 3, 2)
        first = gate_status(CFG)
        self.assertEqual((first["ready"], first["passed"], first["hits_picks"]), (True, False, 3))
        written = self.paths["gate"].read_bytes()
        self.graded("pick", 20, 20, week="2026-12-13")  # a later, lucky week
        self.assertEqual(gate_status(CFG), first)
        self.assertEqual(self.paths["gate"].read_bytes(), written)

    def test_gate_needs_double_rate_and_p_below_alpha(self):
        alpha = CFG["gate"]["alpha"]
        cases = (
            (5, 0, True),  # p 0.0287
            (20, 10, True),  # exactly double, p 0.03
            (40, 25, False),  # significant, but 1.6 times the controls
            (2, 1, False),  # double, but p 0.5
            (0, 0, False),
        )
        for hits_picks, hits_controls, passes in cases:
            with self.subTest(picks=hits_picks, controls=hits_controls):
                self.clear()
                register("same_type", 62, "the controller")
                self.both(62, hits_picks, hits_controls)
                status = gate_status(CFG)
                self.assertTrue(status["ready"])
                self.assertEqual(status["passed"], passes)
                self.assertEqual(status["p"], fisher_one_sided(hits_picks, 62, hits_controls, 62))
                double = status["rate_picks"] >= CFG["gate"]["ratio"] * status["rate_controls"]
                self.assertEqual(passes, double and status["p"] < alpha)

    def test_a_hit_needs_a_and_b_under_the_registered_reading(self):
        for reading, hits in (("same_type", 2), ("same_item", 3)):
            with self.subTest(reading=reading):
                self.clear()
                register(reading, 5, "the controller")
                self.graded("pick", 2, 2)
                self.graded("pick", 1, 1, b_same_type=False)  # more offers for the item only
                self.graded("pick", 1, 1, a=False)  # more offers, the "sold" floor did not move
                self.graded("pick", 1, 0)
                self.graded("control", 5, 0)
                self.assertEqual(gate_status(CFG)["hits_picks"], hits)

    def test_missing_counts_as_a_miss_and_unreadable_and_uncounted_rows_are_left_out(self):
        register("same_type", 10, "the controller")
        self.both(4, 2, 1)
        self.both(3, 0, 0, status="missing", a=False, b_same_item=None, b_same_type=None, sold_day28=None)
        self.both(2, 0, 0, status="unreadable", a=None, b_same_item=None, b_same_type=None, sold_day28=None)
        self.both(5, 5, 5, counted=False)  # a pilot week, or a week picked with another prompt
        status = gate_status(CFG)
        self.assertEqual([status[key] for key in NUMBERS[:6]], [7, 7, 2, 1, 2 / 7, 1 / 7])
        self.assertFalse(status["ready"])

    def test_gate_is_also_read_without_the_fallback_model_weeks(self):
        register("same_type", 62, "the controller")
        self.both(50, 6, 1)
        self.both(20, 9, 0, week="2026-12-13", model=FALLBACK)
        status = gate_status(CFG)
        self.assertEqual([status[key] for key in NUMBERS], [70, 70, 15, 1, 15 / 70, 1 / 70, fisher_one_sided(15, 70, 1, 70), True, True])
        without = status["without_fallback"]
        self.assertEqual(sorted(without), sorted(NUMBERS))
        # Read over the same weeks, short of the size as it is: ready as the main read, its own p (0.056).
        self.assertEqual([without[key] for key in NUMBERS], [50, 50, 6, 1, 6 / 50, 1 / 50, fisher_one_sided(6, 50, 1, 50), True, False])
        self.assertGreater(without["p"], CFG["gate"]["alpha"])
        self.assertEqual(journal.read(self.paths["gate"]), [status])

    def test_the_read_without_a_fallback_week_carries_its_own_verdict(self):
        on_model, fallback = self.weeks(2)
        for hits, passes in ((12, True), (3, False)):
            with self.subTest(hits=hits):
                self.clear()
                register("same_type", 62, "the controller")
                self.both(30, hits, 0, week=on_model)
                self.assertFalse(gate_status(CFG)["without_fallback"]["ready"])  # the main read is not ready, nor is this
                self.both(32, 20, 0, week=fallback, model=FALLBACK)
                status = gate_status(CFG)
                self.assertEqual((status["counted_picks"], status["ready"], status["passed"]), (62, True, True))
                without = status["without_fallback"]
                # 30 a group, under the registered 62: read all the same, the verdict is of its own rows.
                p = fisher_one_sided(hits, 30, 0, 30)
                self.assertEqual([without[key] for key in NUMBERS], [30, 30, hits, 0, hits / 30, 0.0, p, True, passes])
                self.assertEqual(passes, p < CFG["gate"]["alpha"])
                self.assertEqual(journal.read(self.paths["gate"])[0]["without_fallback"], without)

    def test_a_gate_first_read_late_gives_the_numbers_of_the_week_the_size_was_reached(self):
        def journals(weeks: int):
            self.clear()
            register("same_type", 12, "the controller")
            for week in self.weeks(3):
                self.both(4, 2, 0, week=week)
            for week in self.weeks(weeks)[3:]:
                self.both(4, 0, 4, week=week, model=FALLBACK)  # later weeks that would turn the result over

        journals(3)
        on_time = gate_status(CFG)
        self.assertEqual([on_time[key] for key in NUMBERS[:4]] + [on_time["passed"]], [12, 12, 6, 0, True])
        for weeks in (4, 6):
            with self.subTest(weeks=weeks):
                journals(weeks)  # the same journals up to the size, and the gate not called until later
                self.assertEqual(gate_status(CFG), on_time)
                self.assertEqual(journal.read(self.paths["gate"]), [on_time])

    def test_the_prefix_is_the_shortest_one_not_the_first_the_caller_sees(self):
        register("same_type", 6, "the controller")
        first, second, third = self.weeks(3)
        self.both(3, 0, 3, week=third)  # written first: the weeks are walked by date, not by journal order
        self.both(4, 4, 0, week=first)
        self.both(4, 4, 0, week=second)
        status = gate_status(CFG)
        self.assertEqual([status[key] for key in NUMBERS[:4]], [8, 8, 8, 0])

    def test_a_size_first_reached_after_the_cap_is_not_read(self):
        register("same_type", 2 * CAP + 2, "the controller")
        *capped, extra = self.weeks(CAP + 1)
        for week in capped:
            self.both(2, 1, 0, week=week)
        at_the_cap = gate_status(CFG)
        self.assertEqual((at_the_cap["counted_picks"], at_the_cap["ready"]), (2 * CAP, True))
        self.clear()
        register("same_type", 2 * CAP + 2, "the controller")
        for week in capped:
            self.both(2, 1, 0, week=week)
        self.both(5, 0, 5, week=extra)  # with it both groups hold the size: too late, the cap was the read
        self.assertEqual(gate_status(CFG), at_the_cap)

    def test_a_week_with_an_ungraded_counted_row_is_left_out(self):
        register("same_type", 10, "the controller")
        first, second = self.weeks(2)
        self.both(6, 2, 1, week=first)
        self.both(6, 6, 0, week=second)
        (late,) = self.waiting("control", 1, week=second)  # still inside its retry window
        status = gate_status(CFG)
        # With the second week both groups would hold 10; it is not read until its last row has a grade.
        self.assertEqual([status[key] for key in NUMBERS[:6]], [6, 6, 2, 1, 2 / 6, 1 / 6])
        self.assertEqual([status["without_fallback"][key] for key in NUMBERS[:4]], [6, 6, 2, 1])
        self.assertFalse(status["ready"])
        self.assertFalse(self.paths["gate"].exists())
        # A grade of any status completes the week; an unreadable row stays out of both groups.
        journal.append(self.paths["grades"], {**late, "counted": True, "sold_day28": None, "zap_day28": None,
                                              "a": None, "b_same_item": None, "b_same_type": None, "status": "unreadable"})
        status = gate_status(CFG)
        self.assertEqual([status[key] for key in NUMBERS[:4]], [12, 12, 8, 1])
        self.assertTrue(status["ready"])
        self.assertEqual(journal.read(self.paths["gate"]), [status])

    def test_a_waiting_week_is_not_jumped_by_the_size_read(self):
        register("same_type", 8, "the controller")
        first, second, third = self.weeks(3)
        self.both(4, 2, 1, week=first)
        self.both(4, 4, 0, week=second)
        (late,) = self.waiting("pick", 1, week=second)  # still inside its retry window
        self.both(4, 4, 0, week=third)
        status = gate_status(CFG)
        # Weeks 1 and 3 hold the size between them; the read stops at week 2 and covers week 1 only.
        self.assertEqual([status[key] for key in NUMBERS[:4]], [4, 4, 2, 1])
        self.assertEqual([status["without_fallback"][key] for key in NUMBERS[:4]], [4, 4, 2, 1])
        self.assertFalse(status["ready"])
        self.assertFalse(self.paths["gate"].exists())
        # Once week 2 is complete the read is the shortest run from the start: weeks 1 and 2, not 1 and 3.
        journal.append(self.paths["grades"], {**late, "counted": True, "sold_day28": None, "zap_day28": None,
                                              "a": None, "b_same_item": None, "b_same_type": None, "status": "unreadable"})
        status = gate_status(CFG)
        self.assertEqual([status[key] for key in NUMBERS[:4]] + [status["ready"]], [8, 8, 6, 1, True])

    def test_a_waiting_week_is_not_jumped_by_the_cap(self):
        register("same_type", 62, "the controller")
        first, second, *rest = self.weeks(CAP + 1)
        self.both(2, 1, 0, week=first)
        self.waiting("control", 1, week=second)
        for week in rest:
            self.both(2, 1, 0, week=week)  # with the first week, the cap's number of complete weeks
        status = gate_status(CFG)
        # The cap counts the complete weeks before the waiting one: one week, not the cap.
        self.assertEqual([status[key] for key in NUMBERS[:4]] + [status["ready"]], [2, 2, 1, 0, False])
        self.assertFalse(self.paths["gate"].exists())

    def test_an_uncounted_week_without_grades_holds_nothing_back(self):
        register("same_type", 5, "the controller")
        self.both(5, 3, 0)
        journal.append(self.paths["picks"], {"week": "2026-11-29", "arm": "pick", "product_id": "p", "model": MODEL, "counted": False})
        self.assertTrue(gate_status(CFG)["ready"])

    def test_the_size_is_reached_before_the_cap(self):
        register("same_type", 12, "the controller")
        for week in self.weeks(3):
            self.both(4, 2, 0, week=week)
            self.assertEqual(gate_status(CFG)["ready"], week == self.weeks(3)[-1])
        status = gate_status(CFG)
        self.assertEqual([status[key] for key in NUMBERS[:4]], [12, 12, 6, 0])
        self.assertTrue(status["passed"])

    def test_the_cap_of_complete_weeks_makes_the_gate_ready_under_the_size(self):
        register("same_type", 62, "the controller")
        for week in self.weeks(CAP - 1):
            self.both(2, 1, 0, week=week)
        self.waiting("pick", 1, week=self.weeks(CAP)[-1])  # the last week is picked and not graded
        status = gate_status(CFG)
        self.assertEqual((status["counted_picks"], status["ready"]), (2 * (CAP - 1), False))
        self.assertFalse(self.paths["gate"].exists())
        self.clear()
        register("same_type", 62, "the controller")
        for week in self.weeks(CAP):
            self.both(2, 1, 0, week=week)
        status = gate_status(CFG)
        n = 2 * CAP
        self.assertLess(n, 62)
        self.assertEqual([status[key] for key in NUMBERS], [n, n, CAP, 0, 0.5, 0.0, fisher_one_sided(CAP, n, 0, n), True, True])
        self.assertEqual([status["without_fallback"][key] for key in NUMBERS], [status[key] for key in NUMBERS])
        self.assertEqual(journal.read(self.paths["gate"]), [status])

    def test_a_week_after_the_cap_never_enters_the_read(self):
        register("same_type", 62, "the controller")
        *capped, extra = self.weeks(CAP + 1)
        self.both(5, 5, 5, week=extra)  # written first: the weeks are taken by date, not by journal order
        for week in capped:
            self.both(2, 1, 0, week=week)
        status = gate_status(CFG)
        n = 2 * CAP
        self.assertEqual([status[key] for key in NUMBERS[:4]], [n, n, CAP, 0])
        self.assertEqual([status["without_fallback"][key] for key in NUMBERS[:4]], [n, n, CAP, 0])
        self.assertTrue(status["ready"])

    def test_the_cap_read_without_the_fallback_week_covers_the_same_weeks(self):
        register("same_type", 62, "the controller")
        fallback, *rest = self.weeks(CAP)
        self.both(2, 2, 0, week=fallback, model=FALLBACK)
        for week in rest:
            self.both(2, 1, 0, week=week)
        status = gate_status(CFG)
        self.assertEqual((status["counted_picks"], status["hits_picks"], status["ready"]), (2 * CAP, CAP + 1, True))
        without = status["without_fallback"]
        # One week fewer than the cap is left; it is read with the main read, and 11 of 22 against 0 passes.
        self.assertEqual((without["counted_picks"], without["hits_picks"], without["ready"], without["passed"]), (2 * CAP - 2, CAP - 1, True, True))

    def test_a_torn_journal_stops_the_gate(self):
        register("same_type", 62, "the controller")
        self.both(62, 5, 0)
        for name in ("registration", "picks", "grades", "gate"):
            with self.subTest(journal=name):
                path = self.paths[name]
                whole = path.read_bytes() if path.exists() else None
                with open(path, "ab") as f:
                    f.write(b'{"week": "2026-12-06", "ar')
                with self.assertRaises(TornJournal):
                    gate_status(CFG)
                if whole is None:
                    path.unlink()
                else:
                    path.write_bytes(whole)
        self.assertFalse(self.paths["gate"].exists())  # nothing was frozen on the way
        self.assertTrue(gate_status(CFG)["passed"])


if __name__ == "__main__":
    unittest.main()
