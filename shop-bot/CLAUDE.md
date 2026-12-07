# Shop bot - rules for every Claude session working in `shop-bot/`

This folder is a self-contained project that lives inside the OmniRoute fork only for convenience, beside
`ai-trader/`. The OmniRoute rules (worktrees, release freeze, Node quality gates) do NOT apply to work inside
`shop-bot/`; these do. The design is `research/specs/2026-11-29-shop-bot-design.md`; every number is in
`config.json`.

## 1. Stage 1 only, and it costs 0 ILS

The bot runs a paper store: it picks products, draws controls, and grades both at day 28. Paper money only
("כסף נייר"). Until the Stage 1 gate has passed AND the owner has said so in his own words:

- no account is created, anywhere, and Claude never signs in anywhere;
- Claude never types a password, a verification code or payment details;
- no payment, no order, no paid tool, no paid image or video generation;
- no post, no upload and no message to anyone but the owner;
- no store, no supplier contact, no advertising.

A gate that passed is a result to report, not a permission. The next stage starts on the owner's word only.

## 2. The repository is public

No account id, token, store login, address, phone, email address or customer data in any tracked file, fixture,
report, plan or log. No session id, scheduled-task id, environment id or push topic either. A page draft that needs
the seller's details carries a placeholder (`[שם העוסק]`, `[מספר עוסק]`, `[כתובת]`, `[טלפון]`), never a real value.
Keys live only in environment variables or the environment's network secrets, and are never printed.

## 3. AliExpress and Zap reads

- All reads go through the bot's commands (`python3 -m shopbot pool --week <week>`, `python3 -m shopbot grade`).
  A session never fetches an AliExpress page by hand, with a browser, a web tool or curl.
- Only `/w/` search pages are read. Never `/search/*` or `/api/*`. Never fetch an `/item/` page: from the cloud
  it sits behind a bot check. An `/item/` address may be written in a plan as the supplier link; it is not opened.
- Never try to get round a bot check, a captcha or a login page: no other user agent, no cookies, no proxy, no
  retry loop. Such a page is "data unreadable" (exit 3): nothing is recorded, and the next run tries again.
- At most config `max_pages_per_week` pages a week, config `min_seconds_between_requests` apart, a generic user
  agent, robots.txt checked once per run. The commands keep these limits; do not run them in a loop.
- Zap is read through its public MCP server, read-only, with no sign-in.

## 4. The picker

- The picker is Claude in the shop session on `claude-opus-5-5`, driven by `prompts/picker.md` and nothing else.
- The picker is given the week's pool file, `state/pool/<week>.jsonl`, and the prompt file. The picker never sees
  the controls: the controls are drawn by `python3 -m shopbot pick --week <week> --ids <ids>` after the ids are
  given, and no session opens `state/picks.jsonl`, the grades or a report before the week's picks are recorded.
- The picker prompt `prompts/picker.md` is frozen after the registration. Stage 1 has one count and no second
  one: a change needs the owner's word and a new plan task, and the weeks picked after a change are recorded but
  not counted. The report and the weekly owner line say which weeks were recorded but not counted, and why.
- A week picked on another model is recorded with `--model <model>` (the full id), so the gate is read with and
  without it.
- The hit definition, the gate, the pool rules and the registration are frozen. The gate is read once.

### Registration (once, after the pilot)

- `register` is run once, after the pilot, by the controller, never by a scheduled slot, and the frozen numbers
  are shown to the owner before the first counted week.
- The size of each group comes from `size_for_power` and `gate_power` (in `shopbot/gate.py`): the exact power of
  the full gate rule, the observed pick rate at least 2x the controls' AND Fisher's p under alpha, never from
  `sample_size` alone: that one sizes a plain test of two rates, and under the full rule a true 2x edge passes
  only about half the time at any size.
- The owner chooses, before the first counted week, between keeping the observed-2x rule, sized for 80% power at
  a true 3x edge, and keeping the 2x target with a relaxed observed condition. The controller shows him the exact
  power at a true 2x and a true 3x edge and asks it as one question; the choice is his.

## 5. Commands and their answers

`python3 -m shopbot pool --week <week>`, `python3 -m shopbot pick --week <week> --ids <ids>`,
`python3 -m shopbot plan-sheet --week <week> --id <id>`, `python3 -m shopbot report --week <week>`,
`python3 -m shopbot grade`, `python3 -m shopbot gate`. `<week>` is the date of the week's Sunday, YYYY-MM-DD.

Exit 0: done. Exit 2: refused, with nothing written (the Hebrew line on stderr says why). Exit 3: data unreadable
or a torn journal, with nothing recorded. Never edit a journal under `state/` by hand to get past a refusal, and
never record a miss, a zero or an empty pool in place of data that could not be read.

## 6. Talking to the owner

- Reports and every line to the owner are in short plain Hebrew, ledger voice, no exclamation marks, and say
  "כסף נייר" wherever money is meant.
- One question per message, with options (א / ב / ג) and a recommendation.
- No push to the owner between 23:00 and 08:00 Israel time.
- Every number in a report cites its file; an estimate is never shown as a measurement. AliExpress "sold" counts
  are global, rounded floors: a hit is evidence of demand, not proof of Israeli demand.

## 7. Git

- `git stash` / `git stash pop` are banned anywhere, in any form, including inside subagents (put this line
  verbatim in every subagent prompt that touches git).
- Sync is `git fetch` then `git merge --no-edit`. Never rebase, never force-push, never rewrite history, never
  discard files. Never leave a merge in progress: `git merge --abort` discards nothing.
- A slot commits only `shop-bot/state` and `shop-bot/reports`. No AI attribution line in a commit.
- Tests: `python3 -m unittest discover -s tests`, from `shop-bot/`. They never touch the network.

## 8. Models

Every model is named by its full id, never by an alias. Since the owner's order of 2026-12-06 everything runs on
`claude-opus-5-5`: builders, reviewers and checkers (separate agents), and the picker.
