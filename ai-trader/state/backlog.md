# Improvement backlog (the weekly review takes the top open item)

Every item: implement behind a config switch -> paired sweep before/after (strategy-time-machine) -> quant-critic
PASS -> only then merge. Sources: research/2026-11-09-repo-sweep-take-list.md, research/*.md, critic notes.

## Open (priority order)
2026-12-23 REPEATED CAUSE engine_down (reviews of 2026-11-10 MU and 2026-12-23 for the 12-14 sales): both fixed - the news engine death by the supervisor (11-11), the trader-session death by the outside watcher (backlog 94, done 12-23). The repeat counts of regime_trim and atr_stop_hit (9 each) come from that one ops_defect review covering 9 sales of one event; those exits worked as written, no defect.
102. DONE 2026-12-23 (merged f84fa771 from 488eec3a; quant-critic PASS, 0 blocking; suite 1084 OK; red before the fix:
    'Lists differ: [D2, D1] != [D2]'). Follow-ups below stay open. [defect][stocks][live path, found 2026-12-23 open, no trade] The open run decided on an OLDER close than the
    decision already recorded. Yahoo's daily reply had a null 2026-12-22 row for SPY, AMGN, PG (and the rest; read
    about 14:56Z: 12-21 731.48, 12-22 None, 12-23 intraday), the panel dropped it, so at 14:54Z last = 12-23 (not final) and
    prev = 12-21. cycle.py re-decides whenever pending.decision_date != dec_bar, so it replaced the 12-22 decision
    (close run 12-22 21:26Z) with a new 2026-12-21 record (decisions.jsonl, logged 2026-12-23T14:54:43Z) and filled it
    again at today's open (exits_only, nothing traded: executed []). Harmless today (no rebalance, no stop); on a
    rebalance or stop day it could trade on a stale close. The crypto branch already refuses this (backlog 68:
    'never decide on an older close'); the stock branch has no such guard. Fix (rule 4; cycle.py is not on the
    time-machine list, so critic + unit suite): never decide on a close older than the recorded decision date.
    Open after the fix: a stock panel with a missing final row (no hourly rebuild for stocks) still feeds the next
    decision across the gap; the close slot checks whether Yahoo refilled 12-22.
    2026-12-23 close: Yahoo's 12-22 row still null (SPY 12-21 731.48, 12-22 None, 12-23 734.44, read 21:23Z). The
    12-23 decision was made on the gapped panel (no rebalance, no stop, no entries). Grading also waits on it: no
    prediction matured today, because the 12-22 row is one of the counted trading days.
    2026-12-24: Yahoo refilled the 12-22 row (SPY 728.70, TTWO 212.19, read 21:42Z). The 12-24 close graded 127
    predictions, among them the ones that had waited at 12-23 (eval_date 2026-12-23 in state/grades.jsonl). The gap
    was seen from the 12-23 open run (14:54Z) to the 12-23 close; the 12-23 decision was the only one made on it.
    2026-12-26 (weekly review): h1 and h3 DONE, merged d0f9a8fe (quant-critic PASS, 0 blocking; 4 new tests in
    tests/test_cycle_older_close.py; full suite 1088, 1 failure that predates it, item 103). h2 stays open. Gate notes:
    the crypto backlog-68 message at cycle.py:892-893 still always names the fill (pinned by
    tests/test_crypto_hourly_rebuild.py:198); a refused propose keeps the earlier proposal.json, which then carries the
    recorded decision date (safe, but proposal.json is not always the newest date).
    Critic follow-ups (nonblocking): (h1) `cycle --propose` still proposes on the older close and saves proposal.json
    dated D1, so a desk veto/shrink logged in that window would bind to no decision (cycle.py:915 skips the guard under
    propose; one condition change); (h2) a blocked run appends an event, so each slot notifies until a newer final
    close (as backlog 68 does); (h3) the message says the waiting order fills also when nothing waits (cosmetic).
    The extra 2026-12-21 record logged 14:54:43Z stays in decisions.jsonl (append-only chain); it traded nothing.
Owner's decision 2026-11-16 (research/2026-11-16-real-money-review.md): stock and crypto strategy parameters FROZEN;
the improvement effort goes to item 3 (opportunistic insider purchases, log-only book, sealed holdout, kill criterion
written first) after defects; real-money gate = 6 months forward (CLAUDE.md hard rule 1).

2026-12-13 (second session outage in 7 days, item 94): 94 is now the TOP item. It is a repeated ops defect and its fix
(an outside watcher) waits only for the owner's yes, asked again 2026-12-13.
First, from the MU loss review of 2026-11-10 (defects and owner decisions): 72 (crypto data defect, found 2026-11-14), 33, 44, 34, 35, 39, 40 - then the list below.
2026-11-28 (weekly review): 84 moves up to right after 72. It is a live-path defect of the crypto book (an odd Coinbase
reply can abort a decision, the same loss shape as the frozen exit of 2026-11-13, ops_defect -6,153.20), while the
effects of 33, 34 and 35 are covered by the news hold for as long as it lasts. Order now: REPEATED CAUSE dividend_unadjusted_peak (2 losses: stocks:09c0dbc4 and stocks:97239ae2; the second fix 637f20a1 landed 2026-12-02, its live check is the next dividend in a held name: LIN ex 2026-12-03; PASSED 2026-12-06 06:17 UTC on the late path - the outage made LIN ex 12-03 and UNP ex 12-04 land in one run on the 12-04 close: main paid once, LIN 7 sh $8.40 net and UNP 20 sh $21.30 net, peaks 522.96->521.36 and 304.20->302.77; shadow LIN 15 sh $18.00 and UNP $21.30, cash deltas match to the cent after one day of cash yield, state/portfolio.json, state/shadow_portfolio.json), 92 (owner: missed dividend cash), 94 (session outage went unnoticed 3.5 days; owner decision on an outside watcher), 95 (split corners from the 90 gates; (a) is a small regression of the 90 fix), 96, 91 (b, c), 88 (live alerting defect, 2026-12-01), 72, 84, 33, 44, 34, 35, 39, 40.
1. [defect] Learning label credits the overnight gap: learn.forward_excess uses close(d)->close(d+h) but fills are
   at open(d+1). Use open(d+1)->open(d+1+h); mature at asof-h-1; rerun placebo; add a test that the label equals
   the return the backtest earns (qlib leak-gap 2; FinRL-Trading label assertion).
2. [parity] Backtest ignores earnings_blackout/earnings_max_position_pct; build a point-in-time earnings table from
   SEC 8-K Item 2.02 acceptance times (day-trader-skill trader-analyst/facts.py) and apply in both paths. Live
   cooldown uses BDay (ignores NYSE holidays) - use the trading-day index.
3. [signal] SEC Form 4 opportunistic insider purchases (officers/directors, code P, Cohen-Malloy-Pomorski routine
   filter, cluster count) - strongest evidence in the research; start as a log-only overlay, promote only after a
   forward record + placebo gate.
   2026-11-24: owner approved spec rev 2 (research/specs/2026-11-16-insider-book-design.md) with all 16
   recommendations of its section 9 (answer א, in chat). Blocked only on owner actions: AITRADER_SEC_CONTACT (env var)
   and a free Tiingo key (network secret). Build plan next (Fable builds, Opus gates, claims first), starting with the
   parts that need neither.
4. [measurement] Desk scorecard: per-rating table for source=desk, veto/shrink value line (20d excess of
   shrunk/vetoed names vs passed names = Claude vs shadow), slugging, n<20 warnings.
5. [measurement] Residual-edge gate: alpha vs SPY + equal-weight + 12-1 momentum basket + gross-matched SPY/cash,
   Newey-West t (tradermonty residual-edge-analyzer, stdlib).
6. [robustness] Sealed holdout (--holdout-from, plan hash in trials.jsonl), PBO over sweep variants, BH over the
   signals' IC p-values, cost break-even bps.
7. [turnover] max_replacements_per_rebalance (2-4) and min_hold_days (5-10) as sweep variants; Ledoit-Wolf
   shrinkage for the 60-day covariance (qlib riskmodel/shrink.py).
8. [data] Data-quality gate in load_market (quarantine gaps / |move|>50%), stale-quote guard in live_prices.
9. [desk] 8-K event classifier in the brief (day-trader-skill trader-news ITEMS_8K), SEC rate limiter.
10. [universe] Point-in-time S&P membership mask for NEW entries (survivorship), report the bias.
11. [desk] Number-grounding lint for desk output and lessons (every number must match the brief within 0.5%).
12. [desk] Thesis records with machine-checkable tripwires (state/theses.jsonl), recomputed post-close.
13. [overlay] House PTR overlay via trader-pelosi (free Quiver substitute), graded by filing date.
14. [ops] Move ai-trader to its own private repo + GitHub Actions "body" (needs Nimrod).
15. [news][risk] Queue-at-open has no priced-in guard: a pre-market headline scored > 8 is bought at the 09:30
    open whatever the gap, and before the open the scorer's move input is null. Needs the owner's rule (for example:
    skip when the open is more than X% above the previous close) and forward evidence for X.
16. [news][risk] Code-level "no chase" guard: the priced-in brake lives only in the scorer's reading of the day
    move (broken on 2026-11-09, see lessons). Decide with the owner whether a buy is skipped in code when the stock
    is already up more than X% today.
17. [news][ops] Engine supervisor that restarts a dead engine within seconds (today: two scheduled watchdogs,
    worst case about 30 minutes; the 2026-11-09 17:26 UTC death left no trace). Journal scorer failures and
    headlines dropped unscored (147 on 2026-11-09 with no logged reason) instead of printing them.
18. [news][measurement] De-duplicate the same article across ticker feeds before grading (371 distinct headlines
    in 524 scored rows on 2026-11-09; 53 of the 126 one-day calls are one NVDA story); 81 of 126 calls are "down"
    calls the long-only news book never trades; the scoring cost (claude -p per batch) is recorded nowhere.
19. [desk] Claude's shrinks expire at the next rebalance: overrides.json is tied to one decision date
    (cycle._apply_overrides) and the desk reviews only new entries, while its calls run 20 days. Decide (critic)
    whether an open desk Hold keeps shrinking a held name. The four shrinks of 2026-11-06 (KO, UNP, CVX, PM) end
    at the next rebalance, which can come as early as the first close where VIX leaves its top-20% band.
20. [risk] A sector ETF does not count toward its sector cap: Health stocks 19.54% + XLV 7.32% = 26.86% of equity
    (53.4% of the invested money) on 2026-11-09, with risk.max_sector_pct 30% applied to the stocks only.
21. [learning] Graded predictions feed nothing automatically (scorecard, dashboard and desk context only). Decide
    whether a source's hit rate should gate its size (desk, news rule).
22. [docs] lessons.md still lists superseded sweep numbers without a marker (v1/v2 Sharpe in the first lessons;
    the "learned weights beat priors" lesson is retracted by the placebo lesson below it).
24. [crypto] Parked and deferred minors from the crypto build (6 parked, 20 open minors, rulings R1-R19):
    research/2026-11-09-crypto-deferred-and-rulings.txt.
25. [alerts] Engine alerts are written in English; the owner reads Hebrew. Translate the urgent ones.
28. [news][risk] The priced-in rule now really softens negative scores on a stock that already fell, so the
    bad-news exit (score <= 2) on a held name fires less. Owner/critic decision: never soften a negative score.
29. [news][signal] Before the open and after the close the scorer gets no move (null), and in session the brake uses
    the stock's own move with no market reference (on 2026-11-09, 39 of the 74 names were up 2% or more). Pass a
    pre-market move and the benchmark's move; ties to item 15.
30. [news][model] Compare scorer models on the same headlines (agreement, delay, cost). Haiku 5.5 today; the owner's
    standing order is Fable 5.2 for all work, and the scorer is his decision with these numbers.

33. [news][defect] Seal the scorer call. `score_batch` starts `claude -p` in the project directory with the default
    tools, so the project's instruction files are part of every scoring call: the same headline and input gave a 9
    in 12 of 18 calls from the engine's directory against 2 of 18 from an empty one, and every edit of CLAUDE.md is
    an untested change to what is bought. Fix: an empty directory and no tools (the second check already runs that
    way: `--tools "" --`), after a side-by-side run on real headlines at both thresholds (> 8 buys, <= 2 sells).
    It is a scorer change: rule 4 and the owner's approval (ties to 30 and to the lean-scorer trial in
    research/2026-11-10-upgrade-roadmap.txt). Until then every score row carries `context`, a stamp of those files.
34. [news][risk][owner] The queue at the open buys on a score that was given with no move input (replays of the MU
    headline with a null move: a 9 in 10 of 17 calls), at the 09:30 price even when the queue is processed later.
    Options for the owner: no queued buys until a gap-at-open measure exists; or an expiry and a fill window (use
    the 09:30 open only within N seconds of it, else the first live quote). Ties to 15 and 29. Covered by the news
    hold while it lasts.
35. [news][rule][owner] The three guards on trial (`news.guards` = log: no_chase, second_check, stop_cooldown).
    Read state/news_checks.jsonl against the graded predictions once it holds 30+ above-the-line headlines; a guard
    is proposed for enforcing only with |t| > 2, through rule 4 and with the owner's answer. Before `enforce` can be
    switched on at all: handle a batch in two passes (scores and bad-news sales first, then buys and checks), or an
    enforced check ages the quote of a sale behind it (quant gate, 2026-11-10). Known limits: 3.0% is the stop
    distance, not a measured number, and on 2026-11-09 half the universe was up 2% or more (29); the stop cooldown
    reads the sale's reason text, key it on realized_pnl < 0.
36. [news][rule][owner] Catch-up stop. When a stop was traded through unseen the owner is only told
    (`stop_catchup` = alert). Whether such a position is then sold at the first live quote (`sell`) is his reading
    of "sell at -3%, no exceptions". Evidence so far: one case (MU 2026-11-10: a sale at 14:38 UTC would have
    realized about -120.7 against -137.70).
37. [news][risk][owner] The -3% stop is inside ordinary movement for about half the news universe (median
    14-session range 3.0%; next-session low 3%+ under the close on 12.7% of stock-days, MU 35%). Options: skip
    names above a volatility line, or size down (MU: 2 shares, about -46 instead of -137.70). The measure and the
    number are the owner's; he gets the coverage table first (logs/2026-11-10-loss-postmortem.md).
38. [news][risk][owner] Overnight holds: MU opened 2.15% under its close and stops are not checked outside the
    session by design. Decide: flat by the close, or accept. Also numeric brakes after losses (daily loss limit,
    burst limit): his numbers, built when he chooses.
39. [news][ops] Engine availability beyond the watchdogs (extends 17; research/2026-11-10-upgrade-roadmap.txt,
    project 1): an uptime ledger, a supervisor that restarts within seconds, a standby before the 2-hour cap, and
    a check from outside the container. Today: tracked background task, `--minutes 110`, two watchdogs, the session
    is woken when the task ends (but waits behind a running turn). No watchdog visit after 15:37 New York. The
    three crypto slots created on 2026-11-11 do not run `postmortem`: add the step to them.
40. [news][ops] The engine and the checkout. Every start loads the working tree as it is (the 16:54 UTC start of
    2026-11-10 loaded code that had not passed its gate), and `git pull --rebase` in the directory the engine
    writes to can check out an older journal for a moment. Run the engine from a checkout that only moves on a
    gated commit, or refuse to start on a dirty tree; today the heartbeat only shows it (`code.commit`,
    `code.dirty`). Heavy jobs (a sweep, a gate) on the engine's machine slow its loop: load average 8 on 4 cores
    on 2026-11-10 while the book was flat.
41. [news][measurement] A time machine for the news rules: archive every headline with its first-seen time and the
    one-minute bars (Yahoo keeps them 30 days and changes them between fetches: the 14:30 UTC bar of 2026-11-10 was
    seen with lows 709.90 and 710.22), then replay entry and exit rules. A fresh quote right before every fill
    (today: the quote from before scoring, up to max_quote_age_minutes old) and the move since publication as a
    logged field (MU: +0.09%).
42. [postmortem] Crypto: the entry fee sits on the BUY row, so `losses()` estimates a sale's loss as realized_pnl
    less one more fee of its own size. Replace it with the true round-trip P&L when the crypto book has sales.
    A loss review after a chain repair shows its cause under REPEATED CAUSES (README): count reviews of live keys.
43. [news] Smaller ones from the gates of 2026-11-10: the 10-day look-back for the previous session and the default
    timeouts are still literals; the catch-up reads today's bars only (a stretch of an earlier day is only said);
    a journal row and the book are written one after the other (a kill between them: reconcile at start); the
    30-minute freshness rule measures Yahoo's stamp, not the age of the news; a latency cap can be studied from
    `latency_s` once grades exist; whether an engine alert reached the phone is recorded nowhere; `news-exit`
    sales and refusals still say "operator"/"owner" also when the session asked (ties to 25, 26).
44. [news][ops] Should-fix items of the last gate (2026-11-10, PASS on the pushed tree), in its order: (1) a held
    name with no live quote has its minute bars asked for at every look when the answer is empty or short (up to
    350 reads an hour per name; a read slower than about 9.5 s doubles the gap between live stop looks): ask the
    same stretch again only after stop_catchup_gap_seconds; (2) an engine started before the open writes the
    heartbeat with no stop stamp and then falls back to the equity curve, so the "not checked since yesterday"
    alert can still fire when the last equity point is more than 90 s before the bell; (3) enforce only: a thread
    that cannot start raises out of the step instead of being a refusal; (4) the last unpublished minute of a
    down-stretch is not read back once the name has a live quote again; (5) on a new container the engine primes
    and never scores fresh bad news on a name it holds (news_seen.json is not in git): do not prime away the
    headlines of held names; (6) one waiting thread per pending trial check, and up to three scorer processes
    outlive an engine that ends in market hours: one worker with a queue, kill them at the end; (7) after a kill
    in the middle of a step the headlines already scored are scored again (duplicate score rows, never a
    duplicate buy).

45. [desk][docs] The trading-desk skill disagrees with itself on cost: its steps ask for six agent calls a name
    (bull, bear, one rebuttal each, the inversion lens, the risk team) and its cost guard says three. The COP desk
    of 2026-11-10 used six, about 120k tokens each, most of it context. Decide which is meant, and give the roles
    only the brief. The skill file is under the one-builder rule (BUILD_CLAIMS.md): claim it first.
46. [news][defect] A day-move that is not a finite number is read as known. `_buy` treats only None as "not
    known": on trial the moves '5.8', 'n/a', NaN, [5.8] and True are all bought, and NaN and True are bought even
    with the guards enforced (probe in research/2026-11-10-loss-protocol-pins/NOTES.md, section 8). Not reachable
    from the live loop today (`live_price` gives a rounded float or None, and any error becomes None), and buys
    are on hold. Fix: read anything that is not a finite number as None, before `if move is None`; rule 4. The
    file is under the main session's claim.
47. [tests] Fold `tests/test_loss_protocol_pins.py` into the classes it extends and delete it
    (research/2026-11-10-loss-protocol-pins/waiting.diff or fold.py), with the wait for background "trial-check"
    threads in `_Engine.setUp/tearDown`. Old tests that fail by the clock and are still in the suite: three at 23:59
    or just after midnight New York (in the diff), fourteen when a day turns inside them (eleven in CatchUpStop at
    UTC midnight: one fixed day in its setUp closes them; list in tools/ there). `tests/test_audit_fixes.py` starts
    git once a run; the Checker tests leave an empty aitrader-scorer directory in the temp directory.
48. [news][docs] config.json `news._note_guards`: with stop_catchup_gap_seconds 90 under stop_catchup_min_seconds
    120 the minimum decides alone when minute bars are read back (any gap from 0 to 119 behaves the same). The 90
    is in force in a second role the note does not name: how close to the closing bell the last look of an earlier
    day must be for no "not checked since" alert. Say both in the note.
49. [news] Two observations from the review of the pins, not yet looked into: (a) in the default catch-up mode a
    held name with no live quote and unreadable minute bars still gets a "looked at" stamp in the heartbeat (the
    owner is told once), so a restart does not read that stretch back; (b) `news-hold --release` takes effect even
    when its record in news_holds.jsonl cannot be written (the command says so and exits 1): decide whether the
    record should come first.
50. [process] The mutation harness (research/2026-11-10-loss-protocol-pins/mutation/) is not wired to anything and
    its 420 mutants are anchored on line numbers of e6a82895. After the next change to news_live.py, postmortem.py
    or __main__.py: re-anchor them, run them, and treat a survivor in a guard, a sale or a stop look as a missing
    test. Eight survivors behave like the unchanged code (K14, K22, K27, PM64, PM75, X02, X03, BY1).
51. [news][measurement] Health row: a stop-check gap still open when the row is cut is not in it, and the open
    window is lost when the engine stops (second gate: 4 s with no check read stop_gap_max_s 0.0; 4 steps, 0 rows).
52. [news][measurement] A headline whose score is already journaled gets "step_failed" when a later write in the
    same chunk fails (second gate): write its "scored" row right after its news_scores row.
53. [news] Small ones (second gate): a book save that fails before a request is cleared is journaled with where
    "news_exits"; a headline older than seen_keep_days leaves no news_seen_log row; an undated quote leaves the
    blind-stop alert without its price time.
54. [review] No gate round is on record for the fix commits after the gates' last round (made on base 0215537a as
    cf2b2832 and 3f88543a), nor for the merge of wave 3 onto e6a82895 (the three engine commits are one there; the
    tests of both sides pass). The fixer's list: requests matched by the sale's reason; `except Exception` round the
    scorer call; first health window. From the merge: the facts of a scorer call ride on its answer (Scores.facts);
    the health row's stop gap reads _stops_checked_at; the book save before a request is cleared is save(seen=False).
55. [tests] tests/test_crypto_sweep.py and tests/test_books.py run real git through backtest.code_commit (16 and 4
    calls per suite run, measured 2026-11-10; local, read-only, 10 s timeout): patch code_commit in their setUp.
56. [time-machine] Probabilities print 0.000 and 1.000, which 2,000 resamples cannot show: print "<0.001" and
    ">0.999". Keep numpy.__version__ in the run record (gate of 2026-11-10, the part of its finding not done).
57. [time-machine] "prior weights (no learning)" equals the base on all 2,224 days of the gate's run: one of the 12
    counted variants is a duplicate inside the Deflated Sharpe spread. Find why the learner changes nothing in replay.
58. [time-machine] The ranges floor (bootstrap.min_blocks 40) is a margin, not a measured threshold: the fixer's and
    the gate's coverage differ at 250 and 500 days, neither script is in the repo. block_days stays fixed meanwhile.
59. [crypto] The crypto sweep's ranges section and run record have unit tests only: no real crypto sweep has run
    with them (research/2026-11-10-time-machine-honesty.md, Limits). Read them at the next crypto sweep.
60. [news][measurement] The calls of the second check are in no cost journal: two checker calls and one re-score for
    every headline over the buy line that reaches a buy or the queue (in the background while the guards are on
    trial). news_scorer_calls.jsonl holds the loop's scorer calls and the news-score check only (seen at the merge
    of wave 3 onto e6a82895).
61. [news] `news-exit` now fails when config.json cannot be read (it reads the two lock numbers first): on any
    error fall back to the defaults and still write the request. One test. (merge gate of 2026-11-11)
62. [news][owner] A scorer answer that is not a whole number is skipped. For buys that is the safe side; for the
    bad-news exit it is not: a score of 1.6 on a held name no longer sells (the stop still holds). Accept
    whole-number text ("1", "9") as that number, and decide with the owner what a fraction at the low end does.
    **Owner's decision (Nimrod, 2026-11-11, answer א):** for the bad-news exit a fraction is compared as it is: 2 or
    less sells (1.6 sells, 2.4 does not). Buys do not change: only a whole number above 8 buys. Evidence before the
    change: 1,190 rows in `state/news_scores.jsonl` on 2026-11-11, all whole numbers, 0 fractions, so no sale was
    missed so far. Forward measurement (as built in Task 8b of the supervisor build): "after" = the SELL rows of
    `state/news_trades.jsonl` that match a `news_scores.jsonl` row carrying `raw_score` (same symbol, same step); a
    `raw_score` row with no matching sale (blocked by the live-quote rule, or the name already sold) is its own figure;
    and the sum of `fractions` in `state/news_scorer_calls.jsonl`. Read at every Saturday review.
    Correction (quant-critic, gate of 2026-11-11): the informative "before" figure is `state/news_seen_log.jsonl`
    outcome `scorer_no_answer` (0 of 729 rows on 2026-11-11), not `news_scores.jsonl` (the old parser dropped
    fractions before anything was written). The "after" starts on the landing date of rollout step 1. Prediction
    rows made from a fraction are graded with the rounded-down score: separate them by `raw_score` when reading
    forecast accuracy. Waits for its build slot (one builder at a time: after Task 8 of the supervisor plan) and for
    rule 4.
63. [news][owner] The law says a news-exit is not undone, and the merge added `news-exit --cancel`. One sentence in
    CLAUDE.md and SKILL.md 3ב: a waiting request is cancelled only on the owner's word, and the cancel is logged.
    **Owner's decision (Nimrod, 2026-11-11, answer א):** the command stays; a waiting request is cancelled only on
    his word and the cancel is written down. In CLAUDE.md since 2026-11-11 (the loss protocol and hard rule 3).
    Still to build (queued after Task 8b of the supervisor plan, same gate): `--cancel` refuses without
    `--said TEXT` (his words) and writes a row to `state/news_exit_cancels.jsonl`; the SKILL.md 3ב lines with it.
64. [news][owner] The hold on new buys in the news book (set 2026-11-10 19:42 UTC, `state/news_hold.json`) stays.
    **Owner's decision (Nimrod, 2026-11-11, answer א):** no buys until there is a record; the engine keeps scoring
    and grading every headline. Review trigger: 10 graded headlines with a score above `news.buy_min_score` since
    the hold began (`state/news_predictions.jsonl` with `state/news_grades.jsonl`; what each guard would have said
    is in `state/news_checks.jsonl`). Then the main session brings him the count, the hit rate, the mean excess
    return against SPY at the grading horizon and what each guard would have refused, and he decides. Evidence for
    the pace: 1 headline of 1,190 scored above 8 on 2026-11-09 and 2026-11-10 (`state/news_scores.jsonl`), so
    about a month. The hold is lifted only on his word. The Saturday review writes the running count in the
    weekly report.
    Running count 2026-11-19 close: the first scores above 8 since the hold, 5 headlines of 6,133 scored since
    2026-11-10 19:42 UTC, all score 9 (`state/news_scores.jsonl`): WMT x3 (13:37, 13:58, 14:03 UTC, FY27 outlook
    raised), PANW (14:00, results beat, forecast raised), MSFT (17:56, "Microsoft Stocks Rise 3.16% as Anthropic
    Commits $47.2 Billion Minimum to Azure"). All refused by the hold (`state/news_checks.jsonl`); the log-mode
    guards would also have refused PANW (no_chase +4.55%, second_check move_recap) and MSFT (second_check
    move_recap); WMT passed the second check. None graded yet: 0 of the 10 graded headlines the review needs.
    2026-11-21: all five have 1-day grades in state/news_grades.jsonl (graded 2026-11-20 21:36Z): WMT x3 hit (excess
    +5.16%), PANW miss (-1.45%), MSFT miss (-0.08%); the 5-day grades in state/news_predictions.jsonl are pending.
    The item does not name the grading horizon: say which one when the count reaches 10.
65. [news][source] SEC filings as a faster news source, log-only first (roadmap 2026-11-10, sub-project 4).
    **Owner's decision (Nimrod, 2026-11-11, answer א):** the SEC contact address for the User-Agent is a new address
    used only by the bot; he opens it himself and gives it in chat. It lives only in the environment variable
    `AITRADER_SEC_CONTACT` (never in a file, a log, a journal, an error text or the repository; the repository is
    public). Until it exists nothing calls the SEC. Next: the design spec (being written from the roadmap), his
    approval, a plan, then the build in the one-at-a-time queue. The source moves no money until it has a forward
    record and passes rule 4 (Basic law 2, item 3).
    **Spec approved by the owner on 2026-11-11 (answer א):** `research/specs/2026-11-11-sec-filings-feed-design.md`.
    Next: its implementation plan; the build joins the one-at-a-time queue after the supervisor and the trading room.
69. [crypto][gate] Deferred by the quant-critic at the go-live gate of 2026-11-11 (PASS, round 2;
    `logs/2026-11-11-crypto-go-live.md`). None is blocking for paper. (Renumbered from 66, which another
    session also used.)
    - N1: after an expired order the next decision is a full rebalance even when the expired one was exits-only
      (`aitrader/cycle.py` `redo`). Inside caps and vol target, but the backtest always fills, so it is a live/replay
      difference. Narrower option: `expiring and old.rebalance`. Needs its own gate.
    - N2: a veto or shrink on an expired decision date does not carry to the decision that replaces it (within the
      rules); say so in the expiry alert.
    - N3: no live-cycle test on crypto_base beyond the expiry test (regime-on entry, -50% flat and re-entry through
      the cycle); `costs.exec_delay_bps` 10 is an assumption - measure it from the first fills (the backtest fills at
      open[D+1], which Yahoo rewrites to close[D]); dust below one lot is dropped without credit (under $0.10).
    - Not measured: whether Yahoo's close of bar D is final at 00:12 UTC. The R6 audit
      (`market.revised_close_alert_bps` 5) checks every decision; read `close_audit` in `state/crypto/pending.json`
      and `revised_close` rows in `state/crypto/decisions.jsonl` after the first week.
72. [crypto][defect] The backlog 70 rebuild accepts a complete but not final 23:00 1h bar: a wrong close reached a
    decision. On 2026-11-14 Yahoo's 1h bars of 11-13 were complete at 00:13:47, 00:14:14 (the rerun that decided) and
    01:08:44, all with BTC close 67,881.85; the settled 23:00 1h close is 68,223.01 and Yahoo's daily close 68,249.27,
    so the decision close was -53.8 bp off (regime_sma 73,033.55: risk_off either way, no trade changed). Two agreeing
    tries 30 s apart or a 00:30 UTC floor would both have accepted the stale bar (backlog 71 gate, commit 99d51558).
    Candidate checks, log-only first: the 1h 23:00 close equals the close of the 23:55 5m bar (matched exactly on
    settled data 11-09..11-13; not yet measured live at 00:13); or a Coinbase cross-check tighter than the 1% guard
    (backlog 70 option b). Measure at the next 00:13 runs, then rule 4. Until fixed, 71 (d) stays off. The R6 audit
    should flag the 11-13 close (about -54 bp, over the 5 bp line) at the next decision.
    2026-11-15 measurement (logs/2026-11-15-crypto-night.md): the 23:00 1h bar of 11-14 first appeared at 00:45:40
    (64,113.45) and then alternated null/value between successive fetches until at least 01:12 (Yahoo replicas
    disagree); the 5m 23:55 close equalled the 1h close in every non-null reply (same reply, so not an independent
    finality check). Settled 11-14 daily close 64,128.05: the 1h close decided on (64,113.45) was -2.3 bp off (under R6).
    2026-11-16 00:13:42: the 11-15 1h 23:00 bar had a value (65,174.53, decided on) while the 5m 23:55 bar was still
    null - a '1h 23:00 == 5m 23:55' check would have held that decision back; compare with the settled close.
    Tally so far (rebuilt close vs settled daily): 11-12 -3.8 bp, 11-13 -53.8 bp, 11-14 -2.3 bp, 11-15 -20.0 bp
    (decided 00:13 on 65,174.53 with the 5m 23:55 bar null; settled daily 65,305.06, read 2026-11-17 00:13:42; the
    final 1h 23:00 close 65,316.69 = the 5m close, +1.8 bp vs daily). The '1h 23:00 == 5m 23:55' check: would have
    held 11-15 back (right), passed 11-14 (first value final, right); 11-13 unknown (no 5m reading at the time).
    Two of two so far; keep counting. The R6 audit of the 11-15 decision runs only once a decision on 11-16 exists
    (`_audit_revised_close` needs decision_date < dec_bar); expect an alert of about -20 bp then.
    2026-11-17 00:13:28: the 11-16 rebuild declined (null_value); 1h 23:00, 5m 23:55 and daily all null at 00:13:41.
    The 1h 23:00 bar first appeared at 00:36:08 (64,816.79 = the 5m 23:55 close in the same reply), was null again at
    00:36:39 (a cycle at 00:36:21 declined too) and back at 00:38:44; the cycle at 00:38:46 decided on 64,816.79
    (Coinbase guard gap ~0). The R6 audit of the 11-15 decision fired then: +20.0 bp (decisions.jsonl revised_close).
    11-16: settled daily 64,855.84 (read 2026-11-18 00:13:08) vs 64,816.79 decided = -6.0 bp; the R6 audit fired +6.0 bp
    at 00:13:05. The 1h 23:00 close was still 64,816.79 = the 5m close a day later, so the decided value WAS final:
    the gap is the basis between Yahoo's daily close and its last 1h close (12 settled days 10-31..11-11: 1.93 to
    140.28 USD, up to 0.19%; 11-15 final 1h vs daily +1.8 bp), not finality. So the finality check (right 3 of 3 so
    far: 11-14 pass, 11-15 hold, 11-16 pass) cannot by itself stop R6 alerts on rebuilt closes; a fix must also say
    whether R6 on a yahoo_1h close should allow the basis (owner/rule-4 question), or rebuild from the 1d row's own
    source. 2026-11-18 00:13:06: the 11-17 rebuild succeeded first try (64,856.98 = 5m 23:55), daily null.
    2026-11-18 06:04:38: the 11-17 1h 23:00 close is now 64,873.18 (+2.5 bp vs the 64,856.98 decided on), and the 5m
    23:55 close moved with it (equal at 00:13 and at 06:04). So the '1h 23:00 == 5m 23:55' check PASSED a value that
    was not final: both bars come from the same reply and revise together. Tally of the check: 11-14 pass (final),
    11-15 hold (not final), 11-16 pass (final), 11-17 pass (NOT final, +2.5 bp). It is not a finality test; drop it as
    the candidate. Remaining options: a time floor measured on how late Yahoo's last revision lands, or the Coinbase
    close as the decision close (backlog 70 option b, a data-source change through rule 4).
    2026-11-19 00:14: 11-17 settled daily 64,893.95: decided 64,856.98 = -5.7 bp (over R6 5 bp); final 1h 64,873.18 =
    -3.2 bp vs daily (the basis again). Tally decided-vs-daily: 11-12 -3.8, 11-13 -53.8, 11-14 -2.3, 11-15 -20.0,
    11-16 -6.0, 11-17 -5.7 bp: 4 of 6 over the 5 bp R6 line. 11-18 rebuild declined at 00:13 (all null).
    11-18's 1h 23:00 bar first appeared at 01:28:47 UTC (null at 01:23:46); the decision ran at 01:29 (62,981.71).
    First-appearance times so far: 11-14 00:45, 11-16 00:36, 11-17 00:13 (first try), 11-18 01:28 - a fixed time floor
    before 01:30 would not always work, and a value can still be revised after it appears (11-17 +2.5 bp).
    2026-11-20 00:13: 11-18 settled daily 62,987.27; decided 62,981.71 (1h close, first seen 01:28) = -0.9 bp (under
    R6). Tally decided-vs-daily now 11-12 -3.8, 11-13 -53.8, 11-14 -2.3, 11-15 -20.0, 11-16 -6.0, 11-17 -5.7,
    11-18 -0.9 bp: 4 of 7 over 5 bp. The latest-appearing value (01:28) was the closest so far, which fits a time
    floor, but n=7. 11-19 rebuild declined at 00:13 (1h 23:00 and 5m 23:55 null).
    11-19 night (final72.py probes every ~30 s, 2026-11-20): the 1h 23:00 bar came back as 62,041.00 in 1 of 9
    replies 00:14-00:18, 4 of 72 in 00:19-00:54 and 17 of 226 in 01:08-02:58; the next reply 5 s later was null every
    time; the value never changed; the 5m 23:55 bar never appeared. Three cycle runs (00:13, 00:18, 01:08) declined;
    no decision by 02:58. A rebuild that takes the value from any of several tries would have decided at 00:18; a
    finality rule would need the same value seen more than once. Data only: a code change goes through rule 4.
    Correction 2026-11-20 06:05: the flickering value was NOT the final one. At 06:04:59 the 1h 23:00 bar and the 5m
    23:55 bar both read 61,911.17 (daily row still null), and the cycle decided on that (06:05, exec_ts 07:00). The
    62,041.00 seen 22 times overnight was +21.0 bp off it. Taking the value from any one of several tries would have
    decided on a stale replica, so the null-declines protected the decision this time; a value seen once is not
    final, and neither is a value seen repeatedly from one replica.
    2026-11-21: 11-19 settled daily 61,901.82 vs decided 61,911.17 = +1.5 bp (under R6). 11-20 was decided at 00:13:45
    on the first try on 58,868.49 (1h 23:00; 5m 23:55 null). At 06:04 the 1h and 5m bars both read 58,811.77 (daily
    still null), so the decided value is +9.6 bp off the newer one: the second night running that a value with the 5m
    bar null moved later. Candidate finality rule for rule 4: decide only when the 1h 23:00 and 5m 23:55 bars agree
    in the same reply (both nights, the agreeing pair is the later value); tally decided-vs-daily now 4 of 8 over 5 bp.
    WEEKLY PICK 2026-11-21 (the week's one improvement; build waits for Fable, back 2026-11-22 06:00 UTC, standing
    order). Evidence for a Coinbase cross-check of the decision close (data, not a parameter; the strategy freeze
    allows a data fix through rule 4): Coinbase BTC-USD daily candle close vs Yahoo's final daily close over 103 days
    since 2026-08-01 (api.exchange.coinbase.com candles granularity 86400 vs .cache/BTC-USD_10y.csv): median |diff|
    1.4 bp, 95% of days within 5 bp, mean -3.1 bp; the outliers (11-08 +22.7, 11-12 -327) sit on days the cache
    holds a non-final Yahoo value. The two non-final values of this week would have been caught: 11-19 flicker
    62,041.00 = +20.6 bp vs Coinbase 61,913.23 (the final 61,911.17 = -0.3 bp); 11-20 decided 58,868.49 = +9.1 bp vs
    Coinbase 58,814.99 (the later 58,811.77 = -0.5 bp). Plan: accept a rebuilt or daily Yahoo close only when it is
    within `crypto.close_xcheck_bp` (5) of the Coinbase daily close; otherwise decline as a rebuild_declined with
    reason xcheck and let the late run retry (log mode first: write what it would have declined, change no
    decision). Gate: unit tests + quant-critic; the change touches the crypto data path, so the critic names the
    files and the crypto sweep runs before/after if data.py is touched.
    2026-11-22 00:13: 11-20 settled daily 58,798.98; decided 58,868.49 = +11.8 bp (over R6; the audit fires at the
    next decision). Coinbase 58,814.99 = Yahoo daily -2.7 bp. Tally decided-vs-daily: 11-12 -3.8, 11-13 -53.8,
    11-14 -2.3, 11-15 -20.0, 11-16 -6.0, 11-17 -5.7, 11-18 -0.9, 11-19 +1.5, 11-20 +11.8 bp: 5 of 9 over 5 bp. The
    Coinbase cross-check (5 bp) would have held the 11-20 decision (+9.1 bp vs Coinbase at decision time).
    2026-11-22 06:04: 11-21 was decided at 00:53:33 on 60,086.00 after a confirmed poll (two probes 5 s apart). The
    Coinbase daily close of 11-21 is 60,086.00 (+0.0 bp; api.exchange.coinbase.com candles, granularity 86400);
    the Yahoo daily row of 11-21 is still null at 06:04:24, so the R6 audit of 11-21 waits for it.
    2026-11-23 00:13: 11-21 settled daily 60,094.09; decided 60,086.00 = -1.3 bp (under R6). Coinbase 60,086.00 =
    Yahoo daily -1.3 bp. Tally decided-vs-daily: 11-12 -3.8, 11-13 -53.8, 11-14 -2.3, 11-15 -20.0, 11-16 -6.0,
    11-17 -5.7, 11-18 -0.9, 11-19 +1.5, 11-20 +11.8, 11-21 -1.3 bp: 5 of 10 over 5 bp. The two decisions taken
    only once the 1h 23:00 and 5m 23:55 bars agreed (11-19 at 06:05; 11-21 at 00:53 after a confirmed poll) are
    +1.5 and -1.3 bp; the 11-20 decision (00:13, 5m 23:55 bar still null) is +11.8 bp. Two cases, not proof.
    2026-11-23 01:00 UTC: LOG MODE SHIPPED (commit cc173cf3, merged d9bc73f7). books.crypto.market close_xcheck_bp 5,
    close_xcheck_mode "log"; every crypto decision row in state/crypto/decisions.jsonl now carries diag.close_xcheck
    {mode, bp, symbols{close, coinbase, gap_bp}, would_decline, unreachable}, reusing the Coinbase guard's fetch. It
    changes no decision. Gate: builder (Fable, separate worktree) suite 930 -> 941 OK; quant-critic PASS and live-path
    review PASS (workflow wf_41efa60e-d60); no file the time machine loads touched, so no sweep (third ruling).
    Forward read: from the first decision row logged after the merge, compare would_decline with the revised_close
    row of the same date (R6, 5 bp): caught / false alarm / miss / unreachable, per day. Replay on the 11 logged
    decisions (guard gaps, decision/Coinbase - 1): would_decline on 11-13 (-52.0), 11-15 (-21.6), 11-20 (+9.1); R6
    fired on 11-13, 11-15, 11-16, 11-17, 11-20: 3 caught, 2 missed (11-16 guard 0.0 vs R6 +6.0; 11-17 -2.5 vs +5.7),
    0 false alarms. The 5 bp line was chosen on this same sample: only the forward record counts. Notes before any
    enforce mode (gate, nonblocking): (1) the boundary |gap| == bp is untested (a '>=' mutant survives); (2)
    'unreachable' mixes "Coinbase gave nothing" with "decision close missing": tally them apart; (3) the guard gap is
    exactly 0.0 on 11-12, 11-16, 11-18, 11-21, so Coinbase seems to track Yahoo's 1h close: the check catches a 1h
    close that is not final yet, but cannot see Yahoo's hourly-vs-daily basis behind the 11-16/11-17 R6 alerts; split
    misses by cause (compare with the final 1h 23:00 close too); (4) a book with the check on and coinbase_guard_pct 0
    would fetch inside _decide, outside any try, before exec_ts is set: refuse that combination first. The reviewers
    could not find '+20.6 bp' in the journal: it is the 11-19 flicker value 62,041.00 vs Coinbase 61,913.23, which
    never reached a decision, so the figure is right but is not a journal row.
    First live row 2026-11-23 06:04 (decision 11-22, a 1h rebuild): close 61,160.70 vs Coinbase 61,163.01 = -0.378 bp,
    would_decline [], unreachable [] (state/crypto/decisions.jsonl row 17).
    FIRST FLAG 2026-11-24 00:13:36 (decision 11-23, first try, 1h rebuild): close 61,424.91 vs Coinbase 61,189.97 =
    +38.4 bp, would_decline [BTC-USD] (row 18). At 00:13:37 the 1h 23:00 bar read 61,424.91 while the 5m 23:55 bar was
    null (final72.py), the same pattern as 11-20. Log mode: the decision stood (risk_off either way: 61,424.91 vs SMA
    72,233.15). The R6 audit of 11-23 at the next decision says whether this was a catch or a false alarm.
    11-22 settled daily 61,161.91 (read 2026-11-24 00:13:38); decided 61,160.70 = -0.2 bp (under R6).
    2026-11-24 06:04:44: the 11-23 1h 23:00 and 5m 23:55 bars now agree at 61,206.75 (daily row still null): the
    decided 61,424.91 is +35.6 bp off it, and the agreeing value is +2.7 bp off Coinbase 61,189.97 (at 01:08:33 the 1h
    bar read 61,274.46 with the 5m bar null). So the first flag looks like a true catch; the R6 audit against the
    settled daily close decides it.
    2026-11-25 00:13:18: 11-23 settled daily 61,210.98 (final72.py). Decided 61,424.91 = +34.9 bp off the settled
    close (above R6's 5 bp); Coinbase 61,189.97 = -3.4 bp off it. FIRST FLAG = TRUE CATCH: the check would have
    declined a close that was 35 bp wrong, and the Coinbase value was within 5 bp of the settled close. Tally of the
    live check so far: 2 rows, 1 flag, 1 true catch, 0 false alarms (one case, not proof). The code's own R6
    revised_close row for 11-23 is not written yet: the 11-24 decision is deferred (11-24 daily null at 00:13), and
    the audit runs at the next decision (backlog 71 (a): it is lost if the 11-24 row stays null past 24 h).
    2026-11-25 00:49:47: the code's R6 row confirms it: revised_close 11-23, decision_close 61,424.91 (yahoo_1h) vs
    history_close 61,210.98, gaps_bps -34.83, limit 5 (state/crypto/decisions.jsonl). The 11-24 decision (00:49:48,
    1h rebuild after the 1h 23:00 and 5m 23:55 bars agreed at 59,740.87 on two probes) logged close_xcheck 0.0 bp vs
    Coinbase 59,740.87, would_decline []. Tally: 3 rows, 1 flag, 1 true catch, 0 false alarms.
    2026-11-26 00:14:02: 11-24 settled daily 59,747.77 (final72.py); decided 59,740.87 = -1.15 bp (under R6), Coinbase
    59,740.87 = -1.15 bp: the unflagged row is confirmed. Tally: 3 rows, 1 flag (true catch), 0 false alarms, 2 clean
    rows confirmed by the settled close.
    2026-11-26 06:04:15: the 11-25 decision (1h rebuild, close 60,384.14) logged close_xcheck 0.104 bp vs Coinbase
    60,383.51, would_decline [], unreachable []. Its settled daily close is still null (final72.py 06:04:28); confirm at
    the next decision. Overnight the 1h 23:00 bar flapped: 9 probes showed 60,384.14 between 02:32 and 03:04 UTC, and
    the confirm probe 5 s later was null each time, so the two-probe rule ran no cycle. Tally: 4 rows, 1 flag (true
    catch), 0 false alarms, 2 clean rows confirmed, 1 awaiting its settled close.
    2026-11-27 00:13:52: 11-25 settled daily 60,378.20 (final72.py 00:14:03); decided 60,384.14 = +0.98 bp (under R6),
    Coinbase 60,383.51 = +0.88 bp: the unflagged row is confirmed clean. The 11-26 decision (1h rebuild at the first
    run, close 60,455.83; the 5m 23:55 bar was still null at 00:14:02) logged close_xcheck -6.569 bp vs Coinbase
    60,495.57, would_decline [BTC-USD]: the second flag. Book risk_off and in cash, so no trade effect. Judge it at the
    next decision against the settled 11-26 close. Tally: 5 rows, 2 flags (1 true catch, 1 awaiting), 0 false alarms,
    3 clean rows confirmed.
    2026-11-28 00:13:06: the second flag is a TRUE CATCH. Yahoo revised the 11-26 1h 23:00 bar to 60,495.57 and the
    settled daily close is 60,494.71 (final72.py). The decision used 60,455.83 = -6.43 bp (over R6's 5 bp); Coinbase
    60,495.57 = +0.14 bp. The code's own R6 revised_close row will come at the next decision. Tally: 5 rows, 2 flags,
    2 true catches, 0 false alarms, 3 clean rows confirmed. Both catches were first-run 1h rebuilds where the 5m 23:55
    bar was still null, so the hourly bar was provisional when the cycle read it.
    2026-11-28 17:30 UTC: STEP 2 SHIPPED (weekly review; merged 974b77c3 = 76278fd3, 0dfaa68a, f4c6e238, 1716834b), log
    mode only, no decision/order/alert change. (1) Every completed R6 audit, fired or not, appends one row to
    state/crypto/close_audits.jsonl (outside the hash chains) with decided vs settled close and a verdict: caught /
    false_alarm / miss / clean / no_check. (2) A decision on a bar rebuilt from 1h bars carries
    diag.close_xcheck.final_5m (Yahoo's 23:55 5m close, read at decision time after exec_ts is fixed). (3) unreachable is
    split into close_missing and coinbase_missing. (4) |gap| == bp is pinned as not declined. (5) log mode with the
    Coinbase guard off is refused (no fetch). (6) `python3 -m aitrader xcheck-tally --book crypto` prints the forward
    record; pre-audit-log dates use the R6 revised_close row when one exists, else "unaudited". First run on the real
    state: rows 6, flags 2, caught 2 (11-23, 11-26, both "r6 row"), false_alarm 0, miss 0, clean 0, unaudited 3
    (11-22, 11-24, 11-25: clean by the hand record above, final72.py), awaiting 1 (11-27). From tonight the code writes
    the clean rows too, and final72.py is no longer needed for the tally. Gates: wf_1816e500-97d (3 rounds; the 5m
    fetch first sat before exec_ts, then between pending.json and the decision row; both fixed) and wf_a4691259-9dc:
    quant-critic, live-path and test-adequacy PASS; 973 tests OK; no time-machine file (third ruling, no sweep).
    Notes before any enforce mode (gates, nonblocking): (a) verdicts are per decision, not per symbol (fine for the
    BTC-only profile; a two-coin book needs per-symbol matching); (b) a "miss" also counts a night when Coinbase gave
    nothing (coinbase_missing) - split it out before judging the check; (c) final_5m is read seconds to minutes after
    the 1h rebuild read, so a value there does not prove the 5m bar existed when the rebuild ran; (d) a failed
    close_audits write or a mode switch leaves the date "awaiting", then "unaudited"; (e) the decision row's logged_at
    is now read before an expired_unfilled row and its urgent alert (all modes, seconds resolution); (f) on rebuilt
    nights the urgent "stop could not fill" alert can wait up to ~66 s per symbol behind the 5m fetch (exec_ts and orders
    unaffected); (g) test gaps: mode key absent on the audit path (M07), 3-decimal rounding of gap_5m_bp (M20),
    first-vs-last audit row per date (M8); (h) 2026-12-15 crypto morning: final_5m is {close_5m: null, error:
    KeyError} on EVERY flagged night so far (11-30 +19.7 bp, 12-07 +71.4 bp, 12-14 +13.4 bp) and filled on every clean
    night since 11-28 (state/crypto/decisions.jsonl diag.close_xcheck). So the 5m probe tells nothing exactly on the
    nights that matter: the provisional 23:00 1h bar comes with no 23:55 5m bar yet. Before enforce, either catch the
    missing key as 'not final yet' (it is evidence, not an error) or drop the probe. Log-only, no trade effect.
    Tally at 12-15 06:05 (xcheck-tally): rows 17, flags 5, caught 4, false_alarm 0, miss 0, clean 9, unaudited 3,
    awaiting 1 (12-14: decided 45,763.90, Coinbase 45,702.56, the morning rebuild already reads 45,702.90).
    Bar for proposing enforce (written before the results): at least 20 decisions with an audit verdict and at least 4
    flags, no false alarm, misses split by cause (Coinbase missing / basis / not final), and a written rule for a
    decline that lasts past the fill time (a held position must never lose its exit to a decline: the 2026-11-13 loss).
    Then rule 4 and the owner's word.
    2026-11-29 01:52: FIRST CODE-WRITTEN AUDIT ROW (state/crypto/close_audits.jsonl): 11-27 decided 59,858.49 vs settled
    daily 59,866.37 = +1.32 bp, alert false, verdict clean. The 11-28 decision (01:52:10, after a confirmed poll; one
    flicker at 01:47:14 was null on the confirm probe) logged close_xcheck +0.022 bp vs Coinbase 59,315.85 and final_5m
    0.0 bp. xcheck-tally: rows 7, flags 2, caught 2, false_alarm 0, miss 0, clean 1, unaudited 3, awaiting 1.
    2026-11-30 06:04: second code-written audit row: 11-28 decided 59,315.98 vs settled daily 59,321.42 = +0.92 bp, alert
    false, verdict clean (the row also carries the decision-time xcheck: Coinbase +0.022 bp, final_5m 0.0 bp). The
    11-29 decision came only at the 06:04 morning cycle: the 1h 23:00 bar was null at 00:13 and 01:08 (two skips) and on
    all 232 background probes from 01:08:29 to 03:08:04 (the poll stopped at the 2 h background limit); it appeared
    between 03:08 and 06:04. Rebuilt close 59,938.79 vs Coinbase 59,938.80 = -0.002 bp, final_5m 0.0 bp, no decline.
    Yahoo's daily row for 11-29 was still null at 06:04, so its R6 audit waits for that row (item 71 (a): lost if the
    row stays null past the next decision). xcheck-tally: rows 8, flags 2, caught 2, false_alarm 0, miss 0, clean 2,
    unaudited 3, awaiting 1.
    2026-12-01 00:13: third code-written audit row: 11-29 decided 59,938.79 vs settled daily 59,959.48 = +3.45 bp, clean. The
    11-30 decision (00:13:31, first run, rebuilt from 24 1h bars, Yahoo daily null) logged a FLAG: Coinbase 59,539.50 vs rebuilt
    close 59,656.65 = +19.676 bp, would_decline BTC-USD (log mode; risk_off and in cash either way). 30 s later (00:14:01)
    the 1h 23:00 bar read 59,563.29, already revised toward Coinbase: the outcome (caught or false_alarm) comes with the next
    R6 audit. Note (h): `final_5m` wrote error KeyError because Yahoo had not yet published the 23:55 5m bar and answered with
    meta + indicators.quote [{}] and no timestamp; `close_5m` reads ['close'] before it checks for bars, so 'no bar yet' is
    recorded as an error instead of None. Log-only, no decision effect; fix with the next change to cycle.py (rule 4 gate).
    xcheck-tally: rows 9, flags 3, caught 2, false_alarm 0, miss 0, clean 3, unaudited 3, awaiting 1.
71. [crypto][follow-ups of 70] Non-blocking notes of the backlog 70 gate (quant-critic and live-path review,
    2026-11-13, commit d2e0c77e): (a) the R6 audit of a rebuilt close is lost when Yahoo's daily row stays null
    for more than 24 hours, because the next decision replaces pending.json first (log when a decision carrying
    hourly_rebuild is replaced before its close_audit exists); (b) DONE 2026-11-14 (7bbb1957): a declined rebuild prints a reason tag and a deciding run that ends in
    the skip writes a rebuild_declined row to skips.jsonl (note: the morning summary counts these rows as skipped
    runs; a live bar is tagged misaligned_stamp - a separate live_bar tag would read better); (c) with a two-coin profile the R6 tag "yahoo_1h" is set for the whole decision close
    even when only one coin was rebuilt - tag per symbol; (d) the in-run wait is BUILT but OFF (7bbb1957 + 99d51558): it
    needs market.rebuild_wait_seconds/rebuild_poll_seconds in books.crypto.market plus tests/test_books.py CRYPTO_MARKET
    and the pin test in test_crypto_rebuild_wait.py; do not switch it on before item 72 (on 2026-11-14 the bars the
    rerun accepted were complete but not final); a try in progress can overrun the budget by up to one try (about
    66 s per symbol on a hanging Yahoo) and the latency on a hanging Yahoo (up to about 66 s per symbol per
    run; the retry count would be the tunable); (e) when two daily rows are missing (D and D-1) only D is rebuilt
    and the decision runs on a history with a one-day hole; (f) expect a "סגירה מתוקנת" R6 alert after most rebuilt
    days (1h close vs daily close measured 1.93-140.28 USD, about 0.3-19 bp; the alert is at 5 bp); (g) new evidence
    2026-12-09: Yahoo leaves late hourly bars null well after the UTC day ends, and the decision waits for a later run.
    2026-12-06: the 23:00 bar was null from 00:13 to at least 01:08 UTC, and the decision came at 06:04 UTC. 2026-12-08:
    the 20:00-23:00 bars were null at 00:13 UTC on 12-09 (state/crypto/skips.jsonl, logs/2026-12-07-crypto-night.md,
    logs/2026-12-09-crypto-night.md). Two of the last three nights; a second source for the last day (Coinbase daily
    candle, already used by the cross-check) would close it. Rule 4 (crypto decision data path).
    2026-12-13 (third case): the 23:00 bar was null at 00:13 UTC on 12-14, so no 12-13 decision at the decide run
    (Coinbase close 47,568.40; logs/2026-12-14-crypto-night.md). The 12-12 daily row was also empty but its 24 hourly
    bars were complete. Three cases in eight nights.
    2026-12-15 (fourth case): the 12-15 hourly rebuild failed with null_value at 00:12 UTC on 12-16 (1 try), so no
    12-15 decision at the decide run; the 12-14 decision, made on full hourly bars, had a provisional 23:00 bar that
    Yahoo later revised to the Coinbase value (45,763.90 -> 45,702.90; backlog 70 h). Four cases in ten nights. Book in
    cash and risk_off (BTC 45.7K vs SMA 69.6K), so no money at stake; a later run retries.
    2026-12-16 (fifth case, second night in a row): the 12-16 hourly rebuild failed with null_value at 00:12 UTC on
    12-17, so no 12-16 decision at the decide run. Five cases in eleven nights (12-06, 12-08, 12-13, 12-15, 12-16): the
    decide run at 00:12 UTC now misses more often than not lately. Book in cash, risk_off; a later run retries.
    2026-12-18 (sixth case): the 12-18 hourly rebuild failed with null_value at 00:12 UTC on 12-19 (1 try). Six
    cases in thirteen nights (12-06, 12-08, 12-13, 12-15, 12-16, 12-18). The 12-17 decision, made on time, used a
    provisional 23:00 bar (45,052.45) that Yahoo later revised to the Coinbase value (44,771.14 vs 44,770.85): the
    close cross-check flagged it (+62.9bp). Book in cash, risk_off; a later run retries.
    2026-12-19 (seventh case, second night in a row): the 12-19 hourly rebuild failed with null_value at 00:12 UTC
    on 12-20 (1 try). Seven cases in fourteen nights (12-06, 12-08, 12-13, 12-15, 12-16, 12-18, 12-19). Book in
    cash, risk_off; the fill run retries.
    2026-12-21 (eighth case): the 12-21 hourly rebuild failed with null_value at 00:12 UTC on 12-22 (1 try). Eight
    cases in sixteen nights (12-06, 12-08, 12-13, 12-15, 12-16, 12-18, 12-19, 12-21). Book in cash, risk_off.
    2026-12-22 (ninth case, second night in a row): the 12-22 hourly rebuild failed with null_value at 00:12 UTC
    on 12-23 (1 try). Nine cases in seventeen nights (12-06, 12-08, 12-13, 12-15, 12-16, 12-18, 12-19, 12-21,
    12-22). Book in cash, risk_off. The fill run at 01:07 failed too; the 12-22 decision was made only at the
    06:03 morning run, from 24 hourly bars (daily row still null; close 47,971.75, Coinbase -1.0bp). The summary
    flagged it as urgent: '2 skipped runs in 24 h'.
    2026-12-24 (tenth case): the 12-24 hourly rebuild failed with null_value at 00:12 UTC on 12-25 (1 try, 0.1 s;
    the 12-23 night had decided on time). Ten cases in nineteen nights (12-06..12-24). Book in cash, risk_off, no
    entries waiting; the 01:07 fill run and the 06:03 morning run retry (logs/2026-12-25-crypto-night.md).
    2026-12-25 (eleventh case, open): Yahoo's BTC-USD daily row for 12-25 is null (12-26 row 49,789.77) and 3 of
    the 24 hourly bars of 12-25 are null, among them 22:00 and 23:00 (read-only check 01:10Z on 12-26). The 00:12 and
    01:07 runs both declined ('[cycle] backlog 71: no hourly rebuild of 2026-12-25 - BTC-USD null_value (1 tries,
    0.1 s)'); the line is on stdout, and the session's parse of the JSON had hidden it (an earlier note here called it
    missing; that was a reading error, corrected 06:05Z). The 06:03 morning run rebuilt the day from 24 hourly bars
    (close BTC-USD 49,860.25) and decided 2026-12-25 (risk_off, no targets). Eleven cases in twenty nights.
    2026-12-26 (twelfth case, third night in a row): '[cycle] backlog 71: no hourly rebuild of 2026-12-26 - BTC-USD
    null_value (1 tries, 0.1 s)' at 00:12 UTC on 12-27. Twelve cases in twenty-one nights. Book in cash, risk_off.
    The 01:07 run declined the same way; the 06:03 run rebuilt 12-26 (close BTC-USD 49,300.90) and decided it.
    2026-12-27: decided on time at 00:12 UTC on 12-28, from the hourly rebuild (close BTC-USD 49,159.79), so no case.
    2026-12-28 (thirteenth case): '[cycle] backlog 71: no hourly rebuild of 2026-12-28 - BTC-USD null_value (1 tries,
    0.1 s)' at 00:12 UTC on 12-29; no decision that run. Thirteen cases in twenty-three nights. Book in cash, risk_off.
    The 01:07 run declined the same way; the 06:03 run rebuilt 12-28 (close BTC-USD 48,964.55) and decided it. The
    same run flagged that the 12-27 decision's close (built from hourly bars) was revised by +15.7bp (threshold 5bp;
    backlog 70); the decision did not change (risk_off, no targets).
    2026-12-29 (fourteenth case, second night in a row): '[cycle] backlog 71: no hourly rebuild of 2026-12-29 -
    BTC-USD null_value (1 tries, 0.1 s)' at 00:12 UTC on 12-30; no decision that run. Fourteen cases in twenty-four
    nights. Book in cash, risk_off.
    The 01:07 run declined the same way; the 06:03 run rebuilt 12-29 (close BTC-USD 48,029.25) and decided it.
    2026-12-30: decided on time at 00:12 UTC on 12-31, from the hourly rebuild (close BTC-USD 49,749.52), so no case.
    The 06:03 run rebuilt 12-30 again from hourly bars, close 49,947.93 (+39.9bp vs the deciding read); no revised_close
    event (that check waits for the daily row, still empty). Decision unchanged: risk_off, no targets.
    2026-12-31 (fifteenth case): '[cycle] backlog 71: no hourly rebuild of 2026-12-31 - BTC-USD null_value (1 tries,
    0.1 s)' at 00:12 UTC on 2027-01-01; no decision that run. Fifteen cases in twenty-six nights. Book in cash, risk_off.
    The 01:07 run rebuilt 12-31 (close BTC-USD 49,315.76) and decided it (risk_off, no targets). The same run flagged
    that the 12-30 decision's close (built from hourly bars) was revised by +37.9bp (threshold 5bp; backlog 70); the
    decision did not change (risk_off, no targets).
    2027-01-01 (sixteenth case, second night in a row): '[cycle] backlog 71: no hourly rebuild of 2027-01-01 - BTC-USD
    null_value (1 tries, 0.1 s)' at 00:12 UTC on 2027-01-02; no decision that run. Sixteen cases in twenty-seven nights.
    Book in cash, risk_off.
    The 01:07 run declined the same way. The 06:03 run rebuilt the day from 24 hourly candles (close 47,322.06) and
    decided it (no targets, risk_off); the morning summary flagged '2 skipped runs in 24 h (last: null_value)'.
66. [news][rule 4] An engine whose lock call fails (not a held lock) runs unlocked and checks the stops, as before;
    the quant-critic (gate of 2026-11-11) recommends that such an engine opens no new position ("no_lock" in
    `_buys_blocked`), which removes a double-buy risk. A new check: log mode first, then rule 4 and the owner.
67. [news][owner] The R5d line says "ויש עסקאות ביומן" also for a book file that parses but is no book while the
    journal is empty (critic N8, review Ruling 18). Reword the line through the owner, or narrow the case.
73. [news][measurement][owner 2026-11-15] Score each headline a second time with the company name and ticker hidden,
    beside the normal score, and journal both (log only: the normal score alone still decides; no trade changes).
    After enough graded headlines, compare the two scores' forward returns. Why: an LLM recalls what it knows about a
    named company (arXiv 2504.14765, memorization) and attention to famous names drives LLM picks (NBER w35153).
    Source: research/2026-11-14-claude-portfolio.md, idea d. Gate: rule 4 (quant-critic, unit suite, a forward
    measurement written down with it). Cost: one more scorer call per headline. Owner's answer א of 2026-11-15:
    after the supervisor build.
74. [stocks][time-machine][owner 2026-11-15] A control book with no LLM: rank by news count, 12-1 momentum and size
    on point-in-time data, rebalance on the quant book's schedule, and compare it with the quant book and the news
    book. If the Claude layers cannot beat this control, they add nothing. Why: NBER w35153 finds LLM picks load on
    attention, momentum and size, with no significant abnormal return. Source: research/2026-11-14-claude-portfolio.md,
    idea b. Gate: rule 4 (time machine sweep before and after, quant-critic, unit suite; every variant counted for
    the Deflated Sharpe). Owner's answer א of 2026-11-15: after the supervisor build.

75. [supervisor][spec 13] An alert on dead headline feeds. A failed fetch returns an empty list, so a dead feed looks like
    "no news" (news_live.py). Basic law 2 says nothing fails silently. Not designed in the supervisor spec (section 13).
76. [supervisor][spec 13] An alert on repeated scorer failures. Today they are only written down.
77. [supervisor][spec 13] A standby parent that takes over with no model turn (extends item 39). It is the next step if
    the long-timeout proof of spec section 9 fails and the four daily handovers stay.
78. [supervisor][spec 13] A short lock inside `journal.append` for chained files, so two writers can never interleave a
    row.
79. [supervisor][spec 13] `slot-done` and `postmortem` lines in the three crypto prompts (item 39).
80. [supervisor][step 2 review minors, landed 2026-11-15] Known small gaps of the parent, none of which can lose money or
    skip a stop check:
    (a) An R2 sent at the parent's end says "killed and restarted" even when no restart followed (the kill tripped the
        parent, or a planned stop came first). Give R2 an end-of-parent form.
    (b) A handover whose mark pair spans more than mark_gap_max_seconds is booked from the earlier mark. Book it from
        the handover's sup_stop.
    (c) A machine pause of 160-180 s is not detected as a pause (the threshold is hang_seconds). With hang kill on, it
        gives one needless restart and an R2. Detect a pause from a smaller tick gap.
    (d) A kill between a SELL's journal row and the book's save can leave the book holding the name; the next engine
        sells again, so the journal gets two SELL rows for one position (the book's cash is right; realized P&L read
        from the journal is doubled). At start, on a SELL mismatch, let the book follow the journal, or tag the second
        sale.
    (e) A pause whose R4 was skipped for a pending first up gets no line if that up never comes (a trip, a halt or a
        planned stop first); R11 counts it at the close.
    (f) S2 has no once-per-conflict rule: a lasting git conflict repeats S2 from each slot in market hours.
    (g) R4c names the positions of the day's last up, not the book.
    (h) No "back" line after an urgent R3, R3c or R5c when the relaunch comes back within outage_report_seconds.
    (i) Drill e never produces a book mismatch, so its PASS is not coverage of check 4 and E1 (unit tests pin them).
    (j) `--status` prints engine.stop_age_s in wall-clock seconds (about 63,000 at 09:30 with a name held overnight); no
        prompt reads it.
    (k) supervise.MAX_AGE_S (30 days) is a literal: move it to a supervisor key with Task 22, the next change to
        config.json.


81. [report][accuracy] The market line of reports/YYYY-MM-DD.md can show a stale benchmark quote after the close:
    2026-11-18 close report said 'SPY 728.565, updated 15:52:53 UTC' while the close was 730.20 (Yahoo 1d,
    regularMarketTime 21:00 UTC; equity.jsonl bench_price 730.20). Display only: decisions and the baseline returns use
    the close. Basic law 2 (price age is tracked): find where market_status gets that quote and show its age or the close.
82. [stocks][risk][rule] The sector cap (`risk.max_sector_pct` 0.30) does not count a sector ETF with its sector:
    `universe` labels XLV 'SectorETF', so on 2026-11-19 the cap saw Health at 19.1% (TEVA 3.8, JNJ 3.9, ABBV 4.0,
    LLY 2.8, MRK 2.4, AMGN 2.2) while XLV added 9.9% more health exposure (~29% together; weights from
    reports/2026-11-19.md targets). That day's health sell-off stopped out XLV, TEVA and MRK together (fills
    2026-11-20 open: -425.10, -413.17, -241.08 of the -1,532.54 total; state/trades.jsonl; loss review of
    stocks:f854cc7b, 95900f0b, c03e84a5, f4b5248b, planned_loss). One day, one case: a rule change, not a defect, and the strategy freeze of
    2026-11-16 holds. Candidate for rule 4 when the freeze allows: map each sector ETF to its sector for the cap.
83. [desk][sizing] A desk 'Hold' on a new entry is documented as "shrink to 50%" (skills/trading-desk/SKILL.md step 5),
    but for a new name it can act as a veto: the halved target falls under the rebalance band
    (`risk.rebalance_band_pct` 0.02) and `broker.rebalance` skips any non-exit order with |target - current| < band
    (the `force` path covers only shrinks of held names). 2026-11-20 close: raw targets PG 2.36%, V 2.38%, COST 2.66%
    (state/pending.json targets_raw) were halved to 1.18%, 1.19%, 1.33% by three desk Holds, and none of them is in
    the orders for the 2026-11-23 open (preview_at_close: only the XLP 32 entry is a buy). Reduce-only, so allowed by
    hard rule 3, but the record says shrink while the effect is veto. Options for rule 4: let a desk shrink of a new
    entry bypass the band (like `force`), or document that Hold on a sub-2x-band entry vetoes it.
84. [crypto][defect, pre-existing, latent] Two gaps in the Coinbase guard path, found by the backlog 72 gate
    (live-path review and quant-critic, 2026-11-23, workflow wf_41efa60e-d60), not added by it:
    (a) data.coinbase_close (data.py:237-241) catches only RuntimeError/TypeError/ValueError/IndexError; a reply shaped
    like [{...}] raises KeyError at r[0] and an infinite timestamp raises OverflowError at int(r[0]); either escapes
    _coinbase_guard and aborts the crypto decision (checked by the reviewer with a stubbed KeyError: modes log and off
    fail the same way). (b) _coinbase_guard writes unrounded gaps (cycle.py:244); with a NaN decision close it would
    write NaN into the hash-chained decisions.jsonl (journal.py uses json.dumps with the default allow_nan). Neither
    seen live (a stale or absent close skips the run first). data.py is on the rule-4 list: the fix gets the crypto
    sweep before and after, the quant-critic and the unit suite.

86. [stocks][rule][after-freeze] Regime flip in one day, 2026-11-20 -> 2026-11-23: SPY closed under the 2% band under
    its 200-day average on 11-20 (689.81; regime risk_off+defensive), the 11-23 open filled the risk_off trims (UNP,
    CVX, PM, KO, XOM -675.60 realized, AAPL +16.03; loss review planned_loss, regime_trim), SPY rose +4.71% that day
    (722.29) and the 11-23 decision was risk_on+defensive again, so the 11-24 open bought back (KO 33 at 96.2881 after
    selling 38 at 94.5527: +1.84%; AAPL 6 at 348.2941 after 12 at 347.6061: +0.20%) (state/decisions.jsonl,
    state/trades.jsonl, state/equity.jsonl gross 0.54 -> 0.32 -> 0.45). The band is `risk.regime_band_mode` "offset";
    a "hysteresis" mode exists in strategy.regime_series. One live case, not proof, and the parameters are frozen
    (2026-11-16): evidence only, for rule 4 when the freeze allows. No new look at the history to tune it.
    - Second live case (weekly review 2026-12-19): the 12-11 decision went risk_off+defensive (SPY close 705.29), the
      12-14 open filled 3 stops and 9 trims, gross 0.7043 -> 0.2688, and 7 more ATR stops filled 12-15 to 12-17 (gross
      0.0696 on 12-17). The 12-17 decision went back to risk_on (SPY 719.05, +1.95% from 12-11) and the 12-18 open
      bought ~$30.19K (gross 0.3859). Names sold and bought back: V 8 sold at 429.2953, 9 bought at 425.6928; PG 21 at
      174.6376, 31 at 172.2661; AMGN 5 at 473.9129, 10 at 475.9478 (state/trades.jsonl), so the round trip itself cost
      little. The cost is the exposure: the week was -0.20% for the book (96,197.56 -> 96,005.87) against SPY +3.13%
      (705.29 -> 727.39) and equal-weight +2.43% (state/equity.jsonl, .cache/*_10y.csv). Two cases in four weeks, still
      not proof (one flip four days apart, one in one day), and the freeze holds.

87. [research][new source][owner 2026-11-29: "what is this?" about a TikTok on Kronos] Kronos, an open-source
    foundation model for OHLCV candles (github.com/shiyu-coder/Kronos, MIT licence; arXiv 2508.02739, accepted at
    AAAI 2026; pretrained on data from over 45 exchanges; open sizes mini 4.1M, small 24.7M and base 102.3M
    parameters, so small runs on a CPU). Candidate as a LOG-ONLY forecast source, forward only: its pretraining data
    covers the history our time machine replays, so any backtest on it is look-ahead by construction (hard rule 7's
    reasoning). If taken: daily next-day and 5-day direction forecasts for the stock universe and BTC, journaled
    before the open, graded like the quant source (hit rate, IC, against the existing signals), at least 40 distinct
    dates before any reading; no trade, weight or rule changes (the freeze of 2026-11-16 holds). Behind item 3 (the
    insider book) in priority. Claims in the paper are forecasting metrics, not trading profit after costs.

88. [alerts][observability][defect, small] `notify.send` drops the reason a channel failed when the HTTP reply is
    not ok: only an exception is printed, a 4xx/5xx reply leaves no trace. First seen 2026-11-30 06:04 UTC: the crypto
    morning summary `summary --book crypto --send` exited 3 with `"channels": []` although AITRADER_NTFY_TOPIC was set
    (15 characters) and https://ntfy.sh/v1/health answered 200 `{"healthy":true}` at 06:05. The status code is unknown;
    a 429 (ntfy.sh's per-IP quota for anonymous publishers, behind a shared egress) is a guess, not a measurement. The
    summary went out by PushNotification instead (step 3 of the slot). Fix: print the channel and `r.status_code`
    (never the topic or the body) on a non-ok reply, and count failures per channel for the supervisor (basic law 2:
    nothing fails silently). Touches `aitrader/notify.py` only, not on the rule 4 list: quant-critic + unit suite.
    Watch: if the morning summary exits 3 again, the next fix is the channel itself, not the logging.
    2026-12-01 06:05: SECOND morning in a row: `summary --book crypto --send` exit 3, `"channels": []`, topic set (15
    characters), ntfy health 200. A probe POST of an empty JSON body to https://ntfy.sh/ got ntfy's own 400 'topic invalid'
    (06:06), so POSTs reach ntfy and the proxy is not the block; the real publish fails at ntfy for a reason the code drops
    (a 429 quota on the shared egress IP or a topic-level refusal are both possible, neither measured). Summary sent by
    PushNotification again. Moved to the top of the order: the morning summaries and any engine alert that goes only
    through ntfy reach Nimrod only via the session's relays while this lasts. Step 1 (log channel + status code, count
    failures) first, then the channel decision (an ntfy account token through request_credential, or Telegram) is his.
    STEP 1 SHIPPED 2026-12-01 (merge 877fa3a5): on a non-ok reply `notify.send` prints '[notify] <channel> failed: HTTP <status>'
    plus ntfy's numeric code and error text (Telegram: description), non-printables stripped, secrets blanked, clipped to
    120 characters; tests/test_notify_failure_reason.py (11 tests); quant-critic (no rule 4 file touched), privacy and
    test-adequacy PASS; 984 tests OK. Not yet counted per channel for the supervisor. The running news engine loads it at
    its next start; `summary --send` uses it from the next morning. Next: read the printed status on the next failure,
    then the channel decision with Nimrod.
    2026-12-01 21:36 UTC: FIRST READING with step 1 in place (close cycle): '[notify] ntfy failed: HTTP 429 code 42908 - limit
    reached: daily message quota reached; increase your limits with a paid plan'. So the cause is measured: ntfy.sh's daily
    message quota for this (shared, anonymous) sender is used up; the uptime report counts ntfy_failed 0 because the engine
    had nothing to send. Question sent to Nimrod by push (21:37 UTC): (a) a free Telegram bot, token through the secure form
    (recommended), (b) a paid ntfy plan, (c) PushNotification only. Waiting for his answer; no account is created by Claude.
    2026-12-02 06:05 UTC: the crypto morning `summary --send` delivered through ntfy (exit 0). The daily quota had reset
    overnight, which fits code 42908 (a daily limit, not a ban). The quota can still run out again later in the day, so the
    question to Nimrod stays open.
    2026-12-02 14:53 UTC: the open cycle hit the quota again ('[notify] ntfy failed: HTTP 429 code 42908'), less than 9
    hours after the morning delivery. The shared anonymous quota runs out during the trading day, so the stock-book alerts
    are the ones lost. The question to Nimrod stays open.
    2026-12-26 06:03 UTC: the crypto morning cycle's own alert got '[notify] ntfy failed: HTTP 429 code 42908 - daily
    message quota reached', and the `summary --send` a few seconds later was accepted by ntfy (exit 2, channels ntfy).
    So the refusal is not steady even within a minute; the lost alert was the informational 'rebuilt 12-25 from 24
    hourly bars' line (logs/2026-12-26-crypto-night.md). The question to Nimrod stays open.
    2026-12-27 06:03 UTC: this time the morning `summary --send` itself was refused (exit 3, '[notify] ntfy failed: HTTP
    429 code 42908 - daily message quota reached'); sent by PushNotification per step 3 at 06:04 UTC. Three readings of
    the quota at the morning slot in 4 weeks (12-01, 12-26, 12-27). The question to Nimrod stays open.
    2026-12-28 06:03 UTC: the morning summary refused again (exit 3, same 429 code 42908), second morning in a row;
    sent by PushNotification at 06:04 UTC. The quota no longer resets in time for the morning slot. The question to
    Nimrod stays open.
    2026-12-29 06:03 UTC: refused a third morning in a row (exit 3, same 429 code 42908); sent by PushNotification
    at 06:04 UTC. The question to Nimrod stays open.
    2026-12-29 ~17:10 UTC: NIMROD ANSWERED א (Telegram bot). No code change is needed: notify.send already posts to
    Telegram when AITRADER_TELEGRAM_TOKEN and AITRADER_TELEGRAM_CHAT are set (config.json alerts), and api.telegram.org
    is reachable from the container (a dummy token got Telegram's own 401 at 17:12 UTC). A network secret cannot carry
    the token (Telegram puts it in the URL path; the proxy injects headers only), so Nimrod creates the bot himself
    (@BotFather) and adds both values as environment variables in the environment's settings; a new container picks
    them up. Claude creates no account and never sees the token in chat. Next: first Telegram delivery, then compare
    channels for two weeks before ntfy is retired.
    2026-12-30 06:03 UTC: the morning summary refused a fourth morning in a row (exit 3, 429 code 42908); sent by
    PushNotification at 06:04 UTC. The Telegram variables are not set in this container yet (checked 06:03 UTC).
    2026-12-30 OWNER DECISION (Nimrod, chat, answer ב to 'מה לעצור?' after he wrote 'תפסיק לעבוד'): quiet mode. The bot
    keeps running every slot as before (paper money). The session stops repeating the Telegram question, starts no new
    improvement work until he asks, and sends only the mandatory alerts (fills, stops, losses, regime/drawdown change, a
    failure that stops the bot). The Telegram setup stays open on his side; when the two variables appear, the next slot
    tests one delivery and says so once.

91. [stocks][small, from the 89 gates] Two leftovers of the dividend path, none hit live yet ((a), a non-finite amount
    reaching cash, is done: merge 5ea1940b, 2026-12-06):
    (b) `ca_divs` is keyed by ex-date, so a feed that moves an already-paid dividend's date pays it again and scales the
        peak again (reproduced with a one-day shift); treat the same amount within a few days of a paid one as the same
        dividend, and log it;
    (c) an old-window dividend that the feed had not listed yet when a position moved to the new format (UNP: no Q4
        dividend listed as of 2026-12-02, expected about 11-30) can never have been paid by the old code, so it could be
        paid instead of only repairing the peak.
92. [stocks][owner decision] Missed dividend cash since go-live (2026-11-09): the old code never credited a single
    dividend in either book, 0 of 17 position-dividends (diagnosis of 89, from cash deltas in git history).
    - Main 133.16: AAPL 4.05, LLY 2.60, XOM 21.67, COP 14.65, CVX 40.05, AMGN 9.45, JNJ 14.07, KO 26.63.
    - Shadow 183.47: AAPL 4.05, LLY 2.60, XOM 21.67, COP 29.30, CVX 30.71, AMGN 9.45, JNJ 14.07, COST 45.00, KO 26.63.
    - The 89 fix pays no cash for ex-dates inside the old mark (paying twice is worse than the known miss).
    - A one-off credit needs Nimrod's answer (question sent 2026-12-02). Until then both books' returns understate
      by these amounts: about 0.13% main, 0.18% shadow.
94. DONE 2026-12-23 23:18 UTC: the outside watcher runs as a fresh-session scheduled task, 7 checks a day outside quiet
    hours, reading the trader's committed write times through raw.githubusercontent.com (state/outside_watcher.md).
    First real check: ok. [ops][defect, Law 2 point 4; owner decision] The trader session itself died (worker restart loop) from about
    2026-12-02 17:30 UTC to 2026-12-06 06:04 UTC and nothing told the owner: no slot ran, and the news supervisor and
    every alert live inside the same container, so they died with it. Missed: stock decisions on the 12-02 and 12-03
    closes (checked after: no stop would have fired on 12-02, 12-03 or 12-04 closes), four crypto nights (book in cash,
    no exposure), the news engine from 12-02 14:17 ET (uptime 73.47% on 12-02, 0% on 12-03 and 12-04, exposed_s 0),
    the TTWO watch and the Saturday weekly review. Every watcher today is inside the thing it watches. An outside
    dead-man is needed: options are a separate scheduled task in a fresh session that reads the branch's last commit
    time and pushes when it is older than a slot gap, or an outside ping service (needs an account the owner opens
    himself). Question to the owner in the 2026-12-06 catch-up message.
    SECOND EVENT 2026-12-09 19:37 UTC to 2026-12-13 06:03 UTC (about 82.5 h): the session processed no turn; all 74
    scheduled firings report last_run SUCCEEDED (delivered) and reached the session together at 06:03 UTC 12-13
    (list_triggers, ReadNotifications). Missed: stock decisions on the 12-09 and 12-10 closes (checked after with
    `_decide` persist=False: 12-09 no orders; 12-10 was the risk_off rebalance, 11 trims that would have filled at the
    12-11 open; marked to the 12-11 close that delay cost about $167.69 paper; FINAL at the 12-14 open fills: $93.29; no stop
    breached on 12-09 or 12-10, CVX/COP/COST broke only on the 12-11 close), four crypto nights (12-09..12-11
    decisions all cash, no impact), the news engine all of 12-10 and 12-11 (uptime 0.00% both days, exposed_s 0,
    buys were on hold anyway), the TTWO watch 12-09..12-11 and the Saturday review. Nobody told the owner for 3.5
    days. Two events in 7 days: this is now a repeated defect. Option (a) of the 12-06 question (a scheduled task
    that starts a FRESH session each firing, reads the branch's last commit time and pushes the owner when it is
    older than the slot gap) does not depend on this session's worker, so it would have caught both. Creating it is
    an outward action: asked again 2026-12-13.
    LOSS REVIEW WAITING ON THIS ITEM (2026-12-14 close): the 9 losing sales of the 12-14 open (decision 2026-12-11,
    stocks:6ef5511b COST, c488d5e0 CVX, 8b0404c9 UNP, 27e7ab2e KO, fa88b46a XLP, 9f8e178e LIN, bb6a9efc AAPL,
    6a665a35 COP, e198e33d ABBV; -$1,164.16 paper) are one review. Draft verdict ops_defect (inside rules yes, data ok
    yes, the outage delayed the trims by $93.29), causes regime_trim, atr_stop_hit, engine_down. Not recorded: the
    protocol records an ops_defect only after its fix is pushed, and the fix is this item, which waits for the owner.
    OWNER'S ANSWER 2026-12-23 about 18:50 UTC (chat): "א" - option (a), the fresh-session scheduled watcher. Built the same
    day: design and stored prompt in state/outside_watcher.md; the prompt and its rule replayed on the branch
    history by a separate Opus reviewer (wf_2a50e777-7f6) before the task is created.
    2026-12-23 19:23 UTC: task created at 19:08, but both runs (19:08 drill, 19:19 scheduled) sent a false W0: a fresh
    session with no repository attached cannot reach GitHub. Task disabled. Waiting on the owner to attach the
    repository to the task (or the ntfy-heartbeat alternative). The 12-14 loss review stays unrecorded until the
    watcher passes a real check. Details: state/outside_watcher.md.
95. [stocks][small, from the 90 gates, 2026-12-06] Split corners in `apply_corporate_actions`, none hit live (no held
    name has a split after its entry; AAPL 2020-08-31 is the only one in a held name). The universe does list recent
    splits (`.cache/*_events.json`): NFLX 2025-11-17 10:1, NOW 2025-12-18 5:1, BKNG 2026-04-06 25:1, five sector ETFs
    2025-12-05 2:1, and SNEX 3:2 twice in 2026 (the shape of (a)). The feed also lists spin-off adjustments as
    fractional "splits" (HON 1.061 2025-10-30 and 0.9535 2026-06-29, CTVA 6.665 2026-10-01); check what the split code
    does with those before a held name gets one:
    (a) DONE 2026-12-13 (merge fbb19515 of 280309a9, see Done). REGRESSION of the 90 fix: two splits of one name inside one run window, where the first leaves a fractional share,
        count one share too many (7 shares, 3:2 then 3:1 in one call: 31, the old code 30), on time or late. The
        `ca_qty` records keep the fraction, so the second split takes the "count changed" path. Fix: `math.floor(before
        + 1e-9)` at the two count lines, plus a test. Rule 4 (broker.py).
    (b) Cash in lieu of the first of two late splits in one call is paid at `last_price`, already in the final basis
        (0.5 share at 23 instead of about 69). Under one share.
    (c) A feed that moves an applied split to another ex-date splits the position twice (40 at 100, 4:1: 640 shares
        instead of 160; the old code too when the move showed the next run). Fix idea: check the position's own price
        basis (avg_cost or peak vs the feed's entry bar) before applying, or treat a same-ratio split a few bars from an
        applied one the feed no longer lists as the same event.
    (d) Absurd but finite ratios pass `_usable`: 1e-320 on time makes cash inf, 1e308 raises OverflowError on every run
        while listed (old code too). A plausibility bound in `config.json`.
    (e) Pre-existing (same in the old code): a pending order that fills after an outage at an open dated before the
        ex-date, when the split is already listed, is split again (153 shares became 612 in the probe). Fix: a position
        created in a run that already lists the split records it in `ca_splits`.
    (c)+(e) DONE 2026-12-20 (merge f0d2b91e of c5c91b91, round 7; see Done and (h), 101). The rounds:
        - Round 1 (0bd386fe, branch trader/backlog-95ce): same-event rule (a same-ratio split within 10 calendar days
          of a recorded one is that split at a moved date) and born splits for outage fills. 1053 tests OK, live path
          identical, sweep identical to base (runs 2026-12-19-6dd6f37fe6d6 vs 2026-12-19-e2a4434e9a4f, scratch only).
          quant-critic HOLD: a position holding post-split shares from entry (entry on or after the ex-date, or exit
          and re-entry) was still split again when the feed moved the split past the entry (153 -> 612).
        - Round 2 (0c24c17d): anchors for splits at or before the entry, a raw-open guard for outage fills. 1063 tests
          OK, live path identical apart from an XLE anchor key, sweep identical (2026-12-19-fb84cd2621fd vs
          2026-12-19-f746de40b57e). quant-critic HOLD, a regression: a split the feed lists too early (on or before
          a purchase at the real pre-split price) and later corrects is applied zero times (forward 4:1: 38 shares,
          not 152; reverse 1:10: 400, not 40, $36,000 invented on a $10,000 book); base and round 1 get it right.
          Truth fuzz of the critic (3000 cases, seed 5): wrong cases base 1032, round 2 488; round 2 wrong where base
          is right 21.
        - Lesson so far: every rule that guesses "same split, moved" from dates and ratios alone has a mirror case it
          gets wrong; the feed's own closes are what tells a moved listing from a corrected one.
        - Round 3 (48750479, branch trader/backlog-95ce-r3): an unapplied anchor dated on or before the entry counts
          only while the feed's closes still show the split at it (`_shows_split`); `market.same_split_days: 10` in
          config.json, read with no fallback. 1066 tests OK, live path identical apart from the XLE anchor, sweep
          identical (2026-12-19-6ae12480fa9b vs 2026-12-19-32f6a50d4609). quant-critic HOLD: the same regression
          when the feed ADDS the real date and keeps the early one (a still-listed anchor skipped the closes test):
          forward 38 not 152, reverse 400 not 40. The fuzz never generated "add and keep"; the critic found it by
          reasoning, then a probe.
        - Round 4 (4c22e391, branch trader/backlog-95ce-r4): every unapplied anchor goes through one closes test that
          takes back out every ratio the feed lists between the two closes. 1072 tests OK, live path identical, sweep
          identical (2026-12-19-517600c4eb5d vs 2026-12-19-1d074269178a). Truth fuzz, 13 seeds x 3000 (critic):
          wrong cases base 13,535 -> r4 6,298 (extended K/D fuzz 19,103 -> 7,824); all 36 named scenarios within $3.
          quant-critic HOLD, one BLOCKING: the 95(e) raw-fill guard multiplies only the last split listed at a date
          (`ca_listed` is keyed by date), so two splits listed at one ex-date make a raw outage fill read as adjusted:
          80 shares instead of 8, +$36,000 on a $10,000 book (fuzz tf seed 53 #1754 +$50,632, base -$40). The
          critic's 3-line fix (`ca_pairs`, every listed ratio after the fill date) moves exactly those 2 of 78,000
          cases to right. Accepted ceilings (documented in the docstring): 29 money-adding cases are two genuine
          same-ratio splits inside the 10-day window, identical in the data the broker reads to one split listed
          twice and adjusted once; 16 are errors base makes first and survives only through its own double split.
        - Round 5: 50a7a69e (branch trader/backlog-95ce-r5, local), 1076 OK. The critic's `ca_pairs` fix plus a
          math-domain guard in `_shows_split`. Live path PASS; sweep identical to base (2026-12-19-3042ff8bb1c3 vs
          2026-12-19-a8ddc2a94139, not registered). On the builder's 13 seeds r4 -> r5 moves exactly tf53 #1754 and
          kd43 #469 to right. quant-critic HOLD (wf_2490ecc5-aa2), one BLOCKING found on 27 more seeds (40 in all,
          240,000 cases): `_shows_split` takes a real split of ANOTHER ratio, listed where a stale anchor sits, as the
          anchor's own split and skips it (tf seed 73 #1916 +$4,728, base -$23; standalone repro +$5,000 on $10,000;
          forward variant a false 50% drop, -$2,500, that can fire a false stop). In the code since round 4. The
          critic's verified 2-line fix counts the other listed ratios as an alternative explanation of the move;
          it changes exactly 2 of 240,000 cases, both to base's value. LOW: `_fill`'s raw-open guard can still raise
          a math domain error on absurd prices. Cumulative diff base..r5 kept in
          `research/2026-12-19-backlog-95ce-r5.patch` (the branches are local to this container).
        - Round 6: 458d2e10 (branch trader/backlog-95ce-r6, local), 1079 OK. Applies the round-5 fix and the `_fill`
          guard (0 math domain errors in 20,000 absurd inputs, r5 had 263). On the 40 old seeds r5 -> r6 changes
          exactly tf73 #1916 (to base, right) and kd11 #2130 (to base +$49,005: one anchor per date keeps the 2:1 of
          two ratios listed at 11-25; documented ceiling, key by date and ratio to fix). Live path PASS, sweep
          identical (2026-12-19-8e7f13369be3 vs 2026-12-19-3ac43b6c4bd4, not registered). quant-critic HOLD
          (wf_f5830ef5-ea4), one BLOCKING: the round-5 class is half closed. When the real split of another ratio at
          a stale anchor's date is listed at ANOTHER date, nothing in between explains the move and the anchor passes
          again (standalone repro +$5,000 on $10,000, forward a false 50% drop; base $0). Found by the critic's own
          mixed-ratio fuzz (24 seeds 1001-1024, 72,000 cases: base 30,048 wrong; r6 16,630 wrong, 1,166 of them
          where base is right, 413 inventing money; 14,584 right where base is wrong): mx1012 #2337 +$4,491,
          mx1015 #1451 +$4,564, mx1024 #1116 +$4,704 (new in r6); lost direction kd97 #554 -$3,517, kd163 #675
          -$2,750. The critic's fix (each other ratio listed at another date is one more explanation) moves only
          cases to right on 64 tf/kd seeds and 13 mx cases to right, but 4 mx cases from right to wrong, all where
          base is wrong too (mx1006 #672 +$2,496 vs base +$9,977), so it was marked not verified. MEDIUM, left for
          the next critic to accept or reject: the other split not listed at all when the anchor is matched (feed
          omits both its listing and its price adjustment then), +$5,051 to +$5,262 in its probe. Cumulative diff
          base..r6 kept in `research/2026-12-19-backlog-95ce-r6.patch`.
        - Round 7: c5c91b91 (the round-6 critic's fix exactly: each split of another ratio the feed lists at another
          date is one more explanation of the move). 1081 OK. quant-critic PASS, 0 blocking (wf_dd32e28b-3bc). Its
          fuzz: tf/kd 88 seeds each, mx 48, and two families of its own (lx 48: 2-4 splits close together, 0.9535 and
          1.061 beside large ratios, listings late, gone and back, or never; ly 24: lx with the feed right at the end).
          Wrong where base is right / invented among those / fixed: tf 769/165/49,729; kd 520/159/77,148; mx
          2,281/846/29,254; lx 2,081/973/20,088; ly 1,261/615/15,416. Every invented case is in an accepted class
          (A dominates: mx 698 of 846, lx 822 of 973); five large ones the classifier left open were traced in twin
          worlds to the wrong-date ceiling with base right only through a cancelling double split (B'). Rulings:
          the round-6 MEDIUM class is ACCEPTED as a ceiling (about 70 cases against 35,504 fixed in the families built
          to provoke it, never in real data: 40 split events in 10 years, closest pair in one name 28 days apart),
          but it can be large (ly3002 #1917 +$39,335 on $10,000, base +$47). The right-to-wrong cases are ACCEPTED:
          48 of 311 changed cases, 44 equal to base, 3 better, 1 worse (lx2001 #2687 +$49,227 vs base +$5,490,
          class W: a real 1:10 the feed never lists). Live path PASS (only the XLE anchor and the new broker
          attributes differ), sweep PASS and identical (2026-12-20-00cf542895a4 vs 2026-12-20-0658f8ac543d, scratch).
          Suite on the merged checkout: 1081 OK (384 s).
        - Lesson from seven rounds: each critic found the next failure class by searching where the last one did not
          (more seeds, a new generator). A round's gate is only as wide as its search. The anchor approach (reading
          one date's close move against a list of explanations) does not converge to zero; round 7's critic says it
          has reached diminishing returns. It is right on every single-split shape, the only shape seen in real
          data; the rest goes to the redesign (101).
    (g) Pre-existing, from the round-4 build: a split the feed lists AFTER its real ex-date, applied on time, pays cash
        in lieu at `last_price / ratio`, a price already post-split. For a reverse split that overpays by up to
        (1/ratio - 1) x the fraction's value (extended fuzz kd seed 7 #1892: +$7,771 on $10,000; base's double split
        happened to cancel it). Same family as (b). Fix idea: price the fraction from the feed's close on the bar
        before the ex-date. Never hit live (no held name has a split after entry). Rule 4 (broker.py).
    (f) A symbol with no closes in the feed keeps the late-split peak at old peak / ratio (looser stop until the next
        mark). Not reachable live for held names (ca_px comes from the universe panel); say so in the docstring.
    (h) Follow-ups of the (c)+(e) landing (round-7 critic and builder, non-blocking):
        - `far` in `_shows_split` has no time bound: every split the feed lists over its range is an explanation. On
          real data (40 split events moved -3..+5 days) real anchors still read as shown: r6 155/170, r7 145/170; the
          10 lost reads are all GE (2023-01-04 1.281 and 2024-04-02 1.253 read as each other), a moved spin-off split
          applied twice (+25-28% of the position), the same as base. Bounding `far` to same_split_days restores
          155/170 but adds 3 small losses in the fuzz (advisory diff in the session scratchpad, cr7). Decide in 101.
        - Docstrings: state the direction and size of the accepted MEDIUM class (reverse: up to 1/ratio of the
          position, ly3002 #1917 +$39,335) and of the 0.9535 reverse spin-off noise (up to about $640 per case, e.g.
          lx2012 #1509 +$636); today they say only "can be read either way".
        - mx1014 #2258 (+$5,158, base -$3, same in r5-r7): a 2:1 listed one day late meets an outage fill at the raw
          open; base cancels it by applying a 1:2 twice. Class B' in effect; the classifier misses this pattern
          (base's error cancelled to 0 before the two diverge). Same in lx/mx: teach the classifier this "B''".
        - Untested ratio pairs: a far ratio whose log sits near the anchor's (a 4:1 anchor beside a far 3:1, with a
          day move of about 13% or more) could turn a real anchor into a false "not shown". Not seen in any fuzz.
        - Round-2 ceiling still there: with no closes on both sides of an anchor (a held name outside the universe
          panel) an early listing corrected to the real date leaves pre-split shares unsplit (repro_b: reverse 400
          where 40 is true, +$36,000 on $10,000). Not reachable for panel names.
    Evidence: quant-critic and live-path verdicts of workflow wf_297a114a-ef6, probes in the session scratchpad.
96. [stocks][rule change, log mode first; from the 89 and 90 gates] Freeze a symbol on an overnight gap the size of a
    split when no split is listed. Covers what no corporate-action code can: a false stop decided on the ex-date close
    before the feed lists the split, and a late reverse split that lets a rebalance sell shares that do not exist (the
    probe invented about $34k of paper cash before the position was clamped to 0). Log mode first, through rule 4.
97. [stocks][observation, rule interplay; no change now] A desk Hold (size x0.5) on a small new entry can fall under
    `risk.rebalance_band_pct` (0.02) and then buys nothing, so the Hold acts as a veto. First case: BRK-B, decision
    2026-12-11 (risk_off rebalance), raw target 0.0259 -> 0.0129 after the shrink, no order (state/pending.json,
    logs/2026-12-11-close.md). It only reduces risk, so it is allowed under rule 3, but the desk record says Hold
    (graded as a half-size up call) while the book holds none, so the desk's graded calls and the book's exposure
    disagree. Options for a later rule-4 look: grade such a call as a veto, or apply the band to the raw target
    before the shrink. Count the cases first (`decisions.jsonl` overrides vs fills).

98. [stocks][small, pre-existing, from the 95(a) round-2 gate, 2026-12-13] The top-up of an already-paid dividend after
    a split mixes units: broker.py `(now - was) * dv['amount']` uses the current listing's amount, already restated by
    every split listed in this call, while `now` and `was` count shares in the basis of the split being applied. Wrong
    only when two splits of one name are listed in one call and a dividend dated between them was paid before either was
    listed. Example: 51 shares, 1:3 on 11-05, 1:2 on 11-09, $0.39 on 11-06: every version books -4.97 of dividend cash
    where +4.97 is right. It explains all remaining in-order failures of the critic's fuzz (10 at seed 11, 17 at seed 23;
    scratchpad critic_r2/harness/fuzz_all.py of 2026-12-13). Fix idea: scale the top-up by the product of the ratios of
    the splits still pending in this call with ex >= the dividend date, or do the top-ups once after the last split.
    Never hit live (no held name has a split). Rule 4 (broker.py).
99. [stocks][small, pre-existing, from the same gate] A split listed after a later-dated split of the same name was
    already applied (out-of-order listing) is wrong on every version (base about 40% of such fuzz cases; r2 changes
    which ones, not the total: seed 11 dividend error $46.39 base vs $46.51 r2). Needs two splits a few days apart with
    the earlier one listed later, implausible on the Yahoo feed. Fix idea: detect it (an unapplied split older than an
    applied one) and write a note for repair by hand rather than guess.

100. [stocks][data source][knowledge, log-only first] The earnings calendar has one source (Nasdaq public API,
    `data.earnings_on`). At the 2026-12-17 close (a rebalance day, regime flip to risk_on) all six days
    2026-12-16..21 came back None: the proxy connected, then api.nasdaq.com sent 0 bytes in 25 s (curl, HTTP/1.1 and
    HTTP/2 both). The day before it worked (state/earnings.json dated 2026-12-16). The code failed closed as written
    (`cycle._earnings_blackout` sets "*"), so 9 new stock candidates (CSCO, TMO, BRK-B, MRK, LMT, DIS, TEVA, JNJ, DE)
    were blocked and the money stays in cash; only ETFs and adds to held names went through. This only reduces risk,
    so it is not a defect. Cost: on a rebalance day one dead source removes every new stock entry for ~20 sessions.
    Fix idea: a second calendar (e.g. Yahoo quoteSummary calendarEvents per candidate) consulted only when Nasdaq
    fails, entered log-only first with its agreement rate vs Nasdaq, then through rule 4.
    Second day: the 2026-12-18 close also found the calendar unavailable (12-17..12-22). No rebalance that day, so
    nothing was blocked; the next rebalance is the one that would lose its stock entries.
    Third day: every `cycle --propose` run of the 95(c)+(e) gates on Saturday 2026-12-19 printed "[earnings] calendar
    unavailable ... new stock entries blocked this decision" (gate95ce_r3 and gate95ce_r4 logs, session scratchpad).
    Fourth day: the 2026-12-21 close (`cycle --propose` and `cycle`) found it unavailable for 12-20..12-25. No
    rebalance that day, so nothing was blocked (logs/2026-12-21-close.md).
    Fifth day: the 2026-12-22 close found it unavailable for 12-21..12-26; again no rebalance, nothing blocked.
    Sixth day: the 2026-12-23 close found it unavailable for 12-22..12-27; again no rebalance, nothing blocked.
    Seventh day, second rebalance to pay this cost (the first was 2026-12-17, paragraph above): the 2026-12-24 close
    was a rebalance (decision 2026-12-24, filled at the next open, Monday 2026-12-28; 12-25 is a holiday) and the calendar was unavailable for 12-23..12-28, so all 9 would-be new stock entries were blocked
    (BRK-B, CSCO, DE, DIS, LMT, MRK, TEVA, TMO, WMT; state/latest.json pending.earnings_blackout). The book stays in
    its 6 holdings at 40.4% target gross (latest.json pending.targets) until the next rebalance. Fail-closed as
    written, so no trade broke a rule. Diagnosis 21:35 UTC: from this container api.nasdaq.com accepts the
    connection and never answers (python requests ReadTimeout after 20 s; curl HTTP/2 exit 92, HTTP/1.1 no reply),
    with no [agent-proxy] refusal line, so the likely cause is the site's bot shield on cloud IPs, not our headers.
    Headers will not fix it; the second-source idea above is the way. Priority raised: next improvement in work.
    Eighth day: the 2026-12-28 close (`cycle --propose` and `cycle`) found it unavailable for 12-27..2027-01-01.
    No rebalance that day, so nothing was blocked (logs/2026-12-28-close.md).
    2026-12-29 research (workflow wf_3c5a8cca-f9e: 3 Opus probes from this container + 1 adversarial check). Usable:
    the Yahoo per-day calendar page finance.yahoo.com/calendar/earnings?day=YYYY-MM-DD&offset=N&size=100 (HTTP 200,
    ~1.4 MB, no crumb or account; rows in an embedded v1/finance/visualization JSON block; <=100 rows per page, offset
    pages verified; BMO/AMC field; includes estimated dates). Its confirmed flag is unreliable (CSCO flagged confirmed with
    no Cisco notice; DE Feb 11 vs Feb 18 elsewhere). Rejected: Yahoo quoteSummary/quote/crumb (429), the ws
    calendar-events JSON (drops estimated dates, so it would wrongly allow entries), v8 chart (no earnings data),
    stockanalysis.com (Terms ban bots), Zacks quote feed (no timing, stale confirmed flag), Quiver (no earnings data),
    Alpha Vantage (demo key only; a real key needs an account). Licence: Yahoo ToS 2(d) restricts automated collection,
    the same posture as the bot's Yahoo prices; not cleared. Company-checked 2026-12-29: WMT 2027-02-18 BMO, MRK
    2027-02-02. Build started (claim 17:43 UTC): log-only, it changes no trade; Nasdaq-down days still fail closed.
    LOG-ONLY STEP SHIPPED 2026-12-29 18:50 UTC (merge 27d587a9): aitrader/earnings_alt.py reads the Yahoo per-day page
    beside Nasdaq for each decision whose calendar is read (not cached) and writes one line per decision date to
    state/earnings_alt.jsonl (per-day nasdaq/alt status, universe hits from each, agreement lists, alt_covers_unknown,
    alt_would_blackout). A day not read whole is None (short page, other page size, max_pages hit, other day served,
    shape surprise); the blackout and earnings.json are byte-identical with it on or off. Live: 161 rows for 2027-01-28
    (TMO present) in 1.6 s; a quiet window 4.8 s, an earnings-season window 7.0 s. Gates: quant-critic PASS twice,
    reviewer HOLD then PASS. Open notes from the gates (not blocking, for the later rule-4 review): no total time limit
    on the alt read (worst case ~120 s if Yahoo hangs); the line is written by the --propose run, so its Nasdaq side is
    the propose run's; max_pages 3 caps a day at 300 rows (peak days may log None); the request uses a full browser
    User-Agent while data.py names the bot - the licence write-up must say so; Yahoo ToS 2(d) not cleared. Promotion
    (letting it lift the '*' blackout) is a risk-INCREASING rule change: rule 4, Nimrod's approval, and a ground-truth
    check against actual report dates, not only agreement with Nasdaq. Records logged after a decision's fill cutoff
    are left out of that analysis.
    Ninth day, and the first live record of the second calendar: the 2026-12-29 close found Nasdaq unavailable for
    12-28..2027-01-02 (no rebalance, nothing blocked); state/earnings_alt.jsonl got one line for ds 2026-12-29 (the
    --propose run; the deciding run skipped by the one-line rule): Yahoo answered all 6 days (rows 0/22/6/2/1/0),
    alt_covers_unknown true, alt_would_blackout {} (no universe name reports in the window), 4.1 s.
    Tenth day (2026-12-30 close): Nasdaq unavailable for 12-29..2027-01-03 (no rebalance, nothing blocked). The second
    calendar's line for ds 2026-12-30: all 6 days read whole (rows 2/14/4/1/0/0), alt_covers_unknown true,
    alt_would_blackout {}, 4.1 s. Data-quality note for the forward record: Yahoo's count for the same day moved between
    the two reads - 2026-12-29 went 22 -> 2 rows, 2026-12-30 went 6 -> 14, 2026-12-31 went 2 -> 4 (ds 2026-12-29 vs
    2026-12-30 lines of state/earnings_alt.jsonl). A day read 'whole' is whole only for that moment's listing; any later
    use of this source to lift a blackout must take the union over several reads, not one read. Log-only, no trade changed.
    Eleventh day (2026-12-31 close): Nasdaq unavailable for 12-30..2027-01-04 (no rebalance, nothing blocked). Second
    calendar, ds 2026-12-31: all 6 days read whole (rows 0/16/1/0/0/5), alt_covers_unknown true, alt_would_blackout {},
    3.9 s. The count moved again for days already read: 2026-12-30 went 6 -> 14 -> 0 over three reads, 2026-12-31 went
    2 -> 4 -> 16. A day that has passed can drop to 0 rows, so a past day's listing is not evidence either way.
101. [stocks][design, rule 4; from the 95(c)+(e) round-7 critic, 2026-12-20] Replace the anchor inference with
    located split dates. Today `_shows_split` guesses from one date's close move whether a stale listing was a real
    split, and seven rounds showed it cannot converge (95). The critic's design: (1) a split is an event (ratio,
    located real date): scan the feed's de-adjusted closes within +-same_split_days of every listed date of that ratio
    for the one day whose move is within a tolerance of log(ratio) (the tolerance in config.json, e.g.
    market.split_locate_tol), skipping days other listings already explain, and compare that date with the dated
    fills (extend ca_qty with each fill's date and price basis); this also covers 95(e) and the wrong-date ceiling.
    (2) When the date cannot be located (no candidate day or two; spin-off sized ratios inside about two daily sigmas;
    no closes; another unlisted jump could explain it), do not guess: keep the count, write a note, alert, and block
    new buys and adds in that name until a hand repair. Blocking only reduces risk (rule 3). (3) Key ca_splits and
    ca_split_ratio by (date, ratio), which lifts the one-split-per-date ceiling (repro_sameday +$36,000). (4) Optional:
    a second source of split dates as a tie-breaker. Cheaper interim steps measured by the critic: bound `far` to
    same_split_days (95(h)); or require |g - log r| <= tau, which kills the 16 MEDIUM rows of its probe but reads a
    real split with a large day move as not shown (as base does). Related: 96 (freeze on a split-sized gap). Not
    urgent: no held name has a split after its entry. Spec first (superpowers:brainstorming), then rule 4.

103. [tests][small] tests/test_news_inputs.py:162 (MoveToday.test_live_price_returns_the_price_and_the_percent_move)
    reads the real clock (datetime.now(NY), line 155) and fails on a weekend or holiday: '(730.17, None) !=
    (730.17, 5.82)' on Saturday 2026-12-26, on d574b9ab and on d0f9a8fe alike (quant-critic gate of 102 h1). Fix: freeze
    the clock in that test to a weekday in market hours. A red suite on weekends hides real failures.
    DONE 2026-12-29 (merge 27d587a9, commit a334e1ae): the clock is pinned inside that test only; news_live.py
    untouched. The old body fails after any exchange holiday, not on weekends in general (the fixture skips weekends
    only); the pinned test passes on every clock tried (12-26, 12-27, 12-29, 01-02, Sunday 23:59).

## Done
- 2026-12-20: backlog 95(c)+(e) done (merge f0d2b91e of c5c91b91; weekly review of 2026-12-19, round 7). A split the feed
  moves to another ex-date is applied once (same-event rule within market.same_split_days = 10 calendar days, read from
  config.json), a position that holds post-split shares from entry is not split again (anchors read from the feed's
  closes), and a pending order filled after an outage at an open dated before an already-listed split records it as
  applied (the raw-open guard multiplies every ratio listed after the fill date). Rounds 1-6 were held by quant-critic
  (0bd386fe, 0c24c17d, 48750479, 4c22e391, 50a7a69e, 458d2e10), each on a new failure class; round 7 passed all gates:
  quant-critic PASS (0 blocking; 888,000 fuzz cases in five families; rulings and numbers in 95), live path PASS,
  sweep identical (scratch 2026-12-20-00cf542895a4 vs 2026-12-20-0658f8ac543d), suite 1081 OK on the worktree and on the
  merged checkout. Named scenarios: base off by -$4,278 to +$72,005 on 22 of 36, r7 right on all 36. Accepted ceilings and
  follow-ups: 95(h); redesign: 101. Diffs of the held rounds: research/2026-12-19-backlog-95ce-r5.patch, -r6.patch.
  Registered after-row 2026-12-20-c801cf148601 (f0d2b91e): base sharpe_med 0.371, DSR 0.501 at N=179, as in scratch.
- 2026-12-13: backlog 95(a) done (merge fbb19515 of 280309a9 on 077c3573; weekly review of 2026-12-12, run late). Two splits
  of one name in one call where the first leaves a fraction no longer count one share too many (7 shares, 3:2 then 3:1:
  30, was 31; a 5-share fill between them: 45, was 46). ca_qty records dated before a split's ex-date keep the exact
  fractional entitlement (pre-ex dividends stay exact), records on or after it are whole, and a [ex, whole] record is
  inserted when none is dated ex. Round 1 (bbcb0815, floor every record) got a quant-critic HOLD: it under-paid a
  dividend dated before a fractional split by up to one share's dividend; round 2 fixed it. Gates on 280309a9:
  quant-critic PASS (incl. a differential fuzz of 9,547 scenarios: never worse than base or r1 on in-order listings),
  live-path PASS (run_cycle propose on a copy of the live state: both books identical to base), sweep PASS (scratch
  runs 2026-12-13-3b1c4081f0d5 base vs 2026-12-13-e92322518e9d r2: identical, 0 differences; the backtest never calls
  apply_corporate_actions), unit suite 1038 OK in the worktree and again on the merged checkout. 7 new tests in
  tests/test_ca_split_floor.py. Live impact today: none (no held name has a split). Follow-ups: 98, 99. Registered after-row
  2026-12-13-0e877f3bcefb (fbb19515): base sharpe_med 0.370, DSR 0.549 at N=164, the same numbers as the scratch base run.
- 2026-12-06: backlog 90, 91(a) and 93 done (merge 5ea1940b of a15dee1b on c4f44374). 90: splits are tracked one by one per
  position (`ca_splits`, `ca_split_since`), so a split the feed lists after its ex-date run is applied once, with the real
  share count after fills in the window; positions saved by the old code treat every split up to their date mark as
  applied (cannot double-split; replay on both live books identical to the old code apart from the two new keys). 91(a):
  a split ratio or dividend amount that is not a finite positive number is skipped with a note, not recorded as done, so
  cash never becomes NaN and a corrected listing applies once. 93: `mark` accrues the cash yield for every panel bar since
  `last_mark` (outage replay 12-01 -> 12-04: +12.63 vs +4.21 before); the backtest marks with periods=1 and is
  bit-identical. Not restored: the yield lost on 12-02 and 12-03 (about $8.42 main, $6.19 shadow), paper money. Gates:
  quant-critic PASS, live-path PASS, suite 1031 OK; sweep identical on the same panel (BUILD_CLAIMS.md Done entry).
- 2026-12-02: backlog 89 done (loss review stocks:97239ae27d38d435, verdict bad_data; merged 637f20a1): dividends are now tracked one by one
  (`ca_divs`, `ca_qty`, `ca_div_since`), so a dividend the feed lists after its ex-date run is applied once (cash for the
  shares held at the close before the ex-date, peak = min(old, max(old x factor, closes since the ex-date through last_mark)));
  positions saved by the old code get no second cash, and an unscaled peak is lowered to the backtest's peak
  max(entry open, closes since entry). Gates: 16 new tests, suite 1000 OK, sweep before/after identical, quant-critic PASS,
  live-path PASS (3000-path property test vs the backtest's peak: 0 mismatches, parent code fails 2047). Owner's answer א:
  one-off KO peak correction 8ed998f9. Diagnosis: the backlog 85 peak scaling never fired live (same date mark).
  Original item text:
  89. [stocks][defect][loss review stocks:97239ae27d38d435, 2026-12-02] A cash dividend that the feed lists late is
      skipped for good, so its peak_close scaling (backlog 85) and its cash never happen. Evidence:
      - JNJ ex-date 2026-11-24, 1.34/sh (`corporate_actions('JNJ')`).
      - At the 11-24 open (commit 1acd3d60) JNJ `ca_applied_through` became 2026-11-24, but peak_close stayed 285.75 and
        no cash was added (`state/portfolio.json` history 11-23..11-27).
      - Hypothesis: the events cache did not list the dividend yet when that run applied corporate actions, and
        `apply_corporate_actions` sets `ca_applied_through = max(since, upto)` anyway, then breaks on
        `dv['date'] <= since` forever after.
      - Effect: on 2026-12-01 the stop used 285.75 - 3 x 6.189 = 267.18 > close 265.81 and sold JNJ at the 12-02 open
        (-155.09). With the scaled peak 284.33 the stop is 265.76 < 265.81: no stop.
      - Also lost: 14.07 net cash in the main book (and the shadow's share).
      Fix through rule 4 (broker.py is on the time-machine list: sweep before and after). Audit every held and past
      position, main and shadow, for other skipped ex-dates. The one-off correction of state needs Nimrod's answer.
      2026-12-02 15:02 UTC: Nimrod answered א to the KO question: one-off KO peak_close correction in both books,
      99.48 -> 98.9304 (factor 95.41 / (95.41 + 0.53)); stop now ~93.66. Missed dividend cash: not corrected yet.
- 2026-11-28: backlog 72 step 2 shipped, log mode only (weekly review; merged 974b77c3): the forward record of the Coinbase close
  cross-check is kept by the code (close_audits.jsonl, `xcheck-tally --book crypto`); item 72 stays open for the enforce decision.
- 2026-11-24: backlog 85 done (loss review stocks:09c0dbc4, verdict bad_data): the live trailing-stop peak is now scaled on each cash-dividend ex-date by the feed's own factor (broker.apply_corporate_actions, merged 72968ef9 from c74ff3c8 + 623dee70; 952 tests OK; registered sweep identical before/after; quant-critic, live-path and re-review PASS). Owner's answer א (2026-11-24): one-off peak_close correction in portfolio.json and shadow_portfolio.json (CVX 219.89 -> 218.08, AMGN 468.11 -> 465.42, COP 142.28 -> 141.35; commit 48452a39). XOM was kept by the ranking without the defect (rank 24 of the keep limit 30). Leftover nonblocking: the shadow-book call has no test; a non-finite dividend amount could reach cash; a stale events file still advances ca_applied_through.
- 2026-11-14: backlog 23 done (weekly review): the paired sweep re-run on code 3d5b1109 (run 2026-11-14-59a459da5016,
  state/trial_runs/): base Sharpe median 0.418 (registered 2026-11-09: 0.402), CAGR 7.40% (7.23%), maxDD -11.52%
  (-11.52%); the change is the five new trading days at the end of the history, the stock book is unchanged by the
  crypto build (the golden tests agree). DSR 0.559 (N=74); P(Sharpe > SPY) 0.195. Placebo not re-run (first
  Saturday of December). Original item: [measurement] No stock sweep or placebo run is registered after the crypto-build changes to strategy.py,
      backtest.py and learn.py (the golden tests show the stock book byte-identical): re-run the paired sweep at the
      weekly review so the evidence matches the code.
- 2026-11-13: backlog 70 fixed (d2e0c77e, quant-critic PASS + live-path review PASS, 696 tests): on the UTC
  daily calendar a daily row that Yahoo returns all-null is rebuilt from Yahoo's 24 complete 1h bars of the same
  day (all coins or none, never overwriting a daily value, logged in decisions/pending, R6 tagged yahoo_1h); any
  other case keeps the backlog 68 skip. Follow-ups: item 71. Original item:
  70. [crypto][defect-timing] Yahoo's daily row for the day that just closed has close null at 00:12 UTC, two nights
      running (2026-11-12 for bar 11-11, backlog 68; 2026-11-13 for bar 11-12: the chart call at 00:14 UTC returned the
      11-12 timestamp with close None, which `_bars_from_chart` drops). Since the backlog 68 fix the 00:12 decide slot
      then makes no decision, and the decision waits for a later run. On 2026-11-13 this delayed a rule exit: with the
      Coinbase close of 11-12 (71,369.90) BTC was -2.34% under its 200-day average (73,081.1), below the 2% hysteresis
      band (71,619.5) -> risk_off -> flat under crypto_base (`logs/2026-11-13-crypto-night.md`). Options, each through
      rule 4: (a) the cycle retries inside the slot until the row fills or a deadline before exec_ts; (b) take the
      Coinbase daily close when Yahoo's row is null (a data-source change: log-only first, compare the two closes);
      (c) move the decide slot later (the owner's schedule; measure first when Yahoo fills the row - the poll of
      2026-11-13 is in the night log). Answers the "not measured" line of item 69.
- 2026-11-12: backlog 68 fixed (df8042e2, quant-critic PASS, 679 tests): on the UTC daily calendar a decision bar
  that is not yesterday's (a daily row missing from Yahoo's reply) is no decision; the pending fill still runs.
  Built on Opus with the owner's approval (Fable limit reached). Critic's non-blocking follow-ups: write the reason
  to skips.jsonl so the morning summary says why and counts repeats; one alert per run while the row is missing
  (queued at night); an urgent alert when no decision holds while a pending order is past its fill cap.
- 2026-11-10 (final gate of wave 3, PASS on base 0215537a; the merge onto e6a82895 has had no gate round: item 54):
  two documented changes in behaviour on bad input, both toward safety. With a quote whose time cannot be read, the
  stop and the time exit now act on the price (before, that name had no stop check in that step) while buys and
  operator exits treat it as not live; a scorer answer that is not a whole number (text, null, 9.5) is no longer
  taken as a score.
- 2026-11-10 (third wave, item 26): news-exit follow-ups. The engine waits at most news.exits_lock_wait_seconds
  (1.0) on the requests lock, after its sales; the book is on disk before a request is cleared (a save that fails
  keeps the request); an unusable requests file reaches the owner once; `news-exit SYMBOL --cancel`; the symbol is
  checked; a request made during the price loop stays (tested); the lever is in the config note and in
  skills/trader/SKILL.md 3ב.
- 2026-11-10 (third wave, item 27): news_predictions rows carry the scorer's model and prompt stamp under the names
  the score rows use (`context` stays on the score row). Three measurement files, outside the hash chains:
  news_scorer_calls.jsonl (per call: sent, answered or error type, time, cost, tokens), news_seen_log.jsonl (what
  became of every new headline), news_health.jsonl (the engine's own speed, one row per news.health_log_seconds).
  Covers the journaling half of item 17 and the cost half of item 18.
- 2026-11-10 (third wave, item 31): the suite removes its temporary state and report directories. One run of the
  495 tests in an isolated TMPDIR left one entry: the second check's own empty directory (aitrader-scorer), which
  is kept on purpose.
- 2026-11-10 (third wave, item 32): the price is kept when the quote time is odd; an undated price drops the old
  stamp; news-score gates the move by the session; "price is back" wording; a failed move calculation is journaled
  once per day per error type. Also: no scorer reply can fail a step any more. Trading changes, on bad input only:
  an undated price buys nothing and fires no bad-news or operator exit (the stop still fires on any price); a score
  that is not a whole number is skipped ("9" as text, 8.6, 9.5 and true used to be read as 9, 8, 9 and 1).
- 2026-11-10 (third wave, time machine): every sweep row prints a seeded 95% block-bootstrap range and paired
  probabilities against SPY and the base (config "bootstrap"; none under min_blocks x block_days days); the
  Deflated Sharpe is printed in both readings and on every base phase; a registered sweep keeps a run record under
  state/trial_runs/ (out of git) for `backtest --compare`; `backtest --drift` lists every live fill against the
  open a replay fills at (read-only). No registered number or existing column changed
  (research/2026-11-10-time-machine-honesty.md).
- 2026-11-10 (third wave, a gate finding closed by e6a82895): a step that fails after its stop check no longer
  loses the sale's report. The step says what it already did also when it fails.
- 2026-11-11 (after the MU loss review): 51 test pins for the loss protocol and the engine repairs landed as
  tests/test_loss_protocol_pins.py (442 tests; 412 of 420 mutants killed, 76 survived the suite before). Tests only.
- 2026-11-10 (loss review, MU -137.70; commit e6a82895): the loss protocol is law (CLAUDE.md, skills/trader/SKILL.md
  3א-3ב) and has a tool (`postmortem`, state/postmortems.jsonl) wired into the five trading slots and the weekly
  one; news buys wait for the review of a news loss; `news-hold`; no buy on an unknown move, and a day missing from
  Yahoo's reply is an unknown move; stops are looked at first in every step, between batches and after any slow
  call; the book is saved with every trade; an alert when a stop traded while nobody looked (`stop_catchup`);
  one engine per book; the engine is started as a tracked background task (both watchdog prompts); score rows carry
  link, description, model, prompt and context stamps, the heartbeat carries the code stamp (item 27: done for
  score rows; predictions join by id); three new guards in log mode (items 15, 16: in code as no_chase, not
  enforced).
- 2026-11-10 (second wave): the price is never lost to the move calculation; no fallback to an older close; the
  blind-stop alert is retried until delivered and cannot abort a step; the scorer gets null outside the session;
  operator exit lever (`news-exit`, state/news_exits.json, live quote only, no buy-back that day); the unit suite
  can no longer reach the owner's phone; scheduled tasks moved off the main session (it can only be used from the
  owner's trusted devices now).
- 2026-11-10: news scorer input fixed (day move from the daily bars, in percent, journaled; null before the
  session); blind-stop alert (news.stop_blind_alert_seconds); second engine watchdog at minute 37; the dashboard
  session no longer starts the engine (exactly one engine, in the trader session).
- 2026-11-09: overrides bypass the rebalance band (explicit shrinks always trade); reduce-only invariant asserted
  in code; untrusted_news + data_quality in the brief; desk canary, rebuttal round, Munger inversion.
