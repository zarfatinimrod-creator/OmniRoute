"""Paper broker: simulated account with realistic fills (slippage, whole shares, cash yield).

State is a plain JSON-able dict so it can be committed to git and read by humans.
"""

from __future__ import annotations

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
    def mark(self, prices: dict, date: str, cash_yield_annual: float = 0.0, trading_days: int = 252) -> float:
        """End-of-day mark: accrue cash yield, update peak closes for trailing stops, track equity peak."""
        if self.state["cash"] > 0 and cash_yield_annual:
            self.state["cash"] *= (1 + cash_yield_annual) ** (1 / trading_days)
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
                                opens: dict | None = None) -> list[str]:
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
          up, once. Splits keep the date mark ca_applied_through.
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
        never raised. It runs once per such dividend, the first time it is listed with the entry bar present."""
        notes = []
        marked = self.state.get("last_mark") or ""  # the last bar a decision marked: peak_close knows no later close
        for sym, pos in list(self.positions.items()):
            ca = actions.get(sym) or {}
            since = pos.get("ca_applied_through") or pos.get("entry_date", "")
            if "ca_divs" not in pos:
                pos["ca_divs"], pos["ca_div_since"] = [], since
            held = pos.setdefault("ca_qty", [])
            if not held or held[-1][1] != pos["qty"]:
                held.append([since, pos["qty"]])
            for sp in ca.get("splits", []):
                if since < sp["date"] <= upto and sp["ratio"] > 0:
                    new_qty = pos["qty"] * sp["ratio"]
                    whole = math.floor(new_qty + 1e-9)
                    px = pos["last_price"] / sp["ratio"]
                    self.state["cash"] += (new_qty - whole) * px  # cash in lieu of a fractional share
                    pos["qty"] = whole
                    for k in ("avg_cost", "peak_close", "last_price"):
                        pos[k] = pos[k] / sp["ratio"]
                    for rec in held:  # the feed restates older dividends per post-split share
                        rec[1] = rec[1] * sp["ratio"]
                    notes.append(f"split {sym} {sp['ratio']:g}:1 on {sp['date']}")
            px_by_date = {d: v for d, v in ((closes or {}).get(sym) or {}).items() if self._usable(v)}
            entry, done = pos.get("entry_date", ""), pos["ca_divs"]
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
                before = [d for d in px_by_date if d < dv["date"]]
                adj = px_by_date[max(before)] if before and later else None
                factor = None
                if adj and dv["amount"] > 0:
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
            entry_open = ((opens or {}).get(sym) or {}).get(entry)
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
