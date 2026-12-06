import copy
import unittest

from helpers import all_scripts, script

from puzzle_shorts import verify as V
from puzzle_shorts.verify import PuzzleError, verify


class Sequence(unittest.TestCase):
    def test_doubling_jumps(self):
        r = V.verify_sequence({"shown": [3, 5, 9, 17, 33],
                               "rule": {"type": "affine", "mul": 2, "add": -1}})
        self.assertEqual(r["solutions"], [65])
        self.assertEqual(r["details"]["jumps"], [2, 4, 8, 16])
        self.assertEqual(r["details"]["next_jump"], 32)

    def test_quadratic_rule_agrees_with_quadratic_fit(self):
        r = V.verify_sequence({"shown": [2, 6, 12, 20, 30],
                               "rule": {"type": "poly", "coeffs": [0, 1, 1]}})
        self.assertEqual(r["solutions"], [42])

    def test_two_rules_fit_means_two_solutions(self):
        # 1, 2, 3, 5, 8 from the "sum of the last two" rule is fine ...
        r = V.verify_sequence({"shown": [1, 2, 3, 5, 8], "rule": {"type": "sum2"}})
        self.assertEqual(r["solutions"], [13])
        # ... but a rule that equals n^2 on the five shown terms and then leaves it
        # is ambiguous: a viewer would continue 1, 4, 9, 16, 25 with 36
        tricky = {"type": "poly", "coeffs": [-120, 274, -224, 85, -15, 1]}
        r = V.verify_sequence({"shown": [1, 4, 9, 16, 25], "rule": tricky})
        self.assertEqual(r["solutions"], [36, 156])
        with self.assertRaises(PuzzleError):
            verify({"id": "x", "format": "sequence", "answer": 156,
                    "puzzle": {"shown": [1, 4, 9, 16, 25], "rule": tricky}})

    def test_rule_must_reproduce_the_shown_terms(self):
        with self.assertRaises(PuzzleError):
            V.verify_sequence({"shown": [3, 5, 9, 17, 34],
                               "rule": {"type": "affine", "mul": 2, "add": -1}})

    def test_needs_five_terms(self):
        with self.assertRaises(PuzzleError):
            V.verify_sequence({"shown": [3, 5, 9, 17], "rule": {"type": "affine", "mul": 2, "add": -1}})


class Matchstick(unittest.TestCase):
    def test_table_is_the_usual_seven_segment_set(self):
        counts = {d: len(s) for d, s in V.SEGMENTS.items()}
        self.assertEqual(counts, {"0": 6, "1": 2, "2": 5, "3": 5, "4": 4, "5": 5, "6": 6,
                                  "7": 3, "8": 7, "9": 6})
        self.assertEqual(len({frozenset(s) for s in V.SEGMENTS.values()}), 10)

    def test_arithmetic(self):
        self.assertTrue(V.equation_true(list("6+2=8")))
        self.assertFalse(V.equation_true(list("8+2=6")))
        self.assertTrue(V.equation_true(list("9-4=5")))
        self.assertTrue(V.equation_true(list("8=9-1")))
        self.assertFalse(V.equation_true(list("8+9-1")))

    def test_batch_puzzle_has_one_fix(self):
        moves = V.matchstick_moves("8+2=6")
        self.assertEqual([m["result"] for m in moves], ["6+2=8"])
        self.assertEqual(moves[0]["from"], {"slot": 0, "seg": "b"})
        self.assertEqual(moves[0]["to"], {"slot": 4, "seg": "b"})

    def test_spec_sample_is_ambiguous(self):
        # 6 + 4 = 4 looks like a one-answer puzzle but has several fixes
        results = {m["result"] for m in V.matchstick_moves("6+4=4")}
        self.assertIn("0+4=4", results)
        self.assertIn("8-4=4", results)
        with self.assertRaises(PuzzleError):
            verify({"id": "x", "format": "matchstick", "answer": "0+4=4",
                    "puzzle": {"equation": "6+4=4"}})

    def test_every_move_keeps_the_match_count(self):
        start = sum(len(s) for s in V._state(V.parse_equation("8+2=6")))
        for m in V.matchstick_moves("6+4=4"):
            state = V._state(list(m["result"]))
            if m["canonical"]:
                self.assertEqual(sum(len(s) for s in state),
                                 sum(len(s) for s in V._state(V.parse_equation("6+4=4"))))
        self.assertEqual(start, 7 + 2 + 5 + 2 + 6)

    def test_true_start_is_rejected(self):
        with self.assertRaises(PuzzleError):
            V.verify_matchstick({"equation": "6+2=8"})

    def test_bad_equation_text(self):
        with self.assertRaises(PuzzleError):
            V.parse_equation("12+3=15")


class OddOneOut(unittest.TestCase):
    RULE = {"name": "multiple_of", "arg": 7}

    def test_batch_puzzle(self):
        r = V.verify_odd_one_out({"tiles": [63, 91, 28, 57, 98], "rule": self.RULE,
                                  "distractors": [{"name": "is_even"}, {"name": "is_prime"}]})
        self.assertEqual(r["solutions"], [57])
        self.assertEqual(r["details"]["tags"], ["7 × 9", "7 × 13", "7 × 4", "7 × 8 + 1", "7 × 14"])
        self.assertEqual(r["details"]["also_singled_by"], [])

    def test_rival_rule_is_caught(self):
        # 49 is the only square: a second "odd one"
        with self.assertRaisesRegex(PuzzleError, "is_square"):
            V.verify_odd_one_out({"tiles": [28, 49, 63, 74, 91], "rule": self.RULE})

    def test_parity_rival_is_caught(self):
        with self.assertRaisesRegex(PuzzleError, "is_even"):
            V.verify_odd_one_out({"tiles": [42, 56, 68, 84, 91], "rule": self.RULE})

    def test_two_failing_tiles(self):
        r = V.verify_odd_one_out({"tiles": [14, 15, 16, 21, 28], "rule": self.RULE})
        self.assertEqual(len(r["solutions"]), 2)

    def test_predicates(self):
        self.assertTrue(V.predicate({"name": "is_prime"})(97))
        self.assertFalse(V.predicate({"name": "is_prime"})(91))
        self.assertTrue(V.predicate({"name": "is_square"})(144))
        self.assertTrue(V.predicate({"name": "is_cube"})(64))
        self.assertTrue(V.predicate({"name": "is_triangular"})(55))
        self.assertTrue(V.predicate({"name": "is_fibonacci"})(34))
        self.assertFalse(V.predicate({"name": "is_fibonacci"})(35))
        with self.assertRaises(PuzzleError):
            V.predicate({"name": "is_lucky"})


class Logic(unittest.TestCase):
    def test_batch_puzzle(self):
        r = V.verify_logic(script("004")["puzzle"])
        self.assertEqual(r["solutions"], [["Blue"]])
        self.assertEqual(r["details"]["honest"], [False, True, False])
        self.assertEqual(r["details"]["worlds_checked"], 8)

    def test_spec_sample(self):
        # A: "B is a liar."  B: "A and I are the same kind."  -> A honest, B liar
        r = V.verify_logic({"people": [{"name": "A"}, {"name": "B"}], "statements": [
            {"speaker": 0, "claim": {"op": "liar", "who": 1}},
            {"speaker": 1, "claim": {"op": "same", "a": 0, "b": 1}}]})
        self.assertEqual(r["solutions"], [["A"]])

    def test_ambiguous_riddle(self):
        # A: "B is a liar."  B: "A is a liar."  -> two consistent worlds
        r = V.verify_logic({"people": [{"name": "A"}, {"name": "B"}], "statements": [
            {"speaker": 0, "claim": {"op": "liar", "who": 1}},
            {"speaker": 1, "claim": {"op": "liar", "who": 0}}]})
        self.assertEqual(len(r["solutions"]), 2)

    def test_paradox_has_no_world(self):
        r = V.verify_logic({"people": [{"name": "A"}, {"name": "B"}], "statements": [
            {"speaker": 0, "claim": {"op": "liar", "who": 0}}]})
        self.assertEqual(r["solutions"], [])


class Grid(unittest.TestCase):
    def test_batch_puzzle(self):
        r = V.verify_grid(script("005")["puzzle"])
        self.assertEqual(r["solutions"], ["B"])
        self.assertEqual(r["details"]["rules_that_fit"], ["xor"])
        self.assertEqual(set(r["details"]["missing"]),
                         {"left", "right", "mid_h", "mid_v", "diag_down"})
        self.assertEqual(set(r["details"]["cancelled"]), {"top", "bottom"})

    def test_broken_row_is_rejected(self):
        p = copy.deepcopy(script("005")["puzzle"])
        p["cells"][0][2] = ["left", "right"]
        with self.assertRaises(PuzzleError):
            V.verify_grid(p)

    def test_no_matching_option(self):
        p = copy.deepcopy(script("005")["puzzle"])
        p["options"][1] = ["top"]
        self.assertEqual(V.verify_grid(p)["solutions"], [])

    def test_when_union_also_fits_there_are_two_candidates(self):
        # no shared lines anywhere: "cancel" and "keep all" both fit and agree,
        # so the answer is still unique
        a, b, c, d = ["top"], ["bottom"], ["left"], ["right"]
        cells = [[a, b, a + b], [c, d, c + d], [a + c, b + d, None]]
        r = V.verify_grid({"rule": "xor", "cells": cells,
                           "options": [a + b + c + d, a, b, c]})
        self.assertEqual(r["details"]["rules_that_fit"], ["or", "xor"])
        self.assertEqual(r["solutions"], ["A"])


class Balance(unittest.TestCase):
    def test_batch_puzzle(self):
        r = V.verify_balance(script("006")["puzzle"])
        self.assertEqual(r["solutions"], [8])
        self.assertEqual(r["details"]["values"], {"sq": 8, "tri": 5})

    def test_spec_sample(self):
        r = V.verify_balance({"scales": [{"left": ["tri", "tri"], "right": ["sq", 4]},
                                         {"left": ["sq"], "right": ["tri", 1]},
                                         {"left": ["tri"], "right": ["?"]}]})
        self.assertEqual(r["solutions"], [5])

    def test_underdetermined_system(self):
        r = V.verify_balance({"scales": [{"left": ["tri", "tri"], "right": ["sq"]},
                                         {"left": ["sq"], "right": ["?"]}]})
        self.assertGreater(len(r["solutions"]), 1)

    def test_explanation_step_must_balance(self):
        p = copy.deepcopy(script("006")["puzzle"])
        p["steps"][1]["right"] = ["tri", 3, 3]
        with self.assertRaisesRegex(PuzzleError, "step 2"):
            V.verify_balance(p)

    def test_needs_exactly_one_question_mark(self):
        with self.assertRaises(PuzzleError):
            V.verify_balance({"scales": [{"left": ["tri"], "right": [3]}]})


class WholeScripts(unittest.TestCase):
    def test_every_script_has_one_solution_equal_to_its_answer(self):
        for s in all_scripts():
            with self.subTest(s["id"]):
                r = verify(s)
                self.assertEqual(r["solution_count"], 1)
                self.assertEqual(r["solutions"], [s["answer"]])

    def test_wrong_answer_stops_the_build(self):
        s = script("001")
        s["answer"] = 64
        with self.assertRaisesRegex(PuzzleError, "verifier found 65"):
            verify(s)

    def test_malformed_puzzle_is_a_puzzle_error(self):
        s = script("006")
        del s["puzzle"]["scales"]
        with self.assertRaises(PuzzleError):
            verify(s)

    def test_fingerprints_differ_and_are_stable(self):
        marks = [V.fingerprint(s) for s in all_scripts()]
        self.assertEqual(len(set(marks)), len(marks))
        self.assertEqual(V.fingerprint(script("001")), V.fingerprint(script("001")))


if __name__ == "__main__":
    unittest.main()
