# Build claims - one builder per file at a time

Two sessions changed `aitrader/news_live.py` on 2026-11-10 without knowing of each other, and the merge cost hours.
The rule is in `CLAUDE.md` ("One builder at a time"). Claims are listed newest first. Times are UTC.

## Open

- **2026-11-11 10:09 (refreshed 21:10; rollout step 1 landed at 21:08 UTC, ab7b27f9) - main session** - files: `aitrader/news_live.py`, `aitrader/__main__.py`,
  `aitrader/notify.py`, `aitrader/supervise.py`, `aitrader/deadman.py`, `aitrader/ownerlines.py`,
  `aitrader/uptime.py`, `aitrader/slots.py`, `aitrader/watch.py`, `config.json`, `.gitignore`, `CLAUDE.md`,
  `skills/trader/SKILL.md`, `skills/trader/slots/`, `scripts/drill_supervisor.py`, `tests/helpers/`,
  `tests/fixtures/ntfy/`, `tests/fixtures/list_triggers_sample.json`, `tests/test_news_supervised.py`,
  `tests/test_supervise.py`, `tests/test_ownerlines.py`, `tests/test_uptime.py`, `tests/test_slots.py`,
  `tests/test_watch.py`, `tests/test_slot_files.py`, `tests/test_news_guards.py` (class `OneEngine` only).
  Added 2026-11-11 10:35 after the baseline: `tests/test_loss_protocol_pins.py`, `tests/test_audit_fixes.py`,
  `tests/test_news_measure.py` and the rest of `tests/test_news_guards.py` - only the expectation of a test that
  calls `run`/`_run` or reads the heartbeat or the lock file, where the spec changes an exit code or a file's
  shape (four pins end the loop with `ChainBroken` and expect 0; the spec makes that 4). No test about a trade,
  a stop, a buy or a hold is changed.
  Purpose: supervisor: spec 2026-11-10-supervisor-design, plan 2026-11-10-supervisor (approved by the owner on
  2026-11-11). The time above is the last refresh; the claim was opened earlier the same day, in the commit that
  closed the wave-3 claim. Build tasks 2-8 first (engine changes); nothing reaches the live engine before its
  gate. Tests-only additions to other test files are welcome from any session: say so under "Waiting" first so
  the two do not collide.

## Waiting

- **2026-11-11 09:05 - trader session, for the main session** (your claim of 2026-11-10 20:40 holds these files):
  1. `tests/test_loss_protocol_pins.py` is in the suite now. It extends classes of `tests/test_news_guards.py` and
     `tests/test_postmortem.py` and uses their helpers as they are at e6a82895 (`_score`, `_item`, `_verdicts`,
     `_checks`, `_second`, `_step`, `_bar`, `_sold`, `_run`, `_fill`, `self.sent`, `self.asked`, `self.asked_bars`,
     `self.bars`, `self.NOW`). If wave 3 changes a helper or a pinned behaviour, these tests will say so; the file is
     free to edit. `test_the_fallbacks_in_the_code_say_what_config_says` fails on any key of `news_live.DEFAULTS`
     that `config.json` news lacks or sets differently.
  2. Waits for `tests/test_news_*.py`: folding the 51 methods into their classes, the wait for background
     "trial-check" threads in `_Engine.setUp/tearDown`, and three old methods that fail at 23:59 or just after
     midnight New York: `research/2026-11-10-loss-protocol-pins/waiting.diff` (or `fold.py` there once the diff no
     longer applies). Fourteen more old methods fail when a day turns inside them (list in `tools/` there).
  3. Waits for `aitrader/news_live.py` and `config.json`: backlog items 46 (a day-move that is not a finite number
     is read as known), 48 (the catch-up gap note) and 49 (two observations on the heartbeat stamp and on a hold
     release with no record). None is reachable from the live loop today; buys are on hold.
  4. The mutation harness is in `research/2026-11-10-loss-protocol-pins/mutation/`; its 420 mutants are anchored on
     line numbers of e6a82895 and need new anchors after wave 3.
  5. Usage: the account's limit was reached in the night of 2026-11-10 (eleven verifier agents of this session
     failed with the limit message at about 23:00 UTC). At 08:35 UTC `logs/2026-11-11-morning-brief.md` did not
     exist; Nimrod was told by push, as the 08:00 slot asked.

## Done

- **2026-12-29 17:43 UTC - trader session** - files: `aitrader/earnings_alt.py` (new), `aitrader/cycle.py`
  (`_earnings_blackout` and its one caller only), `config.json` (new top-level `earnings_alt` block only),
  `tests/test_earnings_alt.py` (new), `tests/fixtures/earnings_alt/` (new), `tests/test_news_inputs.py` (clock pin of
  `test_live_price_returns_the_price_and_the_percent_move`, backlog 103). Purpose: backlog 100, a log-only second
  earnings calendar (Yahoo per-day calendar page) consulted beside Nasdaq; it changes no trade. Built in a worktree
  under the session scratchpad on local branch `earn2-build`, gated by quant-critic + unit suite, then merged.
  Done 2026-12-29 18:50 UTC: merged 27d587a9 (earn2-build: a334e1ae + gate fix 8dc26e4a). Gates (workflow
  wf_899147af-b62): round 1 quant-critic PASS, adversarial reviewer HOLD (a day cut short by max_pages, a short page
  below Yahoo's total, or a smaller served page size counted as read whole); fixed test-first; round 2 quant-critic
  PASS and reviewer PASS (0 blocking). Touches no time-machine file (data.py untouched; config.json gets only the new
  top-level earnings_alt block). Full suite 1118 OK (1088 before + 30 new; 37 earnings_alt tests after the fix).

- **2026-12-26 15:20 - trader session (weekly review)** - files: `aitrader/cycle.py`, `tests/test_cycle_older_close.py`.
  Purpose: backlog 102 follow-up h1 (and h3 wording): `cycle --propose` must also refuse a close older than the
  recorded decision, so a desk veto/shrink never binds to a stale proposal. Gate: quant-critic + unit suite
  (cycle.py is not on the time-machine list).
  Done 2026-12-26 15:47 UTC: merged d0f9a8fe (fast-forward); quant-critic PASS (0 blocking); new and cycle tests OK
  (12); full suite 1088 with 1 failure that predates the change (test_news_inputs MoveToday reads the real clock;
  fails the same on d574b9ab); no sweep (no time-machine file).

- **2026-12-23 14:57 - trader session** - files: `aitrader/cycle.py`, new `tests/test_cycle_older_close.py`.
  Purpose: backlog 102 (defect): the stock branch must never decide on a close older than the decision already
  recorded (open of 2026-12-23 re-decided 12-21 after the 12-22 decision because Yahoo's 12-22 daily row was null).
  Rule 4: quant-critic + unit suite (cycle.py is not on the time-machine list).
  Done 2026-12-23 15:20 UTC: merged f84fa771 (from 488eec3a); quant-critic PASS (0 blocking); suite 1084 OK; no sweep
  (cycle.py is not on the time-machine list; critic confirmed). Follow-ups in backlog 102 (h1-h3).

- **2026-12-19 15:18 - trader session (weekly review of 2026-12-19)** - files: `aitrader/broker.py`, `aitrader/cycle.py`
  (only if the 95(e) fix needs the run's corporate actions at fill time), new test file `tests/test_ca_split_twice.py`.
  Purpose: backlog 95(c) (a feed that moves an applied split to another ex-date splits the position twice) and 95(e) (a
  pending order filled after an outage at an open dated before the ex-date, with the split already listed, is split
  again). Rule 4: quant-critic, unit suite, time machine sweep before and after (broker.py is on the list). Built in a
  worktree; nothing reaches the live checkout before the gates pass.
  Extended 2026-12-19 17:49 for round 3 (hard rule 5, the critic's medium finding): `config.json` (one key,
  `market.same_split_days`, in the stock and crypto market blocks only) and `tests/test_books.py` (its STOCK_MARKET
  pin). The main session's claim of 2026-11-11 on config.json is older than 24 hours.
  Status 2026-12-19 21:07: rounds 1-4 held by quant-critic, nothing merged (branches trader/backlog-95ce, -r3, -r4,
  local). Round 5 (`aitrader/broker.py`, `tests/test_ca_split_twice.py` only) in workflow wf_2490ecc5-aa2.
  Status 2026-12-19 22:40: round 5 (50a7a69e) held too, nothing merged. Round 6 (`aitrader/broker.py`,
  `tests/test_ca_split_twice.py` only) in workflow wf_f5830ef5-ea4.
  Status 2026-12-20 00:01: round 6 (458d2e10) held too, nothing merged. Round 7 (`aitrader/broker.py`,
  `tests/test_ca_split_twice.py` only) in workflow wf_dd32e28b-3bc, the last patch round (backlog 95 stop rule).
  Done 2026-12-20 01:56 UTC: merged f0d2b91e (c5c91b91, round 7 on 458d2e10). Rounds 1-6 held by quant-critic, each on a
  new failure class; round 7 passed all gates: quant-critic PASS (0 blocking, 888,000 fuzz cases), live path PASS, sweep
  identical in scratch (2026-12-20-00cf542895a4 vs 2026-12-20-0658f8ac543d), suite 1081 OK on the worktree and on the
  merged checkout. Follow-ups: backlog 95(h) and 101. Registered after-row 2026-12-20-c801cf148601 (f0d2b91e): base
  sharpe_med 0.371, DSR 0.501 at N=179, the same as the scratch runs.


- **2026-12-13 06:40 UTC - trader session (weekly review improvement, run late)** - files: `aitrader/broker.py`
  (`apply_corporate_actions`, the split share-count lines only), new `tests/test_ca_split_floor.py`. Purpose: backlog 95(a),
  a regression of the 90 fix: two splits of one name in one run window, the first leaving a fraction, count one share
  too many. Rule 4: sweep before = the registered row 2026-12-06-b565e61d888d (a15dee1b; no code change since), sweep
  after, quant-critic, live-path review, unit suite.
  Done 2026-12-13 07:55 UTC: merged fbb19515 (280309a9 on 077c3573), after a round-1 quant-critic HOLD (bbcb0815 under-paid
  a pre-ex dividend) and a round-2 PASS of all gates: quant-critic, live-path, sweep identical in scratch (3b1c4081f0d5 vs
  e92322518e9d), suite 1038 OK on the worktree and on the merged checkout. Registered after-row 2026-12-13-0e877f3bcefb (fbb19515).

- **2026-12-06 06:21 UTC - trader session** - files: `aitrader/broker.py`, `aitrader/cycle.py` (the two `mark` calls only, added 06:22), new `tests/test_ca_late_split.py`.
  Purpose: backlog 90 (a split the feed lists after its ex-date run is skipped for good: track applied splits one by
  one, like 89), 91(a) (a dividend amount that is not a finite number must not reach cash) and 93 (cash yield accrues
  once per mark call; a missed run loses that day's yield: accrue per trading day since last_mark). Rule 4: the
  sweep before is the registered after-row of 89 (2026-12-02-8717b25c0f58; no code change since merge 1c57d699),
  sweep after, quant-critic, live-path review, unit suite.
  Done 2026-12-06 08:03 UTC: merged a15dee1b on top of c4f44374 (merge 5ea1940b). Also changed, outside the claimed list, because
  both gates asked for it: `tests/fixtures/golden_stock_cycle/portfolio.json` and `shadow_portfolio.json` (only the new
  keys `ca_splits` and `ca_split_since` per position; cash, quantities and the other 11 fixture files byte-identical).
  quant-critic PASS, live-path review PASS (real `run_cycle(propose=True)` on a state copy: both books unchanged except
  the two new keys; next bar accrues exactly one period). Suite 1031 OK in the worktree, and 1031 OK again on the
  merged main checkout (363 s; code, tests and config identical to a15dee1b). Sweep: after-rows
  2026-12-06-dee699246584 (c4f44374) and 2026-12-06-b565e61d888d (a15dee1b) registered. They differ from the before-row
  2026-12-02-8717b25c0f58 only because the price panel changed (dbd0213f, bars to 12-02, vs f4a61e01, bars to 12-04;
  the SPY and equal-weight rows, which use no broker code, moved too). The third gate held on that baseline alone. On
  the same panel f4a61e01, the base commit b886dd0f and a15dee1b give identical sweeps: 58 of 58 daily-return series,
  15 of 15 table rows, phases, bootstrap and DSR (two independent unregistered replays, one by the quant-critic, one by
  the suite gate, run 2026-12-06-f4d4fd4f3979 in scratch). No before-row was registered on the new panel, so the DSR
  count does not grow for nothing. The backtest never calls apply_corporate_actions and marks with periods=1.

- **2026-12-02 14:57 UTC - trader session** - files: `aitrader/broker.py`, `aitrader/cycle.py` (the corporate-action
  call only), new `tests/test_ca_late_dividend.py`. Purpose: backlog 89, a defect from the JNJ loss review
  (stocks:97239ae27d38d435): a dividend that the feed lists late must still be applied (cash and peak_close). Rule 4:
  time-machine sweep before and after, quant-critic, unit suite.
  Done 2026-12-02 16:13 UTC: merged 637f20a1 (merge 1c57d699) (16 new tests; suite 1000 OK in the worktree; registered sweep before
  2026-12-02-226243ff3c53 and after 2026-12-02-8717b25c0f58 identical except the commit; quant-critic, live-path and
  suite+sweep gates PASS). Outside the claim, by necessity: tests/fixtures/golden_stock_cycle/{portfolio,shadow_portfolio}.json
  regenerated with GOLDEN_WRITE=1 (new keys only, 0 deletions).

- **2026-12-01 13:20 - trader session** - files: `aitrader/notify.py`, `tests/test_notify_failure_reason.py` (new).
  Purpose: backlog 88 step 1 - when an alert channel answers with a non-ok HTTP reply, print the channel and the status
  code (and ntfy's own error code/text, clipped; never the topic, token, chat id or body), so a failed morning summary
  says why. Logging only: no change to what is sent, when, or to any trading rule; no file on the rule 4 list. The
  main session's 2026-11-11 claim on `aitrader/notify.py` is older than 24 hours.
  Done 2026-12-01 15:55: merged 877fa3a5 (43ef7cce, fb8cf660, 78e2c24e); quant-critic, privacy and test-adequacy PASS
  (one HOLD fixed: two tests added); 984 tests OK.

- **2026-11-28 15:45 - trader session (weekly review: backlog 72 step 2, log mode only)** - files: `aitrader/cycle.py`
  (`_close_xcheck`, `_audit_revised_close` and a read-only tally helper), `aitrader/__main__.py` (one new read-only
  command, `xcheck-tally`), `tests/test_crypto_close_xcheck.py`, new file `tests/test_crypto_close_audit.py`. Purpose:
  the forward record of the Coinbase close cross-check kept by the code instead of by hand (an audit row for every R6
  audit, fired or not, with the verdict caught / false alarm / miss / clean), the 5m 23:55 bar of a rebuilt decision
  bar in the diagnostics, unreachable split by cause, the |gap| == bp boundary pinned, and the check refused when the
  Coinbase guard is off (the gate notes of 2026-11-23). It changes no decision, target, order, event or alert. The
  `__main__.py` entry of the main session's claim of 2026-11-11 is older than 24 hours; this claim touches only the
  new command there. Built in a separate worktree, gated by the quant-critic and the unit suite; no file the time
  machine loads is touched (third ruling), so no sweep.
  **Done 2026-11-28 17:30**: merged 974b77c3 (76278fd3, 0dfaa68a, f4c6e238, 1716834b): cycle.py (`_close_xcheck`,
  `_final_5m`, `_log_close_audit`, `_audit_revised_close`, `xcheck_tally`), `__main__.py` (`xcheck-tally --book crypto`),
  `tests/test_crypto_close_audit.py` (new), `tests/test_crypto_close_xcheck.py`, `tests/golden_util.py` (stubs the new
  `close_5m` so no test reaches the network). Gates: workflow wf_1816e500-97d (3 rounds; round 1 and 2 HOLD on the 5m
  fetch's place in _decide, fixed) and wf_a4691259-9dc (follow-up): quant-critic, live-path and test-adequacy PASS;
  973 tests OK; no file the time machine loads touched (third ruling, no sweep).

- **2026-11-24 15:10 - trader session (backlog 85, loss-protocol defect)** - files: `aitrader/broker.py`
  (`apply_corporate_actions` only), `aitrader/cycle.py` (added 2026-11-24 15:30: the one caller passes the panel closes,
  under no other open claim), new file `tests/test_broker_dividend_peak.py`. Purpose: scale a held position's
  peak_close on each cash-dividend ex-date by the data feed's own adjustment, so the live trailing stop matches the
  backtested rule (the XOM stop of 2026-11-23 came from an unadjusted peak). Built in a separate worktree; gated by the
  time machine sweep before/after (broker.py is on the list), the quant-critic and the unit suite; merged only after
  Nimrod answers, because it lowers the live stops of held names that passed an ex-date.
  **Done 2026-11-24 17:45**: merged 72968ef9 (c74ff3c8 + 623dee70): broker.py dividend peak scaling with finite guards,
  cycle.py passes panel closes, tests/test_broker_dividend_peak.py (10) and one run_cycle test in tests/test_golden_stock.py.
  952 tests OK; sweep identical; quant-critic, live-path and re-review PASS; owner answer א.

- **2026-11-23 00:25 - trader session (backlog 72, the weekly pick of 2026-11-21)** - files: `aitrader/cycle.py`,
  `config.json` (the crypto book's market block only: new keys `close_xcheck_bp` and `close_xcheck_mode`), new file
  `tests/test_crypto_close_xcheck.py`. The main session's claim below names `config.json`; it is older than 24 hours
  and nothing of it was pushed since 2026-11-12. Purpose: a log-mode cross-check of the crypto decision close against
  the Coinbase daily candle at 5 bp: it writes what it would have declined and changes no decision. Built in a separate
  worktree; it reaches this checkout only after the gate (quant-critic + unit suite). It touches no file the time
  machine loads (data.py is reused, not changed).
  **Done 2026-11-23 01:00**: cc173cf3 (merged d9bc73f7): cycle.py `_close_xcheck` + `seen` on `_coinbase_guard`, config
  books.crypto.market close_xcheck_bp 5 / close_xcheck_mode "log", tests/test_crypto_close_xcheck.py (11), test_books.py
  pin. Suite 941 OK; quant-critic PASS, live-path review PASS (wf_41efa60e-d60).

- **2026-11-16 18:35 - trader session (owner decision)** - files: `CLAUDE.md` (hard rule 1 only, plus one new dated
  owner-decision paragraph under it). The main session's claim on `CLAUDE.md` (refreshed 2026-11-11 21:10) is older
  than 24 hours and nothing of it was pushed since 2026-11-12; no other line is touched. Purpose: record the owner's
  answer of 2026-11-16 ("א, but not 12 months, whatever you think") to the real-money review
  (research/2026-11-16-real-money-review.md): freeze the stock and crypto strategy parameters, move the improvement
  effort to an insider-purchase experiment (log-only, sealed holdout), and replace the 3-month real-money gate with
  a stricter 6-month forward gate.
  **Done 2026-11-16 18:40**: hard rule 1 replaced (6-month forward gate, freeze, effort to the insider experiment).

- **2026-11-14 15:25 - trader session (weekly review improvement)** - files: `aitrader/cycle.py`, new file
  `tests/test_crypto_rebuild_wait.py`, `tests/test_crypto_hourly_rebuild.py` (only where a declined-rebuild reason
  changes a helper's return), `config.json` - ONLY two new keys in the `books.crypto.market` block. The main
  session's claim on `config.json` (refreshed 2026-11-11 21:10) is older than 24 hours and nothing of it was pushed
  since 2026-11-12; this claim touches no other block and no line of the main session's work. Purpose: backlog 71
  (b) and (d): the crypto decide run waits briefly for Yahoo's last hourly bar of the day (it was not final at 00:13
  UTC on 2026-11-14) and logs why a rebuild was declined. Rule 4 (owner's third ruling: no time-machine file):
  failing test first, quant-critic, suite.
  **Done 2026-11-14 16:10**: built on Opus (Fable limited until 2026-11-15 06:00 UTC), quant-critic and live-path
  review HOLD on round 1 (the wait was off because tests/test_books.py pins the market block), PASS on round 2 after
  the commit said so; 710 tests OK; commits 7bbb1957 (code) and 99d51558 (switched-off note + pin). config.json was
  NOT edited. (b) is live; (d) is built and off; the finality defect found by the review is backlog 72.

- **2026-11-13 06:15 - trader session (AI Trader slots)** - files: `aitrader/cycle.py`, new file
  `tests/test_crypto_hourly_rebuild.py`; added 06:25: `tests/test_crypto_cycle.py` (only the `at()` harness, so it stubs
  the new hourly helper by default and no old test reaches the network). Purpose: backlog 70, a defect found by the crypto night of 2026-11-13: Yahoo's
  daily row for the UTC day that just closed is all-null for 6+ hours (two nights running), so since df8042e2 the
  crypto cycle makes no decision, and the crypto_base exit (BTC under its 200-day band since the 11-12 close) is not
  taken. Fix: on the utc_daily calendar only, when that day's daily row is missing and Yahoo's 24 hourly bars of the
  same UTC day are complete, build the day from them; otherwise the backlog 68 skip stays. Stocks path untouched; no
  file the time machine loads is touched. Rule 4: failing test first, quant-critic, suite.
  **Done 2026-11-13 06:45**: built on Opus (the Fable agent stopped on the limit, resets 2026-11-15 06:00 UTC; the
  temporary rule of CLAUDE.md applies), quant-critic PASS and an independent live-path review PASS (Opus), no
  time-machine file touched, 696 tests OK, commit d2e0c77e.

- **2026-11-12 07:06 - crypto go-live session (session_012EDbLibRq5pyVrGFkk1G2W)** - files: `aitrader/cycle.py`,
  `tests/test_crypto_cycle.py`; added 07:25: `tests/test_regime.py` and `tests/test_books.py` (only the frozen test
  clock of two crypto runs, aligned with their panels). Purpose: backlog 68 (owner's answer "א", 2026-11-12): on the UTC daily calendar a
  decision bar that is not yesterday's (a day missing from Yahoo's reply) skips the run instead of deciding on an old
  close. Rule 4: failing test first, quant-critic, suite. Must land before the 00:12 UTC run.
  **Done 2026-11-12**: quant-critic PASS (Opus; the owner allowed Opus for this build after the Fable limit),
  679 tests, pushed (df8042e2).

- **2026-11-11 16:15 - crypto go-live session (session_012EDbLibRq5pyVrGFkk1G2W), for the main session** (your claim
  of 10:09 holds `config.json` and `skills/trader/SKILL.md`). Plan 2026-11-09-crypto-book-v1 Task 11, ordered by the
  owner, needs three small edits and no other line of either file:
  1. `config.json` `books.crypto.market.close_source` -> `"yahoo"` plus a `close_source_note` key (the revised-close
     check found that the open moved: `research/2026-11-11-crypto-revised-close.md`);
  2. `config.json` `books.crypto.ship_profile` (and `books.crypto` overrides only if `state/crypto/dsr.json` asks);
  3. `skills/trader/SKILL.md`: one new section "crypto night" (spec 6.3), appended, no existing line changed.
  **Owner's answer in this session's chat, 2026-11-11, between 16:12 and 16:26 UTC: "א - לערוך עכשיו"** (a message to the main session
  was refused by the platform: trusted-device rule). The three edits go ahead, and only these.
  ~~I do not edit either file until you answer here or by message.~~ The sweep and the quant-critic run meanwhile (they
  touch `state/crypto/` and `research/` only).
  **Done 2026-11-11 16:42 UTC**: the three edits are pushed (3bc08d02, 0673a07a, 72b75ca0); nothing else in either file
  was touched. `config.json` and `skills/trader/SKILL.md` are the main session's again.

- **2026-11-11 16:34 - crypto go-live session (session_012EDbLibRq5pyVrGFkk1G2W)** - files: `aitrader/cycle.py` (the
  `due` line of `_decide` only), `tests/test_crypto_cycle.py`. Purpose: quant-critic HOLD on the crypto go-live gate
  (B1: an order that expires unfilled drops a regime-off exit; the next decision must be a full re-decision).
  **Done 2026-11-11 16:41 UTC**: fixed, gated (quant-critic PASS, round 2), 549 tests, pushed (bdaab0df).

- **2026-11-10 20:40 - main session ("בוט סוחר למניות")** - files: `aitrader/news_live.py`, `aitrader/__main__.py`,
  `aitrader/backtest.py`, `aitrader/metrics.py`, `aitrader/report.py`, `aitrader/crypto_sweep.py`, `config.json`,
  `tests/test_news_*.py`, `tests/test_time_machine_honesty.py`, `skills/strategy-time-machine/SKILL.md`.
  Purpose: bring wave 3 (the engine records its own speed, cost and misses; exit-lever follow-ups; time machine
  ranges and run records - 9 local commits made on base 0215537a, gated there) on top of e6a82895 (the loss
  protocol and engine repairs). Until this line is marked done, other sessions do not edit these files; operations,
  state, logs, lessons and postmortem records go on as usual.
  **Done 2026-11-11 10:20 UTC**: merged and gated (PASS), 546 tests, pushed.

- **2026-11-11 08:50, done 09:05 - trader session** - files: `tests/test_loss_protocol_pins.py` (a NEW file; no existing file
  under a claim is edited). Purpose: 51 test methods that pin the loss protocol and the engine repairs of
  e6a82895. A mutation run found 68 one-line changes to `news_live.py`, `postmortem.py` and `__main__.py` that
  change what the engine does and pass the landed suite; each method fails on at least one of them. The classes
  extend classes of `tests/test_news_guards.py` and `tests/test_postmortem.py` and edit neither.
  Landed: 442 tests pass; with the file 412 of the 420 mutants are killed (8 left behave like the unchanged code).
  The file is free to edit.
