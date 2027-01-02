"""Paper broker: simulated account with realistic fills (slippage, whole shares, cash yield).

State is a plain JSON-able dict so it can be committed to git and read by humans.
"""

from __future__ import annotations

import datetime
import math


class PaperBroker:
    def __init__(self, cash: float, slippage_bps: float = 5.0, commission_per_share: float = 0.0, state: dict | None = None,
                 qty_step: float = 1, fee_bps: float = 0.0):
        self.slippage = slippage_bps / 1e4
        self.commission = commission_per_share
        self.whole = qty_step == 1  # whole units (stocks), decided once: a config 1.0 must not turn share counts into floats
        self.qty_step = 1 if self.whole else qty_step  # else fractional units (crypto)
        self.fee = fee_bps / 1e4
        self.state = state or {"cash": float(cash), "positions": {}, "peak_equity": float(cash), "blocked": {}}
        self.ca_listed: dict = {}  # {symbol: {ex-date: ratio}} the splits the last apply_corporate_actions saw (95e)
        self.ca_pairs: dict = {}  # {symbol: [(ex-date, ratio)]} the same, two splits at one date kept (95e)
        self.ca_opens: dict = {}  # {symbol: {date: open, else close}} of the feed it was given: a fill's basis (95e)

    # ---- views -------------------------------------------------------------------------------
    @property
    def cash(self) -> float:
        return self.state["cash"]

    @property
    def positions(self) -> dict:
        return self.state["positions"]

    def _price(self, sym: str, prices: dict) -> float:
        px = prices.get(sym)
        return px if px and px == px else self.positions[sym]["last_price"]

    def equity(self, prices: dict) -> float:
        return self.cash + sum(p["qty"] * self._price(s, prices) for s, p in self.positions.items())

    def weights(self, prices: dict) -> dict[str, float]:
        eq = self.equity(prices)
        return {s: p["qty"] * self._price(s, prices) / eq for s, p in self.positions.items()} if eq > 0 else {}

    # ---- daily bookkeeping ---------------------------------------------------------------------
    def mark(self, prices: dict, date: str, cash_yield_annual: float = 0.0, trading_days: int = 252, periods: int = 1) -> float:
        """End-of-day mark: accrue cash yield, update peak closes for trailing stops, track equity peak.

        periods: how many bars of yield this mark accrues (backlog 93). The backtest marks every bar, so 1. The live
        cycle passes the number of panel bars since the last mark, so a run that was missed no longer loses those
        days' yield (the outage of 2026-12-02..12-06 marked 12-01 then 12-04: two days accrued nothing). 0 = a first
        mark or a repeat of the same bar, which accrue nothing."""
        if self.state["cash"] > 0 and cash_yield_annual and periods > 0:
            self.state["cash"] *= (1 + cash_yield_annual) ** (periods / trading_days)
        for sym, p in self.positions.items():
            px = prices.get(sym)
            if px and px == px:
                p["last_price"] = px
                p["peak_close"] = max(p.get("peak_close", px), px)
        eq = self.equity(prices)
        self.state["peak_equity"] = max(self.state.get("peak_equity", eq), eq)
        self.state["last_mark"] = date
        # expire stop-loss cooldowns
        self.state["blocked"] = {s: d for s, d in self.state.get("blocked", {}).items() if d > date}
        return eq

    def apply_corporate_actions(self, actions: dict, upto: str, withholding: float = 0.25, closes: dict | None = None,
                                opens: dict | None = None, same_split_days: int = 10) -> list[str]:
        """Apply splits and cash dividends with ex-date up to `upto` to held positions, each exactly once.
        Prices are split/dividend-adjusted by the data feed, so without this a 4:1 split would look like
        a 75% loss and trigger the stop. Dividends are credited net of US withholding (W-8BEN 25%).

        closes: {symbol: {"YYYY-MM-DD": close}} from the same (adjusted) feed. On an ex-date the feed multiplies
        every earlier close by 1 - dividend / raw close of the last bar before it, so peak_close (recorded before the
        ex-date, in the old basis) is multiplied by the same factor; otherwise the trailing stop sits about one
        dividend above the level the adjusted series gives (backlog 85). The feed's close of that bar is already
        adjusted (raw - dividend for the newest ex-date, and scaled again by every later one), so the factor is
        adj / (adj + dividend) with the later factors divided out first. With no usable close before the ex-date
        the factor is not guessed: peak_close stays as it is and the note says so; the same for a close that is not
        finite or a factor outside (0, 1]. A dividend dated after upto is skipped whole: no cash, and it is not one
        of the "later" factors, because the feed as of upto has not adjusted for it. avg_cost is never touched (the
        dividend is credited as cash, so scaling the cost basis would count it twice in realized P&L), and neither
        is last_price (the next mark overwrites it).

        Dividends are tracked one by one, not by a date mark (backlog 89). The feed lists a dividend, and adjusts
        its closes, hours or days AFTER the ex-date open run. A date mark moved past the ex-date by that run made
        the dividend unreachable for good: no cash and no peak scaling (JNJ 2026-11-24: a false stop). So each
        position keeps:
        - ca_divs: the ex-dates already handled. A listed dividend that is not in it is applied whenever it shows
          up, once.
        - ca_qty: [[date, qty]] = the shares held from the close of `date`, written when the count changes. A late
          dividend pays the shares held at the close before its ex-date, not shares bought since. The count seen
          here was set by the fills of the previous run, hence the date is the previous mark. ponytail: a fill made
          while the feed's last bar was still the day before is dated one day early; ceiling = one add on an
          ex-date under a lagging feed, upgrade = date the record from the fill itself.
        - ca_div_since: no cash for an ex-date up to it. A new position: its entry date (bought on or after the
          ex-date = not entitled). A position saved by the old code: its date mark, because nothing recorded which
          dividends up to the mark were paid, and paying twice is worse than the known miss.

        The peak on a late application. Decisions since the ex-date may have raised peak_close with closes that the
        adjustment does not move (it rescales only bars BEFORE the ex-date). So the new peak is the larger of the
        scaled peak and the feed's closes from the ex-date through the last marked decision (state["last_mark"]),
        and never above the old peak. That equals the backtest's peak in the feed's basis in both cases: peak set
        before the ex-date (scaled) and peak set by a later close (kept). Bars after last_mark are left out: the
        bar being traded holds a live price, and peak_close is made of decision closes only. On time (no marked
        bar on or after the ex-date) this is the plain scaling of backlog 85.

        The peak of a position saved by the old code. For a dividend inside (entry, ca_div_since] the code cannot
        know whether the peak was scaled, so it does not scale: it compares. The backtest's peak is
        max(open of the entry bar, closes from the entry bar through the last marked decision) in the feed's basis
        (opens: {symbol: {date: open}}, same shape as closes). A peak above that maximum is in an older basis and
        is lowered to it; a peak at or below it is left alone, so a peak is never lowered below the backtest's and
        never raised. It runs once per such dividend, the first time it is listed with the entry bar present.

        Splits are tracked one by one too (backlog 90), for the same reason: the date mark skipped for good a split
        listed after its ex-date run, so the share count stayed unsplit against prices divided by the ratio: a
        (1 - 1/ratio) "loss" and a false trailing stop. Each position keeps:
        - ca_splits: the ex-dates already applied. A listed split that is not in it is applied whenever it shows
          up, once.
        - ca_split_since: no split for an ex-date up to it. A new position: its entry date (bought on or after the
          ex-date = it already holds post-split shares at post-split prices). A position saved by the old code:
          its date mark. The old code applied a split inside the mark only if the feed listed it on that run, and
          nothing recorded which. Treating them all as applied can leave one missed split unsplit (a known miss
          that shows in the prices and is repaired by hand); applying them could split twice, which invents shares
          and money. So the mark wins: a position saved by the old code is never split twice.
        - ca_split_ratio: {ex-date: ratio} of every split already in the position's share count (backlog 95c): each
          ex-date in ca_splits, and every listed split dated at or before ca_split_since (bought on or after its
          ex-date, the position holds its post-split shares from entry: an anchor). The feed can move a split to
          another ex-date, and a moved listing looks new to a list of dates: 40 shares at 100, 4:1, became 640
          instead of 160; bought on the ex-date at 26, 153 shares became 612 (with only the applied ratios kept, an
          entry on or after the ex-date, also after an exit, had nothing to match). So a listed split of the same
          ratio as one in ca_split_ratio, at most same_split_days calendar days from it, is that split at a moved
          date: it is recorded (here too, so a split that drifts again is still caught) and not applied, with a
          note. A second split of the same ratio further away, or one of another ratio, is applied as before. The
          position's own prices are not used to decide: after a late split the peak and last_price are already
          post-split while the count is not, adds move avg_cost, and the feed's spin-off "splits" (HON 1.061) are as
          small as a few days' price moves. Every key of ca_split_ratio is either in ca_splits or at or before
          ca_split_since, so a listed split is never matched with itself.
          An anchor the position never applied is not always the same split (round 3). The feed can also list a
          split too early, on or before a purchase made at the real pre-split price, and then correct it to the
          real, later ex-date: the early listing was an anchor, the correction was skipped, and the pre-split
          shares were never split (4:1: 38 shares instead of 152, a false 75% loss and a false stop; 1:10: 400
          instead of 40, about $36,000 invented on a $10,000 book). The feed's closes tell the two apart: a listing
          adjusts every close before its date, so where the feed moved a real split away, the real drop still shows
          in its closes at the old date, and where it corrected an early listing, nothing moves there. The feed can
          also keep the early date and add the real one (round 4): round 3 matched a date the feed still lists with
          no look at the closes, and the same 38 and 400 came back. So an anchor that is not in ca_splits and is
          dated on or before entry_date matches only while the feed's closes show a real split of its ratio at it,
          listed there or not (_shows_split): the move from the last close before it to the first close on or after
          it, times the ratios the feed lists in between (each of them divided the earlier close), is nearer
          log(ratio) than 0. A real split at a date the feed lists twice leaves no move once its listing is taken
          back out; a kept early date leaves the over-adjustment (-log(ratio)), so it reads as no split. Taking back
          the ratios actually listed, not the anchor's own, keeps an anchor whose date now lists a split of another
          ratio right (truth fuzz seed 23 #1408). A split of another ratio listed in between is also another
          explanation of the move (round 6): the move must be nearer log(ratio), alone or with those ratios, than
          0 or those ratios alone. An earlier wrong listing can leave an anchor at the date where the feed now
          lists a real split of another ratio; round 5 read that real split as the anchor's and skipped the real
          split of the anchor's ratio days later as the anchor moved (truth fuzz seed 73 #1916: 1:10 then 1:2,
          5 shares where the truth is 2, about $5,000 invented on a $10,000 book; forward 10:1 then 2:1, 500 where
          the truth is 1000, a false 50% drop). Each split of another ratio the feed lists at another date is one
          more explanation (round 7): its listed date may be the wrong one, and round 6 read the same real 1:10,
          listed at a wrong date, as the stale anchor's split. One the feed does not list at all when the anchor is
          matched explains nothing, so a stale anchor at its date can still pass (the 1:2 then is skipped: a
          ceiling). An applied split and an anchor after entry_date (a position saved
          by the old code, held across it) match as before.
          ponytail: same_split_days is config.json market.same_split_days, read by cycle.py (the default 10 here
          serves direct callers only). Ceilings: a feed that moves a split by more than that splits twice; a genuine
          second split of the same ratio within it is not applied (forward: a (1 - 1/ratio) drop, a false stop,
          repaired by hand; reverse: a count 1/ratio too large, which invents value and lets a sale sell shares that
          do not exist; the feed's genuine repeats are months apart: SNEX 3:2 2026-03-23 and 2026-07-20); a moved
          listing whose ratio was also corrected is applied again; a split the feed moved before the position was
          bought, to a date after the purchase, is applied to shares already post-split (the listing alone cannot
          tell). A split applied before ca_split_ratio existed has no ratio and is not matched.
          ponytail: the closes decide only for an anchor the position never applied. Without a close on both sides of
          it up to upto, it matches (the round-2 skip; the cycle passes the feed's closes of every name it holds or
          buys that is in its panel, which ends at upto). A day's own move of half the ratio's log or more reads
          wrong, so the spin-off ratios (HON 1.061: about 3%) can be read either way. It also assumes the feed
          adjusts its closes by its own listing (both come from one chart response, data.fetch_daily): a feed whose
          prices keep the real date while its listing moves reads as a corrected early listing, and a position
          bought after the real split is split twice again; a feed that keeps an early date beside the real one with
          its closes adjusted once (by the real event), or not adjusted at all, reads as a duplicate, and the
          pre-split shares stay unsplit (38 of 152; the round-3 result).
          ponytail: a listing this position applied at a wrong date and that the feed then corrects within the window
          is skipped as the same split, with no look at the closes: the count was split once, which is right for the
          shares held across both dates, and what the wrong date did stays. Between an early applied listing and its
          correction the feed's prices are the real pre-split ones, so shares traded there are pre-split shares and
          the skip leaves them unsplit: an add stays 1/ratio of its true count (forward: value lost; reverse: value
          invented), a trim leaves the count too large by (ratio - 1) x the shares sold (forward). In that window the
          early split also scales the book's equity by the ratio, so a rebalance trims after a forward split and adds
          after a reverse one, and both leave the count too large (value invented; the old code split the whole count
          again: larger). A listing dated after the real ex-date and applied on time paid its cash in lieu at
          last_price / ratio, a price that was already post-split: for a reverse split up to (1/ratio - 1) times the
          fraction's real value (truth fuzz modes K/D, seed 7 #1892: 1:10 on 7.9 shares, +$7,771 on a $10,000 book;
          the old code pays the same, and its second split happened to cancel it). Truth fuzz (seeds 5, 7, 11, 13, 17,
          23, 3000 cases each, error over $150): 10, 6, 6, 4, 9 and 2 cases wrong where the old code is right (round
          3: 10, 6, 7, 4, 10, 2; round 2: 21, 25, 24, 16, 30, 19), 0, 2, 1, 1, 0 and 0 of them invented money; with
          the feed also keeping an early date beside the real one or listing a split twice (modes K and D): 3, 7, 12,
          4, 6 and 11 (round 3: 28, 34, 22, 26, 24, 31). Most are two splits of one ratio inside the window, and the
          rest are these wrong-date corrections, where the old code applied the correction too and its two errors
          cancelled. The closes could tell two genuine splits of one ratio from a moved applied one only by trusting
          that the feed's prices follow its listing in the one place round 1 does not: a feed that lists a split
          before its prices are adjusted would then split a moved split twice again. Upgrade = date every fill in
          ca_qty with its price basis.
        - A position bought after this call holds the post-split shares of every split this call's feed lists
          with its ex-date after the fill date (backlog 95e): the fill was priced at the feed's open, which the
          same fetch already divided by the ratio. A pending order that fills after an outage at an open before
          the ex-date bought 153 shares that the next run made 612. So this call keeps the listing of every symbol
          in `actions` (ca_listed) and the feed's price of each date (ca_opens: the open, else the close, the order
          the cycle takes a fill price in), and the fill that creates a position records
          those splits as done and every listed split up to the fill date as an anchor (_fill); the caller passes
          the names its waiting order may buy. The live fill takes the 1-minute open first, which may not be
          adjusted yet: a fill price nearer the feed's open of the fill date times the ratios (the raw open) than
          that open bought pre-split shares (104 -> 38 shares), so those splits are left to apply as usual (152).
          The raw open multiplies every split listed after the fill date, two at one date both (ca_pairs; round 4
          kept the last of them only: a 1:10 and a 2:1 at one date read a raw fill of 80 shares as adjusted, never
          split, where the truth is 8: about $36,000 invented on a $10,000 book). With no open of the fill date the
          feed's close of it is the basis (round 2 counted a raw fill as adjusted there: 38 shares, never split).
          ponytail: ca_splits and ca_split_ratio are keyed by date, so of two splits listed at one date only the
          first listed is ever applied (base too: the 1:10 and 2:1 above listed 2:1 first make the 80 shares 160),
          and only one of them is kept as an anchor: a later move of the other is applied as another split.
          Upgrade = key both by date and ratio.
          ponytail: without the feed's open or close of the fill date the fill counts as adjusted, and so does a
          fill price whose quotient with that open or with the raw open under- or overflows (absurd prices only:
          math.log would stop the cycle); the opens are dividend-adjusted too, so dividends after the fill date worth
          more than half the ratio's gap (HON 1.061: about 3%) make an adjusted 1-minute price read as raw (the split
          is then applied to post-split shares).
          Where the close stands in for a missing open, the day's move from open to close adds to that noise the
          same way (a 3% day can read HON's 1.061 either way).
          A split the feed lists only after the fill is applied as before. A position bought by the run's second
          fill (a decision made in the same run) was not in `actions`: it gets its anchors from the next run's
          listing.

        A split applied late (a decision already marked a bar on or after the ex-date):
        - only the shares held at the close before the ex-date are split (ca_qty). Every fill since then traded
          post-split shares at post-split prices, bought or sold, so the count is qty + before * (ratio - 1), never
          below zero. Unsplit, the position looked (1 - 1/ratio) too small, so a pending rebalance topped it up;
          shares trimmed in that window (a drawdown halving, a cap) were real post-split shares too.
        - avg_cost: after adds, the total cost basis over the new count; after a trim (a sale leaves avg_cost in
          the pre-split basis), divided by the ratio.
        - last_price is already a post-split close (the mark wrote it), so it is not divided again, and the cash
          in lieu of a fractional share is paid at it.
        - peak_close is divided by every ratio applied in the call, then raised once to the feed's closes from the
          oldest of those ex-dates through the last marked decision: a peak set before the ex-date is divided, a
          peak set by a later close is kept. Once, after all of them, because the feed's closes are already in the
          final basis: two splits listed late together must not divide a feed close again. After a reverse split
          (ratio < 1) the old peak can itself be a post-split close, which must not be divided: there the peak is
          also capped by the feed's high since entry (entry open and closes, as for the old-code dividends above).
          That cap needs the entry bar in the feed; without it the peak stays too high (old peak / ratio), which
          tightens the stop and never loosens it.
        - a dividend with a later ex-date that was paid already was paid per post-split share on the unsplit
          count: the missing shares are paid now.
        ponytail: avg_cost of a position both added to and trimmed in that window uses the add rule; ceiling = the
        cost basis only (the share count is exact); upgrade = date every fill in ca_qty with its price basis.
        ponytail: P&L realized by a sale in that window was booked against the pre-split avg_cost and is not
        restated; same upgrade.
        ponytail: the ca_qty record of a fill made while the feed's last bar was the day before the ex-date is
        dated before the ex-date (see ca_qty), so those added shares are split too; same upgrade.
        ponytail: last_price counts as post-split once any decision marked a bar on or after the ex-date; ceiling =
        the symbol had no price in every such mark (then last_price stays pre-split until the next mark).

        A split ratio or a dividend amount that is not a finite positive number is skipped with a note and is not
        recorded as done (backlog 91a): cash, qty and peak never become NaN, and a corrected listing still applies
        once."""
        notes = []
        self.ca_pairs = {s: [(sp["date"], sp["ratio"]) for sp in (ca or {}).get("splits", []) if sp["date"] <= upto
                             and self._usable(sp["ratio"])] for s, ca in actions.items()}  # for a fill after this call (95e)
        self.ca_listed = {s: dict(pairs) for s, pairs in self.ca_pairs.items()}
        self.ca_opens = {s: {d: v for f in (closes, opens) for d, v in ((f or {}).get(s) or {}).items() if self._usable(v)}
                         for s in set(closes or {}) | set(opens or {})}  # the open, else the close: as a fill price (95e)
        marked = self.state.get("last_mark") or ""  # the last bar a decision marked: peak_close knows no later close
        for sym, pos in list(self.positions.items()):
            ca = actions.get(sym) or {}
            since = pos.get("ca_applied_through") or pos.get("entry_date", "")
            if "ca_divs" not in pos:
                pos["ca_divs"], pos["ca_div_since"] = [], since
            if "ca_splits" not in pos:
                pos["ca_splits"], pos["ca_split_since"] = [], since
            held = pos.setdefault("ca_qty", [])
            if not held or held[-1][1] != pos["qty"]:
                held.append([since, pos["qty"]])
            px_by_date = {d: v for d, v in ((closes or {}).get(sym) or {}).items() if self._usable(v)}
            entry, done = pos.get("entry_date", ""), pos["ca_divs"]
            entry_open = ((opens or {}).get(sym) or {}).get(entry)
            peak_from, peak_cap = "", False  # oldest split ex-date applied in this call; a late reverse split among them
            listed = [(sp["date"], sp["ratio"]) for sp in ca.get("splits", []) if self._usable(sp["ratio"])]
            for sp in sorted(ca.get("splits", []), key=lambda x: x["date"]):  # oldest first: each ratio is on top of the last
                ex, ratio = sp["date"], sp["ratio"]
                seen = pos.setdefault("ca_split_ratio", {})
                if ex <= pos["ca_split_since"] and self._usable(ratio):  # in the position's basis already: an anchor (95c)
                    seen.setdefault(ex, ratio)
                if ex <= pos["ca_split_since"] or ex > upto or ex in pos["ca_splits"]:
                    continue
                if not self._usable(ratio):
                    notes.append(f"split {sym} on {ex} skipped: ratio {ratio!r} is not a finite positive number")
                    continue
                same = [d for d, r in seen.items() if math.isclose(r, ratio, rel_tol=1e-9)
                        and abs((datetime.date.fromisoformat(ex) - datetime.date.fromisoformat(d)).days) <= same_split_days
                        and (d in pos["ca_splits"] or d > entry or self._shows_split(px_by_date, d, r, listed, upto))]
                pos["ca_splits"].append(ex)
                seen[ex] = ratio
                if same:  # 95(c): the feed moved a split this position has already: never split twice
                    notes.append(f"split {sym} {ratio:g}:1 on {ex} not applied: the split of {same[0]} at a moved date")
                    continue
                late = marked >= ex  # a decision marked a post-split bar already: last_price is in the new basis
                before = ([q for d, q in held if d < ex] or [held[0][1]])[-1]  # held at the close before the ex-date
                # every fill since the ex-date traded post-split shares, so only `before` is multiplied
                new_qty = pos["qty"] * ratio if before == pos["qty"] else max(0, pos["qty"] + before * (ratio - 1))
                whole = math.floor(new_qty + 1e-9)
                px = pos["last_price"] if late else pos["last_price"] / ratio
                self.state["cash"] += (new_qty - whole) * px  # cash in lieu of a fractional share
                # added since: the total cost basis over the new count. Trimmed since: a sale leaves avg_cost alone
                pos["avg_cost"] = pos["avg_cost"] / (new_qty / pos["qty"] if pos["qty"] > before else ratio)
                pos["qty"], pos["last_price"] = whole, px
                if "peak_close" in pos:
                    pos["peak_close"] = pos["peak_close"] / ratio
                    peak_from = peak_from or ex
                    peak_cap = peak_cap or (late and ratio < 1)
                owed = [dv for dv in ca.get("dividends", []) if ex < dv["date"] and dv["date"] in done and self._usable(dv["amount"])]
                paid = [([q for d, q in held if d < dv["date"]] or [held[0][1]])[-1] for dv in owed]
                for rec in held:  # the feed restates older dividends per post-split share: exact before ex, whole after (95a)
                    rec[1] = rec[1] * ratio if rec[0] < ex else math.floor(max(0, rec[1] + before * (ratio - 1)) + 1e-9)
                if all(d != ex for d, _ in held):  # from the close of ex: whole shares, the fraction was paid in cash
                    held.insert(sum(d < ex for d, _ in held), [ex, math.floor(before * ratio + 1e-9)])
                for dv, was in zip(owed, paid):  # paid per post-split share on the unsplit count: pay the rest
                    now = ([q for d, q in held if d < dv["date"]] or [held[0][1]])[-1]
                    self.state["cash"] += (now - was) * dv["amount"] * (1 - withholding)
                notes.append(f"split {sym} {ratio:g}:1 on {ex}" + (" (listed late)" if late else ""))
            if peak_from:  # once, after every split: the feed's closes are already in the final basis
                peak = max([pos["peak_close"]] + [v for d, v in px_by_date.items() if peak_from <= d <= marked])
                if peak_cap and self._usable(entry_open) and entry in px_by_date:
                    peak = min(peak, max([entry_open] + [v for d, v in px_by_date.items() if entry <= d <= marked]))
                pos["peak_close"] = peak
            later, div_notes, old_basis = 1.0, [], []  # later: the feed's factors of the ex-dates after this one (None = unknown)
            for dv in sorted(ca.get("dividends", []), key=lambda d: d["date"], reverse=True):  # newest first
                if dv["date"] <= entry:
                    break
                if dv["date"] > upto:  # not ex yet: no cash, and the feed as of upto has not adjusted for it either
                    continue
                if dv["date"] <= pos["ca_div_since"]:  # the old code's window: no cash, the peak is compared below
                    if dv["date"] not in done:
                        old_basis.append(dv["date"])
                    continue
                if not self._usable(dv["amount"]):  # never into cash or the peak; not done: a corrected listing pays once
                    later = None  # its factor is unknown, so the older ones cannot be divided out either
                    if dv["date"] not in done:
                        div_notes.append(f"dividend {sym} on {dv['date']} skipped: amount {dv['amount']!r} is not a "
                                         "finite positive number")
                    continue
                before = [d for d in px_by_date if d < dv["date"]]
                adj = px_by_date[max(before)] if before and later else None
                factor = None
                if adj:
                    base = adj / later  # that close in the price basis right after this ex-date: raw - dividend
                    factor = base / (base + dv["amount"])  # = 1 - dividend / raw close before the ex-date
                    if not (math.isfinite(factor) and 0 < factor <= 1):  # an inf or absurd close: never a NaN peak,
                        factor = None  # which would switch the stop off for good ('px < nan' is always False)
                later = later * factor if factor else None
                if dv["date"] in done:  # applied before: only its factor is needed, for an older one listed late
                    continue
                done.append(dv["date"])
                qty = ([q for d, q in held if d < dv["date"]] or [held[0][1]])[-1]  # held at the close before the ex-date
                cash = qty * dv["amount"] * (1 - withholding)
                self.state["cash"] += cash
                note = f"dividend {sym} {dv['amount']}/sh -> ${cash:,.2f} net on {dv['date']}"
                if factor and "peak_close" in pos:
                    old_peak = pos["peak_close"]
                    since_ex = [v for d, v in px_by_date.items() if dv["date"] <= d <= marked]
                    pos["peak_close"] = min(old_peak, max([old_peak * factor] + since_ex))
                    note += f"; peak_close {old_peak:.2f} -> {pos['peak_close']:.2f}"
                else:
                    note += "; peak_close unchanged (no close before the ex-date)"
                div_notes.append(note)
            notes.extend(reversed(div_notes))
            if old_basis and self._usable(entry_open) and entry in px_by_date:
                done.extend(old_basis)
                feed_peak = max([entry_open] + [v for d, v in px_by_date.items() if entry <= d <= marked])
                if pos.get("peak_close", feed_peak) > feed_peak:
                    notes.append(f"dividend {sym} on {', '.join(sorted(old_basis))} had not reached the peak: "
                                 f"peak_close {pos['peak_close']:.2f} -> {feed_peak:.2f} (the feed's high since entry; no cash)")
                    pos["peak_close"] = feed_peak
            pos["ca_applied_through"] = max(since, upto)
            if pos["qty"] <= 0:
                del self.positions[sym]
        return notes

    @staticmethod
    def _shows_split(closes: dict, d: str, ratio: float, listed: list, upto: str) -> bool:
        """Whether the feed's closes show a real split of `ratio` at d. The feed divides every close before a listed
        date by its ratio, so the real move from the last close before d to the first close on or after it is the
        feed's move times the ratios it lists in between (listed: [(date, ratio)]). The splits of other ratios listed
        in between are another explanation of that move (o: the sum of their logs), and so is each split of another
        ratio the feed lists at another date (its date may be the wrong one; a ratio also listed in between is taken
        as that same split listed twice). It shows the split when the move's log is nearer log(ratio), or
        log(ratio) + o, than it is to 0, to o and to each of those. With no other ratio listed that is: nearer
        log(ratio) than 0. Round 5 had only that test, so a real split of another ratio listed at d passed for the
        split of `ratio` (truth fuzz seed 73 #1916: a 1:10 at the date of a stale 1:2 anchor, and the real 1:2 days
        later was skipped); round 6 took only the ratios listed in between, so the same 1:10 listed at a wrong date
        passed too (critic r6 mixed fuzz seeds 1012 #2337 and 1015 #1451, about $4,500 invented on a $10,000 book;
        1024 #1116: log(ratio) + o of a 1:2 anchor and a 10:1 listed at its date read a real 4:1 as shown). A split
        the feed does not list at all when the anchor is matched is no explanation: it reads as before (a ceiling).
        Closes after upto are never read (hard rule 7). Without a
        close on both sides: yes. A close that is not a finite positive number counts as missing, and so do two
        closes whose quotient under- or overflows: a math error here would stop the cycle."""
        usable = {k: v for k, v in closes.items() if PaperBroker._usable(v)}  # an absurd close counts as missing
        before, after = [k for k in usable if k < d], [k for k in usable if d <= k <= upto]
        if not before or not after:
            return True
        b, a = max(before), min(after)
        move = usable[b] / usable[a]
        if not PaperBroker._usable(move):  # two finite closes whose quotient under- or overflows: no evidence either
            return True
        inside = [r for x, r in listed if b < x <= a]
        g = math.log(move) + sum(math.log(r) for r in inside)
        o = sum(math.log(r) for r in inside if not math.isclose(r, ratio, rel_tol=1e-9))
        far = [math.log(r) for x, r in listed  # a split of another ratio listed at another date: its date may be wrong
               if not b < x <= a and not any(math.isclose(r, s, rel_tol=1e-9) for s in inside + [ratio])]
        return min(abs(g - math.log(ratio)), abs(g - math.log(ratio) - o)) < min(abs(g - h) for h in [0.0, o] + far)

    @staticmethod
    def _usable(v) -> bool:
        """A price that may enter peak arithmetic: a finite positive number (never a NaN peak: no stop for good)."""
        return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) and v > 0

    def _floor_qty(self, v: float) -> float:
        """Round a raw quantity down to the lot step. Whole units keep the legacy floor (int result)."""
        if self.whole:
            return math.floor(v)
        return round(math.floor(v / self.qty_step + 1e-9) * self.qty_step, 8)

    def maybe_reset_peak(self, regime: str, date: str, days_required: int = 20, dd_halve: float = -0.10, dd_flat: float = -0.20,
                         reentry_ref: float | None = None) -> bool:
        """Drawdown re-entry: after going flat, reset the reference peak once the market has been risk-on for
        `days_required` consecutive decisions, so the breaker is not a permanent exit (resumes at full scale)."""
        st = self.state
        if st.get("dd_state") != "flat":
            st.pop("riskon_streak", None)
            return False
        st["riskon_streak"] = st.get("riskon_streak", 0) + 1 if regime.startswith("risk_on") else 0
        if st["riskon_streak"] >= days_required:
            eq = st["cash"] + sum(p["qty"] * p["last_price"] for p in self.positions.values())
            # reference peak in the middle of the "halved" band, so a day of interest cannot flip it to normal
            if reentry_ref is None:
                reentry_ref = (dd_halve + dd_flat) / 2 if dd_halve > dd_flat else dd_flat / 2
            st["peak_equity"] = eq / (1 + reentry_ref)
            st["riskon_streak"] = 0
            st.setdefault("peak_resets", []).append(date)
            return True
        return False

    def peak_ratio(self, prices: dict) -> float:
        return self.equity(prices) / max(self.state.get("peak_equity", 1.0), 1e-9)

    # ---- execution ---------------------------------------------------------------------------
    def rebalance(
        self,
        targets: dict[str, float],
        prices: dict,
        date: str,
        band: float = 0.02,
        min_trade_value: float = 500.0,
        stopped: list | None = None,
        cooldown_until: str | None = None,
        exits_only: bool = False,
        force: set | None = None,
        frozen: set | None = None,
    ) -> list[dict]:
        """Move toward target weights. Sells first, then buys. exits_only: only close positions whose target
        is 0 (off-cycle days: act on stops, never re-trade gaps). Returns executed fills."""
        eq = self.equity(prices)
        cur = self.weights(prices)
        fills = []
        stopped = set(stopped or [])
        syms = sorted(set(cur) | set(targets))
        orders = []
        for s in syms:
            px = prices.get(s)
            if not px or px != px or (frozen and s in frozen):
                continue
            tw, cw = targets.get(s, 0.0), cur.get(s, 0.0)
            exiting = tw == 0 and cw > 0
            if exits_only and tw >= cw:  # off-cycle: never buy; exits, stops, shrinks and earnings caps still sell
                continue
            forced = force is not None and s in force and tw < cw  # explicit risk reduction (Claude shrink) always trades
            if not exiting and not forced and abs(tw - cw) < band:
                continue
            delta_val = (tw - cw) * eq
            if not exiting and abs(delta_val) < min_trade_value:
                continue
            orders.append((s, px, delta_val, exiting))
        for s, px, delta_val, exiting in sorted(orders, key=lambda o: o[2]):  # sells (negative) first
            if delta_val < 0:
                held = self.positions.get(s, {}).get("qty", 0)
                qty = held if exiting else min(held, self._floor_qty(-delta_val / px))
                if qty <= 0:
                    continue
                f = self._fill(s, -qty, px, date)
                f["reason"] = "stop" if s in stopped else ("exit" if exiting else "trim")
                fills.append(f)
                if s in stopped and cooldown_until:
                    self.state.setdefault("blocked", {})[s] = cooldown_until
            else:
                buy_px = px * (1 + self.slippage)
                unit = buy_px * (1 + self.fee) + self.commission
                qty = self._floor_qty(min(delta_val, self.cash) / unit)
                while qty > 0 and qty * unit > self.cash:  # float guard: never spend more than cash
                    qty = self._floor_qty(qty - self.qty_step) if qty - self.qty_step > 0 else 0
                if qty <= 0:
                    continue
                f = self._fill(s, qty, px, date)
                f["reason"] = "add" if s in cur else "entry"
                fills.append(f)
        return fills

    def _fill(self, sym: str, qty: float, px: float, date: str) -> dict:
        side = "BUY" if qty > 0 else "SELL"
        fill_px = px * (1 + self.slippage) if qty > 0 else px * (1 - self.slippage)
        cost = qty * fill_px + abs(qty) * self.commission
        fee = abs(qty) * fill_px * self.fee
        self.state["cash"] -= cost + fee
        if fee:
            self.state["fees_paid"] = self.state.get("fees_paid", 0.0) + fee
        pos = self.positions.get(sym)
        realized = -fee if (qty > 0 and fee) else 0.0
        if qty > 0:
            if pos:
                new_qty = pos["qty"] + qty if self.whole else round(pos["qty"] + qty, 8)  # both on the step already
                pos["avg_cost"] = (pos["avg_cost"] * pos["qty"] + fill_px * qty) / new_qty
                pos["qty"] = new_qty
            else:
                self.positions[sym] = {"qty": qty, "avg_cost": fill_px, "entry_date": date, "peak_close": px, "last_price": px}
                listed = self.ca_listed.get(sym, {})
                born = {ex: r for ex, r in listed.items() if ex > date}
                feed = (self.ca_opens.get(sym) or {}).get(date)  # the feed's open (else close) of the fill date: adjusted
                every = math.prod(r for ex, r in self.ca_pairs.get(sym, []) if ex > date)  # two at one date: both
                raw = feed * every if born and self._usable(feed) and self._usable(px) else None
                if (self._usable(raw) and self._usable(px / feed) and self._usable(px / raw)
                        and abs(math.log(px / feed)) > abs(math.log(px / raw))):
                    born = {}  # nearer the raw open (an intraday bar not adjusted yet): pre-split shares, split as usual
                if born:  # 95(e): priced at the feed's open, which this run's listing already divided: post-split shares
                    self.positions[sym].update(ca_splits=sorted(born), ca_split_since=date)
                if listed:  # 95(c): every split in its basis from birth anchors a later move of that split
                    self.positions[sym]["ca_split_ratio"] = {**{ex: r for ex, r in listed.items() if ex <= date}, **born}
        else:
            realized = (fill_px - pos["avg_cost"]) * (-qty) - fee
            pos["qty"] += qty
            if not self.whole:
                pos["qty"] = round(pos["qty"], 8)
            if pos["qty"] <= 0 or pos["qty"] < self.qty_step - 1e-12:  # dust below one lot is dropped
                del self.positions[sym]
        out = {
            "date": date,
            "symbol": sym,
            "side": side,
            "qty": abs(qty),
            "price": round(fill_px, 4),
            "value": round(abs(qty) * fill_px, 2),
            "realized_pnl": round(realized, 2),
        }
        if fee:
            out["fee"] = round(fee, 4)
        return out
