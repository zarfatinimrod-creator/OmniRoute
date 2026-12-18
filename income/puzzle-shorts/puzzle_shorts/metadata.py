"""The upload text that sits next to each video: title, description, hashtags, pinned comment."""

from __future__ import annotations

import re

from .timeline import DEFAULT_END_CARD

FORMAT_NAMES = {"sequence": "Number sequence", "matchstick": "Matchstick equation",
                "odd_one_out": "Odd one out", "logic": "Logic riddle",
                "grid": "Pattern grid", "balance": "Balance scale"}
FORMAT_TAGS = {"sequence": "#numbersequence", "matchstick": "#matchstickpuzzle",
               "odd_one_out": "#oddoneout", "logic": "#logicriddle",
               "grid": "#patternpuzzle", "balance": "#mathpuzzle"}
VOICE_LINE = "Narration: synthetic voice (Kokoro TTS). Puzzles written and checked by the channel."
PINNED = "What did you get before the reveal? Reply with your answer and how long it took."
_STAT = re.compile(r"\d+\s?%")
# "New puzzle every day", "a riddle tomorrow", "daily puzzles": a promise one missed upload breaks.
_SCHEDULE = re.compile(r"\b(?:puzzles?|riddles?|videos?|uploads?|shorts?) (?:every ?day|each day|daily|"
                       r"tomorrow|every (?:morning|evening|night|week))\b"
                       r"|\b(?:daily|nightly|weekly) (?:puzzles?|riddles?|videos?|uploads?|shorts?)\b",
                       re.I)


class MetadataError(ValueError):
    pass


def hashtags(script: dict) -> list[str]:
    return ["#puzzle", "#brainteaser", FORMAT_TAGS[script["format"]], "#shorts"]


def build(script: dict, end_card: str = DEFAULT_END_CARD) -> str:
    title = script["title"].strip()
    tags = " ".join(hashtags(script))
    more = ("More puzzles on the channel. Puzzle books: link on our channel page."
            if end_card == "books" else "More puzzles on the channel.")
    text = "\n".join([
        f"TITLE: {title}",
        "DESCRIPTION:",
        script["teaser"].strip(),
        "Answer and explanation are in the video after the countdown.",
        more,
        VOICE_LINE,
        f"HASHTAGS: {tags}",
        f'PINNED COMMENT: "{PINNED}"',
        f"TIKTOK/REELS CAPTION: {title} {tags}",
        "",
    ])
    problems = check(text)
    if problems:
        raise MetadataError("; ".join(problems))
    return text


def check(text: str) -> list[str]:
    """The rules of the spec, section 5.4, as code.  Returns the problems found."""
    problems = []
    title = next((l[7:] for l in text.splitlines() if l.startswith("TITLE: ")), "")
    if not 1 <= len(title) <= 100:
        problems.append("title must be 1-100 characters")
    tag_line = next((l for l in text.splitlines() if l.startswith("HASHTAGS: ")), "")
    if not 3 <= len(re.findall(r"#\w+", tag_line)) <= 5:
        problems.append("3 to 5 hashtags are required")
    if VOICE_LINE not in text:
        problems.append("the synthetic-voice line is missing")
    if "PINNED COMMENT:" not in text:
        problems.append("the pinned comment is missing")
    if re.search(r"https?://|www\.|link in (the )?description|linked in the description",
                 text, re.I):
        problems.append("no URLs or 'link in the description': links in Shorts cannot be clicked")
    if _STAT.search(text):
        problems.append("no percentages: that would be an invented statistic")
    if _SCHEDULE.search(text):
        problems.append("no upload schedule ('every day', 'tomorrow'): a missed day makes it false")
    return problems
