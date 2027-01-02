"""Backlog 102: a run never decides on a close older than the decision already recorded in pending.json.

Live 2026-12-23: Yahoo's daily reply had a null 2026-12-22 close for every stock, the panel dropped that row, and the
open run (12-23 intraday, not final) took dec_bar = prev = 12-21. pending.json held the 12-22 decision, so the stock
branch re-decided on the older 12-21 close, appended a 12-21 record after the 12-22 one and filled it again at the
open. Here D1, D2, D3 are three sessions; the D2 row is missing from the reply and D3 is intraday.
"""

import unittest

import test_cycle
from aitrader import cycle, journal


class OlderCloseNeverDecided(unittest.TestCase):
    setUp = test_cycle.CycleFlow.setUp  # the synthetic panel, the temp state dir and the offline patches
    tearDown = test_cycle.CycleFlow.tearDown

    def _serve(self, rows, final):
        p = {k: v.iloc[rows] for k, v in self.full.items()}
        cycle.load_market = lambda cfg, rng="10y", age=0.1: p
        cycle._bar_is_final = final
        return p

    def _decided_on_d2(self):
        """The 12-22 close run: D2 is decided and waits for the D3 open."""
        idx = self.full["close"].index
        d1, d2, d3 = (idx[i] for i in (398, 399, 400))
        self._serve(list(range(400)), lambda d: True)
        self.assertTrue(cycle.run_cycle()["decided_now"])
        self.assertEqual(journal.load_json("pending.json")["status"], "pending")
        self.gap = list(range(399)) + [400]  # the reply without the D2 row
        return d1, d2, d3

    def _count_fills(self):
        calls, orig = [], cycle._execute_pending
        cycle._execute_pending = lambda *a, **k: calls.append(1) or orig(*a, **k)
        self.addCleanup(setattr, cycle, "_execute_pending", orig)
        return calls

    @staticmethod
    def _says_why(out, d1, d2):
        return any(str(d1.date()) in e and str(d2.date()) in e and "אין החלטה" in e for e in out["events"])

    def test_missing_row_never_decides_on_the_older_close(self):
        d1, d2, d3 = self._decided_on_d2()
        ds1, ds2, ds3 = (str(d.date()) for d in (d1, d2, d3))
        calls = self._count_fills()
        self._serve(self.gap, lambda d: d < d3)  # the open run: D3 intraday, so dec_bar = D1
        out = cycle.run_cycle()
        self.assertEqual([r["date"] for r in journal.read("decisions.jsonl")], [ds2])
        self.assertFalse(out["decided_now"])
        pend = journal.load_json("pending.json")
        self.assertEqual(pend["decision_date"], ds2)
        self.assertEqual((pend["status"], pend["executed_on"]), ("executed", ds3))  # the waiting order still fills
        self.assertTrue(out["executed"])
        self.assertEqual({t["decision_date"] for t in journal.read("trades.jsonl")}, {ds2})
        self.assertTrue(self._says_why(out, d1, d2), out["events"])
        self.assertTrue(calls)
        # the next slot on the same reply: the executed D2 decision stays as it is, the fill path still runs
        before = (self.tmp / "pending.json").read_text(encoding="utf-8")
        n_calls = len(calls)
        out2 = cycle.run_cycle()
        self.assertEqual((self.tmp / "pending.json").read_text(encoding="utf-8"), before)
        self.assertEqual([r["date"] for r in journal.read("decisions.jsonl")], [ds2])
        self.assertFalse(out2["decided_now"])
        self.assertEqual(out2["executed"], [])
        self.assertGreater(len(calls), n_calls)
        self.assertTrue(self._says_why(out2, d1, d2), out2["events"])

    def test_newer_final_bar_still_decides(self):
        d1, d2, d3 = self._decided_on_d2()
        self._serve(self.gap, lambda d: True)  # the close run: D3 final, D2 still missing
        out = cycle.run_cycle()
        self.assertTrue(out["decided_now"])
        self.assertEqual([r["date"] for r in journal.read("decisions.jsonl")], [str(d2.date()), str(d3.date())])
        self.assertEqual(journal.load_json("pending.json")["decision_date"], str(d3.date()))
        self.assertFalse(self._says_why(out, d1, d2))

    def test_same_date_does_not_redecide(self):
        d1, d2, d3 = self._decided_on_d2()
        self._serve(list(range(401)), lambda d: d < d3)  # the open run with the D2 row present: dec_bar = D2
        out = cycle.run_cycle()
        self.assertFalse(out["decided_now"])
        self.assertEqual([r["date"] for r in journal.read("decisions.jsonl")], [str(d2.date())])
        pend = journal.load_json("pending.json")
        self.assertEqual((pend["decision_date"], pend["status"]), (str(d2.date()), "executed"))
        self.assertFalse(self._says_why(out, d1, d2))

    # --- follow-up h1: `cycle --propose` refuses the older close too (a desk veto/shrink would bind to no decision) ---

    def _snapshot(self):
        """Every file of the temp state dir, with its bytes: a refused proposal writes none of them."""
        return {p.relative_to(self.tmp).as_posix(): p.read_bytes() for p in sorted(self.tmp.rglob("*")) if p.is_file()}

    def _assert_refused(self, out, d1, d2):
        self.assertIn("skipped", out)
        self.assertEqual((out["executed"], out["decided_now"]), ([], False))
        self.assertEqual(out["events"], [out["skipped"]])
        self.assertTrue(self._says_why(out, d1, d2), out["events"])

    def test_propose_refuses_the_older_close(self):
        d1, d2, d3 = self._decided_on_d2()
        self._serve(self.gap, lambda d: d < d3)  # D3 intraday, D2 missing: the newest final close is D1
        before = self._snapshot()
        self.assertNotIn("proposal.json", before)
        out = cycle.run_cycle(propose=True)
        self._assert_refused(out, d1, d2)
        self.assertEqual(self._snapshot(), before)  # no proposal.json dated D1, no other state
        cycle.run_cycle()  # the open run fills the D2 order; a later proposal on the same reply still refuses
        self.assertEqual(journal.load_json("pending.json")["status"], "executed")
        before = self._snapshot()
        out = cycle.run_cycle(propose=True)
        self._assert_refused(out, d1, d2)
        self.assertEqual(self._snapshot(), before)

    def test_propose_keeps_the_saved_proposal(self):
        d1, d2, d3 = self._decided_on_d2()
        ds2 = str(d2.date())
        self._serve(list(range(400)), lambda d: True)  # the D2 close reply again: the desk's proposal for D2
        self.assertEqual(cycle.run_cycle(propose=True)["decision_date"], ds2)
        before = self._snapshot()
        self._serve(self.gap, lambda d: d < d3)
        out = cycle.run_cycle(propose=True)
        self._assert_refused(out, d1, d2)
        self.assertEqual(self._snapshot(), before)
        self.assertEqual(journal.load_json("proposal.json")["decision_date"], ds2)

    def test_propose_without_a_gap_proposes_as_before(self):
        d1, d2, d3 = self._decided_on_d2()
        ds2, ds3 = str(d2.date()), str(d3.date())
        pend = (self.tmp / "pending.json").read_text(encoding="utf-8")
        self._serve(list(range(401)), lambda d: d < d3)  # the D2 row present, D3 intraday: the recorded D2 close itself
        out = cycle.run_cycle(propose=True)
        self.assertNotIn("skipped", out)
        self.assertIn("new_entries", out)
        self.assertEqual(out["decision_date"], ds2)
        self.assertEqual(journal.load_json("proposal.json")["decision_date"], ds2)
        self._serve(self.gap, lambda d: True)  # D3 final across the D2 gap: newer than the recorded decision
        out = cycle.run_cycle(propose=True)
        self.assertNotIn("skipped", out)
        self.assertEqual(out["decision_date"], ds3)
        self.assertEqual(journal.load_json("proposal.json")["decision_date"], ds3)
        self.assertEqual((self.tmp / "pending.json").read_text(encoding="utf-8"), pend)  # a proposal decides nothing
        self.assertEqual([r["date"] for r in journal.read("decisions.jsonl")], [ds2])

    # --- follow-up h3: the message says the waiting order fills only when one waits ---

    def test_message_names_the_fill_only_when_an_order_waits(self):
        d1, d2, d3 = self._decided_on_d2()
        head = (f"הסגירה הסופית האחרונה בנתונים היא {d1.date()}, ישנה מההחלטה הרשומה של {d2.date()} (שורה יומית חסרה או לא"
                " סופית) - אין החלטה בריצה הזו, ")
        fills, tail = "הזמנה ממתינה עדיין מתמלאת, ", "ריצה מאוחרת תנסה שוב"
        self._serve(self.gap, lambda d: d < d3)
        out = cycle.run_cycle()  # pending.json status "pending": the D2 order waits for this open
        self.assertIn(head + fills + tail, out["events"])
        self.assertEqual(journal.load_json("pending.json")["status"], "executed")
        out2 = cycle.run_cycle()  # executed: nothing waits
        self.assertIn(head + tail, out2["events"])
        self.assertFalse(any(fills.strip(", ") in e for e in out2["events"]), out2["events"])
        out3 = cycle.run_cycle(propose=True)  # the proposal's refusal reads the same status
        self.assertEqual(out3.get("skipped"), head + tail)


if __name__ == "__main__":
    unittest.main()
