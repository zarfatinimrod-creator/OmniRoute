# Shop bot Stage 1 (the paper store) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A zero-cost weekly cycle that pools Israel-sellable AliExpress products, records Claude's picks against seeded random controls, grades both at day 28 on a pre-registered hit definition, and tells the owner in Hebrew whether the picks beat chance.

**Architecture:** A standard-library Python package `shop-bot/shopbot` with one CLI (`python3 -m shopbot <command>`). Two read-only sources (AliExpress `/w/` search pages, the public Zap MCP server) feed a pool filter; the shop session (Claude) chooses the picks from the pool by a versioned prompt file and records them with one command, which also draws the controls. Append-only JSONL journals hold every reading before any outcome exists; grading, the gate and the weekly Hebrew report read only the journals.

**Tech Stack:** Python 3 standard library (urllib, json, html.parser, random, math, hashlib), unittest. No new dependency.

**Spec:** `shop-bot/research/specs/2026-11-29-shop-bot-design.md` (approved 2026-11-29). "Spec 5.2" below means its section 5.2. Each task is BUILD (code and tests, by an implementer subagent, gated by a reviewer) or OPS (the controller or the owner).

## Global Constraints

- Stage 1 costs 0 ILS: no account, no paid tool, no paid image or video generation, no order, no post. Claude never creates accounts and never types passwords or payment details.
- The repository is public: no account id, token, store login, address, phone, email or customer data in any tracked file, fixture or log. Fixtures captured from live pages are trimmed to the fields the parser reads.
- `git stash` / `git stash pop` are banned anywhere, including inside subagents (put this line verbatim in every subagent prompt that touches git). No rebase. Sync is `git fetch` then `git merge --no-edit`. No AI attribution line in commits.
- Models by full id: implementers on `claude-fable-5-2`, reviewers and checkers on `claude-opus-5-5`; the picker is Claude on `claude-opus-5-5` (spec 5.1.3).
- Every number lives in `shop-bot/config.json`; no literal threshold in the logic (the values below are the spec's).
- Exclusion list (spec 5.1.2), verbatim: food and supplements; cosmetics and skin products; medical-like items; mains-powered electrical goods; chargers and power banks; toys and children's products; wireless gadgets and drones; weapon-like items.
- Pool rules (spec 5.1.2): landed cost (product plus shipping to Israel) under USD 75; planned margin after all Stage 2 fees at least 30% at a price of at most 2.5x the landed cost, on an exempt dealer's basis (no VAT on sales; the gateway fee carries 18% VAT). Fees in config: Shopify third-party gateway fee 2%; gateway rate 1.0% (the higher of Grow's two published readings, 0.75% or 0.6% + 0.4%).
- Picks per week 15-20 (config `picks_min` 15, `picks_max` 20); the same number of controls, a seeded draw from the same filtered pool, stratified by day-0 "sold" band (<1K / 1K-10K / 10K+) and price band (config `price_bands_usd` [10, 25, 75]).
- Full plan for the top 5 picks only (config `full_plans` 5); the rest one line each.
- Hit at day 28 (spec 5.2): (a) the AliExpress "sold" floor is at least 2x day 0 with a day-0 floor of at least 100, or rose by at least 1,000; AND (b) Zap shows more offers or more stores than at day 0, under the reading registered after the pilot (`same_item` or `same_type`).
- Gate (spec 5.3): size per group from the pilot (80% power for a 2x edge, one-sided alpha 0.05, capped at 12 counted weeks); pass = picks' hit rate at least 2x the controls' AND one-sided Fisher exact p < 0.05; read once, at the first week both groups reach the frozen size.
- Pilot (spec 5.0): 2 weeks, nothing counted; registration happens once, after it, by the controller, and is shown to the owner before the first counted week.
- A prompt-file change restarts the count; a week picked on another model is tagged and the gate is read with and without it (spec 5.1.3).
- AliExpress reads (spec 3): only `/w/` search pages and `/item/` pages, never `/search/*` or `/api/*`; at most config `max_pages_per_week` (40) pages a week, `min_seconds_between_requests` 20; a generic user agent; robots.txt checked once per run.
- Reports and owner lines in short Hebrew, ledger voice, no exclamation marks, "כסף נייר" where money is meant. No push to the owner 23:00-08:00 Israel time.
- Tests never touch the network: every fetch goes through one injectable function, patched in tests.

## Review Focus

1. A login redirect, a captcha page or a changed AliExpress layout returns no products: the run says "data unreadable" and records nothing, never a pool of zero that looks like a quiet week (Task 3).
2. "Sold" text variants ("1,000+ sold", "10K+ sold", "5 sold", "1.2K+ sold", none at all) parse to an integer floor or None; a product with None is left out of the pool, not given 0 (Task 3).
3. A product removed from AliExpress by day 28 is graded `missing`: not a hit, the same rule for picks and controls, and counted in the report (Task 7).
4. Zap or AliExpress unreachable on the grading day: the grade waits and retries on later days (config `grade_retry_days` 5), never records a miss from missing data (Task 7).
5. Recording picks twice for one week, picking an id that is not in that week's pool, or registering twice is refused with a clear message, and nothing is written (Tasks 6, 7).

---

### Task 1: Package skeleton, config and money (BUILD)

**Files:**
- Create: `shop-bot/shopbot/__init__.py`, `shop-bot/shopbot/config.py`, `shop-bot/shopbot/money.py`, `shop-bot/config.json`, `shop-bot/tests/__init__.py`, `shop-bot/tests/test_money.py`, `shop-bot/.gitignore` (`.cache/`, `__pycache__/`)

**Interfaces:**
- Produces: `load_config(path: Path | None = None) -> dict` (default `shop-bot/config.json`); `margin(price_ils: float, landed_usd: float, usd_ils: float, cfg: dict) -> float` (fraction of the price left after landed cost and fees); `max_price_ils(landed_usd: float, usd_ils: float, cfg: dict) -> float` (2.5x landed in ILS); `planned_price_ils(landed_usd: float, usd_ils: float, cfg: dict) -> float | None` (the lowest price, rounded up to a whole shekel ending in 9, with margin >= 30% and at most `max_price_ils`; None if none exists).

- [ ] **Step 1: Write the failing tests** in `tests/test_money.py`:

```python
def test_margin_counts_landed_cost_and_fees():
    cfg = {"fees": {"shopify_gateway_fee": 0.02, "gateway_rate": 0.01, "gateway_fee_vat": 0.18}}
    # price 100 ILS, landed 10 USD at 3.3 = 33 ILS, fees 2.00 + 1.18 = 3.18
    assert round(margin(100.0, 10.0, 3.3, cfg), 4) == round((100 - 33 - 3.18) / 100, 4)

def test_planned_price_ends_in_9_and_meets_30_percent():
    cfg = load_config()
    p = planned_price_ils(8.0, 3.3, cfg)
    assert p is not None and int(p) % 10 == 9 and margin(p, 8.0, 3.3, cfg) >= 0.30
    assert p <= max_price_ils(8.0, 3.3, cfg)

def test_no_price_when_30_percent_needs_more_than_2_5x():
    cfg = load_config(); cfg = {**cfg, "fees": {**cfg["fees"], "gateway_rate": 0.60}}
    assert planned_price_ils(8.0, 3.3, cfg) is None
```

- [ ] **Step 2: Run** `cd shop-bot && python3 -m unittest discover -s tests -p test_money.py` - Expected: FAIL (module missing).
- [ ] **Step 3: Implement** the three functions and `config.json` with every value named in Global Constraints (`fees`, `margin_min` 0.30, `price_multiple_max` 2.5, `landed_max_usd` 75, `picks_min`, `picks_max`, `full_plans`, `price_bands_usd`, `sold_bands` [1000, 10000], `hit` {`sold_mult` 2.0, `sold_base_min` 100, `sold_abs` 1000}, `grade_after_days` 28, `grade_retry_days` 5, `gate` {`alpha` 0.05, `power` 0.8, `ratio` 2.0, `cap_weeks` 12}, `pilot_weeks` 2, `max_pages_per_week` 40, `min_seconds_between_requests` 20, `exclusions` (the eight categories, each with Hebrew and English keywords), `queries` (a starting list of 10 AliExpress search phrases outside the exclusions), `picker` {`model` "claude-opus-5-5", `prompt` "prompts/picker.md"}).
- [ ] **Step 4: Run** the same command - Expected: `OK`.
- [ ] **Step 5: Commit** `git add shop-bot/` (only the files above); message `shop-bot: package skeleton, config and margin arithmetic`.

### Task 2: Journals (BUILD)

**Files:** Create `shop-bot/shopbot/journal.py`, `shop-bot/tests/test_journal.py`

**Interfaces:**
- Produces: `append(path: Path, row: dict) -> None` (one JSON line, written with a trailing newline and fsync; adds `t` UTC ISO if missing); `read(path: Path) -> list[dict]` (skips a torn last line and reports it through `read_torn(path) -> bool`); `write_once(path: Path, rows: list[dict]) -> None` (creates the file; raises `AlreadyWritten` if it exists). State paths: `state/pool/<week>.jsonl`, `state/picks.jsonl`, `state/readings.jsonl`, `state/grades.jsonl`, `state/registration.json`.

- [ ] **Step 1: Write the failing tests**: `test_append_then_read_round_trip`, `test_torn_last_line_is_skipped_and_flagged` (write a row, then a partial line without newline: `read` returns one row, `read_torn` True), `test_write_once_refuses_second_write` (raises `AlreadyWritten`, file content unchanged).
- [ ] **Step 2: Run** `python3 -m unittest discover -s tests -p test_journal.py` - Expected: FAIL.
- [ ] **Step 3: Implement** the three functions and `AlreadyWritten(Exception)`.
- [ ] **Step 4: Run** - Expected: `OK`.
- [ ] **Step 5: Commit** message `shop-bot: append-only journals`.

### Task 3: AliExpress reader (BUILD)

**Files:** Create `shop-bot/shopbot/sources/__init__.py`, `shop-bot/shopbot/sources/aliexpress.py`, `shop-bot/tests/fixtures/aliexpress/` (trimmed fixtures), `shop-bot/tests/test_aliexpress.py`

**Interfaces:**
- Consumes: `load_config`.
- Produces: `parse_sold(text: str | None) -> int | None`; `parse_search_page(html: str) -> list[Product]` where `Product` is a dataclass (`product_id: str, title: str, price_usd: float, ship_usd: float | None, sold_floor: int | None, rating: float | None, url_path: str`); `class Unreadable(Exception)`; `search(query: str, page: int, fetch=fetch_url) -> list[Product]` (builds a `/w/` URL only, raises `Unreadable` on a login redirect, a captcha or no product block); `fetch_url(url: str) -> str` (urllib, generic user agent, honours `min_seconds_between_requests`, refuses any path under `/search/` or `/api/`, counts pages against `max_pages_per_week`).

- [ ] **Step 1: Capture fixtures.** In the controller's session, fetch one real `/w/` page for one query (within robots.txt), trim it to the product data block, and save it as `tests/fixtures/aliexpress/search_ok.html`; save a login-redirect page as `login.html`. Check both for personal data before committing (none expected).
- [ ] **Step 2: Write the failing tests**:

```python
def test_parse_sold_variants():
    assert [parse_sold(s) for s in ["1,000+ sold", "10K+ sold", "1.2K+ sold", "5 sold", "", None]] == \
        [1000, 10000, 1200, 5, None, None]

def test_search_page_yields_products_with_floors():
    ps = parse_search_page(FIX("search_ok.html"))
    assert len(ps) >= 10 and all(p.product_id and p.price_usd > 0 for p in ps)

def test_login_page_is_unreadable_not_empty():
    with self.assertRaises(Unreadable): search("phone stand", 1, fetch=lambda u: FIX("login.html"))

def test_fetch_refuses_disallowed_paths():
    with self.assertRaises(ValueError): fetch_url("https://www.aliexpress.com/search/x")
```

- [ ] **Step 3: Run** `python3 -m unittest discover -s tests -p test_aliexpress.py` - Expected: FAIL.
- [ ] **Step 4: Implement** the reader (the parse reads the page's embedded product JSON where present, else the visible markup; the fixture decides).
- [ ] **Step 5: Run** - Expected: `OK`.
- [ ] **Step 6: Commit** message `shop-bot: AliExpress search-page reader within robots.txt`.

### Task 4: Zap and exchange-rate readers (BUILD)

**Files:** Create `shop-bot/shopbot/sources/zap.py`, `shop-bot/shopbot/sources/fx.py`, fixtures under `shop-bot/tests/fixtures/zap/` and `.../fx/`, `shop-bot/tests/test_zap.py`, `shop-bot/tests/test_fx.py`

**Interfaces:**
- Produces: `zap_count(query: str, post=post_json) -> ZapCount` (`offers: int, stores: int, matched: str | None`; the MCP calls `initialize`, `tools/list`, `tools/call` over Streamable HTTP to `https://mcp.zap.co.il/claude/mcp`; raises `Unreadable` on a transport error); `queries_for(product: Product) -> dict` (`{"same_item": <title-derived query>, "same_type": <generic product-type query>}`); `usd_ils(today: date, fetch=fetch_url) -> float` (Bank of Israel representative rate, cached per day in `.cache/fx.json`; falls back to the last cached rate with a flag, raises `Unreadable` if none).

- [ ] **Step 1: Capture fixtures** of one `tools/list` reply, one `tools/call` reply and one Bank of Israel rate reply (no personal data).
- [ ] **Step 2: Write the failing tests**: `test_zap_counts_offers_and_stores` (from the fixture), `test_zap_transport_error_is_unreadable`, `test_queries_for_gives_item_and_type`, `test_fx_reads_rate_and_caches`, `test_fx_falls_back_to_cache_when_offline`.
- [ ] **Step 3: Run** - Expected: FAIL.
- [ ] **Step 4: Implement.**
- [ ] **Step 5: Run** - Expected: `OK`.
- [ ] **Step 6: Commit** message `shop-bot: Zap MCP and Bank of Israel rate readers`.

### Task 5: The weekly pool (BUILD)

**Files:** Create `shop-bot/shopbot/pool.py`, `shop-bot/tests/test_pool.py`

**Interfaces:**
- Consumes: `search`, `zap_count`, `queries_for`, `usd_ils`, `planned_price_ils`, `write_once`.
- Produces: `excluded(product: Product, cfg: dict) -> str | None` (the exclusion category matched in the title, or None); `build_pool(week: date, cfg: dict, search=search, zap=zap_count, fx=usd_ils) -> list[dict]` (every query, every page within the budget; drops excluded, `sold_floor` None, `ship_usd` None, landed >= 75, no planned price; each kept row has the day-0 readings: `product_id, title, price_usd, ship_usd, landed_usd, sold_floor, usd_ils, planned_price_ils, margin, queries, zap_day0 {same_item: {offers, stores}, same_type: {...}}, sold_band, price_band`); writes `state/pool/<week>.jsonl` with `write_once`; raises `Unreadable` if no query yields a readable page.

- [ ] **Step 1: Write the failing tests** with fake `search`, `zap`, `fx`: `test_excluded_categories_are_dropped` (a "USB charger" and a "kids toy" are dropped, a "phone stand" kept), `test_landed_75_or_more_is_dropped`, `test_unknown_sold_or_shipping_is_dropped`, `test_pool_rows_carry_day0_readings_and_bands`, `test_all_queries_unreadable_raises`, `test_pool_written_once_per_week`.
- [ ] **Step 2: Run** - Expected: FAIL.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run** - Expected: `OK`.
- [ ] **Step 5: Commit** message `shop-bot: weekly pool with the legal and price filters`.

### Task 6: Picks and the control draw (BUILD)

**Files:** Create `shop-bot/shopbot/picks.py`, `shop-bot/prompts/picker.md`, `shop-bot/tests/test_picks.py`

**Interfaces:**
- Consumes: the week's pool file, `append`, `read`, `load_config`.
- Produces: `prompt_sha(path: Path) -> str` (sha256 of the file bytes, first 12 hex); `draw_controls(pool: list[dict], picks: set[str], n: int, seed: str) -> list[dict]` (seeded with the week date; proportional to the picks' strata over (sold_band, price_band), filling from neighbouring strata when one is short); `record(week: date, ids: list[str], model: str, prompt: Path, cfg: dict) -> tuple[int, int]` (validates `picks_min <= len(ids) <= picks_max`, every id in the week's pool, no earlier row for the week; writes one row per pick and per control to `state/picks.jsonl` with `week, arm ("pick"|"control"), product_id, rank (picks only, 1 = best), model, prompt_sha, counted, readings` copied from the pool row; returns (picks, controls)). `counted` is False during the pilot (no `state/registration.json`) and False when `prompt_sha` differs from the registration's.
- `prompts/picker.md`: the picker's instructions. It is given the pool file and returns 15-20 ids ranked best first, judging each product's chance to become a hit in Israel within 28 days, with one line of reason each. It never sees the controls.

- [ ] **Step 1: Write the failing tests**: `test_controls_never_overlap_picks_and_match_strata`, `test_draw_is_reproducible_for_the_same_week`, `test_record_refuses_unknown_id_and_second_week_write` (nothing written), `test_pilot_rows_are_not_counted`, `test_prompt_change_marks_rows_not_counted`.
- [ ] **Step 2: Run** - Expected: FAIL.
- [ ] **Step 3: Implement**, and write `prompts/picker.md`.
- [ ] **Step 4: Run** - Expected: `OK`.
- [ ] **Step 5: Commit** message `shop-bot: picks with seeded stratified controls`.

### Task 7: Grading, registration and the gate (BUILD)

**Files:** Create `shop-bot/shopbot/grade.py`, `shop-bot/shopbot/gate.py`, `shop-bot/tests/test_grade.py`, `shop-bot/tests/test_gate.py`

**Interfaces:**
- Consumes: `read`, `append`, `write_once`, the sources of Tasks 3-4.
- Produces:
  - `hit_a(day0: int, day28: int, cfg: dict) -> bool`; `hit_b(z0: dict, z28: dict) -> bool` (more offers or more stores).
  - `grade_due(today: date, cfg: dict, search=..., zap=..., read_item=...) -> list[dict]`: for every pick and control at least 28 days old with no grade, re-reads the "sold" floor (the item page, or the same query's search page) and both Zap queries; appends to `state/grades.jsonl` `{week, arm, product_id, counted, sold_day28, zap_day28, a, b_same_item, b_same_type, status}` with status `graded` or `missing` (product gone: a=False); on `Unreadable` writes nothing for that row and retries on later days until `grade_retry_days`, then `status: "unreadable"` (excluded from both arms, reported).
  - `sample_size(p0: float, ratio: float, alpha: float, power: float) -> int` (normal approximation for two proportions, one-sided).
  - `fisher_one_sided(a: int, n1: int, b: int, n2: int) -> float` (P of at least `a` pick hits given the margins; `math.comb` only).
  - `register(zap_reading: str, n_per_group: int, by: str) -> None` (writes `state/registration.json` once: `zap_reading, n_per_group, prompt_sha, model, registered_at, by`).
  - `gate_status(cfg: dict) -> dict` (`counted_picks, counted_controls, hits_picks, hits_controls, rate_picks, rate_controls, p, ready, passed`, plus the same numbers without fallback-model weeks); `ready` once both groups reach `n_per_group`; the result of the first ready read is written to `state/gate.json` once and returned unchanged afterwards.

- [ ] **Step 1: Write the failing tests**:

```python
def test_hit_a_rules():
    cfg = load_config()
    assert hit_a(100, 200, cfg) and hit_a(500, 1500, cfg) and not hit_a(50, 120, cfg) and not hit_a(1000, 1500, cfg)

def test_fisher_matches_known_value():   # 5/62 vs 0/62
    assert round(fisher_one_sided(5, 62, 0, 62), 4) == 0.0287

def test_sample_size_grows_as_edge_shrinks():
    assert sample_size(0.10, 2.0, 0.05, 0.8) > sample_size(0.10, 3.0, 0.05, 0.8)
```

  plus `test_missing_product_is_not_a_hit_for_either_arm`, `test_unreadable_day_retries_then_marks_unreadable` (Review Focus 4), `test_register_twice_refused`, `test_gate_read_once_and_frozen` (a later call with more hits returns the stored result), `test_gate_needs_double_rate_and_p_below_alpha`.
- [ ] **Step 2: Run** - Expected: FAIL. (Check the 0.0287 value by hand before relying on it: hypergeometric upper tail with 124 items, 5 successes, 62 drawn.)
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run** - Expected: `OK`.
- [ ] **Step 5: Commit** message `shop-bot: day-28 grading, one-time registration and a gate read once`.

### Task 8: CLI, weekly report and plan sheet (BUILD)

**Files:** Create `shop-bot/shopbot/__main__.py`, `shop-bot/shopbot/report.py`, `shop-bot/tests/test_cli.py`, `shop-bot/tests/test_report.py`

**Interfaces:**
- Consumes: everything above.
- Produces the commands: `pool --week D`, `pick --week D --ids a,b,... [--model M]`, `grade [--today D]`, `report --week D`, `gate`, `register --zap-reading same_item|same_type --n-per-group N --by NAME`, `plan-sheet --week D --id X` (prints landed cost, rate, planned price, margin, AliExpress price to Israel when the item page shows it, the USD 75 check and the delivery-time line). Exit 0 on success, 2 on refused input, 3 on `Unreadable`, with one Hebrew line on stderr and no traceback.
- `report.build(week: date, cfg: dict) -> str`: the weekly Hebrew summary: the week's picks (top 5 by name), grades that matured (hits per arm), running counted hit rates of picks and controls, progress to the frozen size (`n/N` or "פיילוט"), the gate result once it exists, and "עלות השבוע: 0 ש\"ח". Written to `reports/weekly-<week>.md` and printed.

- [ ] **Step 1: Write the failing tests**: `test_cli_exit_codes` (refused input 2, unreadable 3, no traceback in stderr), `test_report_pilot_week_says_pilot`, `test_report_counted_week_shows_rates_and_progress`, `test_report_has_no_exclamation_and_states_cost_zero`.
- [ ] **Step 2: Run** - Expected: FAIL.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run** the whole suite `python3 -m unittest discover -s tests` - Expected: `OK`.
- [ ] **Step 5: Commit** message `shop-bot: CLI, weekly Hebrew report and plan sheet`.

### Task 9: Session rules and scheduled prompts (BUILD)

**Files:** Create `shop-bot/CLAUDE.md`, `shop-bot/slots/weekly.md`, `shop-bot/slots/daily.md`, `shop-bot/tests/test_slots.py`

**Interfaces:** consumes the CLI commands of Task 8.

- `CLAUDE.md`: the rules for any session in `shop-bot/`: Stage 1 only and 0 ILS; no accounts, payments, orders or posts; the public-repo leak rule; the AliExpress read limits; the picker reads `prompts/picker.md` and never sees controls; reports in Hebrew; one question per message to the owner with options and a recommendation; `git stash` banned; sync with fetch and merge; models by full id.
- `slots/weekly.md` (Sunday 10:00 Israel): sync; `pool --week <Sunday>`; read the pool and `prompts/picker.md`, choose 15-20 ids, `pick`; write full plans for the top 5 into `reports/plans/<week>/<id>.md` (the plan sheet numbers, a Hebrew product page draft with the distance-selling disclosures and the 14-day cancellation text, three video scripts, a caption) and one line for the rest; `report --week`; commit and push `shop-bot/state shop-bot/reports`; one short Hebrew line to the owner (not 23:00-08:00).
- `slots/daily.md` (daily 09:00 Israel): sync; `grade`; if anything matured, `gate`; commit and push; silent unless the gate became ready.

- [ ] **Step 1: Write the failing tests**: `test_slots_name_only_existing_commands` (every `python3 -m shopbot <cmd>` in the slot files is a command of `__main__`), `test_no_slot_or_fixture_leaks` (no `session_`, `trig_`, `env_` id with a digit, no email address, no ntfy topic in `slots/`, `prompts/`, `tests/fixtures/`), `test_weekly_slot_never_shows_controls_to_the_picker`.
- [ ] **Step 2: Run** - Expected: FAIL.
- [ ] **Step 3: Write** the three files.
- [ ] **Step 4: Run** the whole suite - Expected: `OK`.
- [ ] **Step 5: Commit** message `shop-bot: session rules and the weekly and daily prompts`.

### Task 10: Pilot start (OPS: controller, then owner)

- [ ] **Step 1:** Final review of the whole branch by one adversarial reviewer on `claude-opus-5-5` (the `git stash` ban verbatim in its prompt). Must-fix goes back to its task.
- [ ] **Step 2:** In the controller's session, run one live cycle by hand for this week: `pool`, pick (as the weekly slot says), `report`. Record in the log whether AliExpress and Zap were readable, how many products the pool held, and the run's page count. If AliExpress is unreadable, tell the owner it is time for his free AliExpress affiliate account (his answer of 2026-11-29); the API reader is then planned as its own task.
- [ ] **Step 3:** Ask the owner, in one Hebrew message, to start a new cloud session for the shop bot (name it as he likes) on this repository. Then create the two scheduled tasks in that session from `slots/weekly.md` and `slots/daily.md` on his word.
- [ ] **Step 4:** After 2 pilot weeks: compute the controls' hit rate under each Zap reading, choose the reading and `n_per_group = min(sample_size(p0, 2.0, 0.05, 0.8), cap_weeks x picks_max)`, run `register`, and show the frozen numbers to the owner in one Hebrew message before the first counted week.

Deferred, not in this plan: Google Trends Israel (context only in spec 5.2; no official free API); the AliExpress affiliate API (only if the pilot needs it); Stage 2 tooling (spec 7a).
