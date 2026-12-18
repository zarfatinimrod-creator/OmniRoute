"""The session rules (CLAUDE.md) and the two scheduled prompts (slots/): they run only command
lines the CLI accepts, the public repository names no session, task, topic or address, the
weekly prompt shows the picker the pool and its prompt file, nothing else, and both prompts act
on every refusal and on the gate's first read in the words the commands print."""
import re
import shlex
import unittest
from pathlib import Path

from shopbot import __main__ as cli
from shopbot import gate, picks
from shopbot.config import ROOT, load_config

SLOTS = ROOT / "slots"
RULES = ROOT / "CLAUDE.md"
COMMAND = re.compile(r"`python3 -m shopbot ([^`]*)`")
PLACEHOLDERS = {"<week>": "2026-11-29", "<ids>": "1005001,1005002", "<id>": "1005001", "<model>": "claude-fable-5-2"}
LEAKS = (
    r"(session|trig|env)_(?=[A-Za-z0-9]*\d)[A-Za-z0-9]{6,}",  # an id has a digit in it; "session_context" is a word
    r"[A-Za-z0-9._-]+@[A-Za-z0-9-]+\.[a-z]{2,}",  # an email address
    r"ntfy\.sh/[A-Za-z0-9_-]+",  # a push topic
    r'"topic"\s*:\s*"',
)


def text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def commands(path: Path) -> list[list[str]]:
    """The arguments of every `python3 -m shopbot ...` line in the file, placeholders filled."""
    found = COMMAND.findall(text(path))
    if len(found) != text(path).count("python3 -m shopbot"):
        raise AssertionError(f"{path.name}: a shopbot command is not written as one `code span`")
    filled = []
    for line in found:
        for name, value in PLACEHOLDERS.items():
            line = line.replace(name, value)
        filled.append(shlex.split(line))
    return filled


class SlotsTest(unittest.TestCase):
    def test_slots_name_only_existing_commands(self):
        for path, expected in ((SLOTS / "weekly.md", ["pool", "pick", "plan-sheet", "report", "gate"]), (SLOTS / "daily.md", ["grade", "gate"])):
            ran = commands(path)
            for argv in ran:
                cli._parser().parse_args(argv)  # raises ValueError on an unknown command or flag
                self.assertNotIn("<", " ".join(argv), f"{path.name}: an unknown placeholder")
            self.assertEqual(list(dict.fromkeys(argv[0] for argv in ran)), expected, path.name)
        for argv in commands(RULES):
            cli._parser().parse_args(argv)

    def test_no_slot_or_fixture_leaks(self):
        self.assertEqual(sorted(p.name for p in SLOTS.glob("*.md")), ["daily.md", "weekly.md"])
        files = [RULES, *SLOTS.glob("*.md"), *(ROOT / "prompts").glob("*.md")]
        files += [p for p in (ROOT / "tests" / "fixtures").rglob("*") if p.is_file()]
        for path in files:
            self.assertEqual([pat for pat in LEAKS if re.search(pat, text(path))], [], path.name)

    def test_weekly_slot_never_shows_controls_to_the_picker(self):
        weekly = text(SLOTS / "weekly.md")
        before, pick, after = weekly.partition("`python3 -m shopbot pick ")
        self.assertTrue(pick, "the weekly prompt records the picks")
        # Until the picks are recorded the session opens the week's pool and the picker's prompt only.
        self.assertIn("state/pool/<week>.jsonl", before)
        self.assertIn(load_config()["picker"]["prompt"], before)
        for unseen in ("picks.jsonl", "grades.jsonl", "reports/", "shopbot report", "shopbot gate", "shopbot grade"):
            self.assertNotIn(unseen, before, f"shown to the picker before the picks are recorded: {unseen}")
        # The controls are drawn by the command, after the ids are given; the plans are for picks only.
        self.assertIn("plan-sheet", after)
        for rules in (weekly, text(RULES)):
            self.assertIn("never sees the controls", " ".join(rules.split()))  # whatever the line wrap

    def test_weekly_owner_lines_are_hebrew_and_end_with_paper_money(self):
        weekly = text(SLOTS / "weekly.md")
        spans = weekly.split("`")[1::2]  # the code spans: every second piece between backticks
        lines = [span for span in spans if span.startswith("החנות על הנייר")]
        self.assertEqual(lines.pop(), "החנות על הנייר: השער נקרא.", "the gate message opens so; its last words are checked with the gate")
        self.assertEqual(len(lines), 5, "pool unreadable (two), small pool, torn journal, the weekly line")
        for line in lines:
            self.assertTrue(line.endswith("כסף נייר"), line)
        notes = [span for span in spans if span.startswith(", ")]
        self.assertEqual(len(notes), 4, "the picks not recorded, plans put off, the repeats left out, the week not counted")
        for line in lines + notes:
            self.assertIsNone(re.search(r"[A-Za-z!]", re.sub(r"<\w+>|AliExpress|Shopify|Basic", "", line)), line)
        # An owner line carries the Hebrew of a command's line, never the English reason after its colon.
        self.assertIn("up to its colon; the English reason after the colon stays out", " ".join(weekly.split()))

    def test_weekly_slot_stops_on_a_pool_too_small_for_the_controls(self):
        weekly = " ".join(text(SLOTS / "weekly.md").split())
        line = "`החנות על הנייר, שבוע <week>: המאגר קטן מכדי להגריל ביקורת, דבר לא נרשם<notes>. כסף נייר`"
        # The stop depends on the pool's row count alone, and is decided before any id is chosen or recorded.
        stop = "Fewer rows than 2 x config `picks_min` (fewer than 30): the pool is too small to draw the controls; do not pick, run no pick command, nothing is recorded this week; skip step 4, and step 7's line is " + line
        self.assertIn(stop, weekly)
        self.assertEqual(2 * load_config()["picks_min"], 30)
        self.assertLess(weekly.index(stop), weekly.index("`python3 -m shopbot pick "))
        self.assertEqual(weekly.count(line), 1, "no exit code of pick sends the small-pool line")
        # A pool of 30 rows or more is never stopped by the refusal: the list is cut to half the pool.
        self.assertIn("Record at most half of the pool's rows, rounded down", weekly)
        # The words are the refusal's own (picks.record), so the prompt and the command cannot drift apart.
        self.assertIn("refused: the pool leaves", text(ROOT / "shopbot" / "picks.py"))
        self.assertIn('Exit 2 with "the pool leaves": the id list is longer than half the pool\'s rows', weekly)
        self.assertIn("record once more with the first ids of the same ranked list, as many as half the pool's rows", weekly)

    def test_weekly_slot_plans_the_recorded_picks_and_stops_on_a_refusal_it_does_not_name(self):
        weekly = " ".join(text(SLOTS / "weekly.md").split())
        step = weekly[weekly.index("3. Pick."):weekly.index("4. Plans")]
        after = step[step.index("`python3 -m shopbot pick "):]
        # Already recorded: the plans are for the rows the journal holds, not for a list chosen again.
        known = after[after.index('Exit 2 with "already recorded"'):after.index('Exit 2 with "the pool leaves"')]
        self.assertIn("choose no new ids and record nothing more", known)
        self.assertIn('take this week\'s rows of arm "pick" from `state/picks.jsonl`, by rank', known)
        self.assertIn("step 4 plans those ids and no other", known)
        # Every refusal the step names is one `picks.record` or the CLI can give, in its own words.
        named = re.findall(r'Exit 2 with ((?:"[^"]+"(?:, | or )?)+)', after)
        words = [word for group in named for word in re.findall(r'"([^"]+)"', group)]
        self.assertEqual(words, ["already recorded", "the pool leaves", "a week takes", "picked twice", "not in the pool of", "one product, one trial"])
        source = text(ROOT / "shopbot" / "picks.py")
        for word in words:
            self.assertIn(word, source)
        # Any other refusal (a torn line, no pool, no prompt file) ends the step: nothing more is recorded.
        self.assertIn("Any other exit 2 (for example a torn line): record nothing more, skip step 4", after)
        self.assertNotIn("Any other exit 2: fix", weekly)
        self.assertIn("has a torn line", source)
        self.assertIn("`, הבחירות לא נרשמו`", after)

    def test_weekly_slot_names_the_source_that_failed(self):
        weekly = " ".join(text(SLOTS / "weekly.md").split())
        step = weekly[weekly.index("2. Pool."):weekly.index("3. Pick.")]
        self.assertIn("`החנות על הנייר: <failed>, דבר לא נרשם. כסף נייר`", step)
        self.assertIn("`<failed>` is that line as it is, up to its colon", step)
        # The three lines the CLI can print with exit 3 of `pool`, each naming its source before the colon.
        main = text(ROOT / "shopbot" / "__main__.py")
        for source in ("שער הדולר של בנק ישראל לא נקרא", "הנתונים {SOURCES.get(args.command, '')}אינם קריאים", "יומן קרוע"):
            self.assertIn(f'print(f"{source}', main)
        self.assertEqual(cli.SOURCES["pool"], "מ-AliExpress ")
        # The affiliate account is for an AliExpress failure alone, never for the dollar rate or a journal.
        self.assertIn("Only when that line names AliExpress (not the dollar rate, not a journal)", step)
        self.assertEqual(weekly.count("חשבון השותפים"), 1)
        self.assertIn("`החנות על הנייר: <failed>, דבר לא נרשם. הגיע הזמן לחשבון השותפים החינמי של AliExpress, רק אתה פותח אותו. כסף נייר`", step)
        self.assertNotIn("הנתונים מ-AliExpress לא נקראו השבוע", weekly)  # no fixed line blames AliExpress for every exit 3

    def test_weekly_owner_line_reports_repeats_left_out_and_a_week_not_counted(self):
        weekly = " ".join(text(SLOTS / "weekly.md").split())
        step = weekly[weekly.index("7. The owner."):]
        report = text(ROOT / "shopbot" / "report.py")
        # The slot reads the report's own lines, so the words are checked against the code that prints them.
        for printed in ("הושמטו מהמאגר, נרשמו כבר בשבוע קודם:", "שבועות שנרשמו ולא נספרים:"):
            self.assertIn(printed, report)
            self.assertIn(f"`{printed}`", step)
        self.assertIn("`, <left> הושמטו מהמאגר כי נרשמו בשבוע קודם`", step)
        self.assertIn("`, השבוע נרשם ולא נספר: <reason>`", step)
        self.assertIn("`<reason>` as the report prints it", step)

    def test_both_slots_send_the_gate_message_on_its_first_read_and_propose_stage_2_on_a_pass(self):
        weekly, daily = (" ".join(text(SLOTS / name).split()) for name in ("weekly.md", "daily.md"))
        # The weekly slot's report can be the gate's first read: the file is looked for before it and after.
        step = weekly[weekly.index("5. Report."):weekly.index("6. Commit")]
        self.assertLess(step.index("note whether `state/gate.json` exists"), step.index("`python3 -m shopbot report "))
        self.assertIn("did not exist before the command and exists after it", step)
        self.assertIn("`python3 -m shopbot gate`", step)
        proposals = []
        for slot in (weekly, daily):
            start = slot.index("The gate message.")
            message = slot[start:slot.index("A gate that passed is a result, not a permission", start)]
            self.assertIn("`החנות על הנייר: השער נקרא.`", message)
            self.assertIn("`השער: עבר`", message)  # the pass is read off the line the command prints
            proposal = re.findall(r"`(השער עבר\.[^`]*)`", message)
            self.assertEqual(len(proposal), 1, "one question")
            proposals += proposal
            self.assertIn("buy nothing, open nothing", slot[start:])
        self.assertIn("השער: {'עבר' if status['passed'] else 'לא עבר'}", text(ROOT / "shopbot" / "report.py"))
        self.assertEqual(proposals[0], proposals[1], "both slots send the same proposal")
        proposal = proposals[0]
        self.assertEqual(proposal.count("?"), 1, "one question")
        for option in ("א. ", "ב. ", "ג. ", "המלצה: "):
            self.assertEqual(proposal.count(option), 1, option)
        self.assertLess(proposal.index("ג. "), proposal.index("המלצה: "))
        # The Stage 2 costs as spec section 6 states them.
        for cost in ("Shopify: 3 ימים חינם, אחר כך 1 דולר לחודש למשך 3 חודשים, אחר כך Basic ב-39 דולר לחודש", 'סליקה ישראלית: כ-59 ש"ח לחודש ועוד עמלה על כל מכירה', "בדיקת רואה חשבון ועורך דין לפני כל מכירה"):
            self.assertIn(cost, proposal)
        self.assertTrue(proposal.endswith("כסף נייר"))
        self.assertIsNone(re.search(r"[A-Za-z!]", re.sub(r"Shopify|Basic", "", proposal)), proposal)

    def test_rules_freeze_the_picker_prompt_and_size_the_gate_by_its_full_rule(self):
        rules = " ".join(text(RULES).split())
        self.assertIn("`prompts/picker.md` is frozen after the registration", rules)
        self.assertEqual(load_config()["picker"]["prompt"], "prompts/picker.md")
        self.assertIn("a change needs the owner's word and a new plan task", rules)
        self.assertIn("recorded but not counted", rules)
        self.assertNotIn("restarts the count from zero", rules)  # no second count in Stage 1
        start = rules.index("### Registration")
        section = rules[start:rules.index("## 5.", start)]
        for name in ("size_for_power", "gate_power", "sample_size"):
            self.assertIn(f"`{name}`", section)
            self.assertTrue(callable(getattr(gate, name)), name)
        self.assertIn("never from `sample_size` alone", section)
        self.assertIn("before the first counted week", section)
        self.assertIn("keeping the observed-2x rule, sized for 80% power at a true 3x edge", section)
        self.assertIn("keeping the 2x target with a relaxed observed condition", section)
        self.assertEqual((load_config()["gate"]["ratio"], load_config()["gate"]["power"]), (2.0, 0.8))

    def test_half_the_pool_always_leaves_enough_controls(self):
        # The slot's rule: 35 rows and 20 ids leave 15 controls (refused), 17 ids leave 18 (recorded).
        pool = [{"product_id": str(n), "sold_band": ("<10", "10-25", "75+")[n % 3], "price_band": ("<10", "10-25")[n % 2], "page": 1 + n % 4} for n in range(35)]
        ids = [row["product_id"] for row in pool]
        self.assertEqual(len(picks.draw_controls(pool, set(ids[:20]), 20, "2026-11-29")), 15)
        for rows in range(30, 36):
            for n in range(15, rows // 2 + 1):
                self.assertEqual(len(picks.draw_controls(pool[:rows], set(ids[:n]), n, "2026-11-29")), n, (rows, n))

    def test_daily_slot_reads_the_exit_codes_of_grade_as_they_are(self):
        daily = " ".join(text(SLOTS / "daily.md").split())
        step = daily[daily.index("2. Grade."):daily.index("3. Gate.")]
        self.assertIn("Exit 0", step)
        self.assertIn("`grade_retry_days`", step)
        self.assertIn('"unreadable"', step)
        self.assertIn("Exit 3: a journal is torn", step)
        self.assertIn("steps 4-5", step)
        self.assertNotIn("Exit 3 (data unreadable", step)
        self.assertIn("never record a miss by hand", step)
        self.assertIn("never run it a second time today", step)


if __name__ == "__main__":
    unittest.main()
