"""The session rules (CLAUDE.md) and the two scheduled prompts (slots/): they run only command
lines the CLI accepts, the public repository names no session, task, topic or address, and the
weekly prompt shows the picker the pool and its prompt file, nothing else."""
import re
import shlex
import unittest
from pathlib import Path

from shopbot import __main__ as cli
from shopbot import picks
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
        for path, expected in ((SLOTS / "weekly.md", ["pool", "pick", "plan-sheet", "report"]), (SLOTS / "daily.md", ["grade", "gate"])):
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
        lines = re.findall(r"`(החנות על הנייר[^`]*)`", weekly)
        self.assertEqual(len(lines), 4, "the pool-unreadable, small-pool and torn-journal lines and the weekly line")
        for line in lines:
            self.assertTrue(line.endswith("כסף נייר"), line)
            self.assertIsNone(re.search(r"[A-Za-z!]", re.sub(r"<\w+>|AliExpress", "", line)), line)
        self.assertNotIn("stderr line.", weekly)  # an owner line is never the command's error text

    def test_weekly_slot_stops_on_a_pool_too_small_for_the_controls(self):
        weekly = " ".join(text(SLOTS / "weekly.md").split())
        line = "`החנות על הנייר, שבוע <week>: המאגר קטן מכדי להגריל ביקורת, דבר לא נרשם. כסף נייר`"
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
