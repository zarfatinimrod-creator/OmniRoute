"""Script (JSON) checker: rejects a bad script with a message a person can act on."""

from __future__ import annotations

import json
import re
from pathlib import Path

from . import captions
from .verify import VERIFIERS

DIFFICULTIES = ("easy", "medium", "hard")
MAX_WORDS_PER_LINE = 8
# Hooks such as "only 1% can solve this" are invented statistics: never allowed.
_BANNED = (
    (re.compile(r"\d+\s?%"), "a percentage (invented statistic)"),
    (re.compile(r"\b(?:genius|geniuses|iq)\b", re.I), "an intelligence claim"),
    (re.compile(r"https?://|www\.", re.I), "a URL (links in Shorts cannot be clicked)"),
    (re.compile(r"\b(?:nobody|no one|most people) (?:can|will|gets?)\b", re.I),
     "a made-up claim about other viewers"),
)


class ScriptError(ValueError):
    pass


def line_text(line) -> str:
    return line if isinstance(line, str) else line["text"]


def _check_line(where: str, line, errors: list[str]) -> None:
    if isinstance(line, str):
        text = line
    elif isinstance(line, dict) and isinstance(line.get("text"), str):
        text = line["text"]
        extra = set(line) - {"text", "say", "cue", "step"}
        if extra:
            errors.append(f"{where}: unknown keys {sorted(extra)}")
        if "step" in line and not (isinstance(line["step"], int) and line["step"] >= 1):
            errors.append(f"{where}: 'step' must be a whole number from 1")
    else:
        errors.append(f"{where}: must be a string or an object with 'text'")
        return
    words = text.split()
    if not 1 <= len(words) <= MAX_WORDS_PER_LINE:
        errors.append(f"{where}: {len(words)} words; keep each spoken line to "
                      f"1-{MAX_WORDS_PER_LINE} words so captions stay in time ({text!r})")
    elif len(captions.chunk(words)) > 1:
        errors.append(f"{where}: too long for one caption (2 lines of "
                      f"{captions.MAX_LINE_CHARS} characters): {text!r}")


def _all_text(script: dict) -> list[tuple[str, str]]:
    out = [(k, script[k]) for k in ("headline", "hook", "title", "teaser", "answer_display",
                                    "answer_say") if isinstance(script.get(k), str)]
    for key in ("question_lines", "explanation_lines"):
        for i, line in enumerate(script.get(key) or []):
            if isinstance(line, (str, dict)):
                try:
                    out.append((f"{key}[{i}]", line_text(line)))
                except (KeyError, TypeError):
                    pass
    return out


def validate(script: dict) -> list[str]:
    """All problems found, as plain sentences. An empty list means the script is usable."""
    errors: list[str] = []
    if not isinstance(script, dict):
        return ["the script must be a JSON object"]

    def need(key, kind, test=None, hint=""):
        if key not in script:
            errors.append(f"missing '{key}'{hint}")
            return False
        if not isinstance(script[key], kind) or isinstance(script[key], bool) and kind is int:
            errors.append(f"'{key}' has the wrong type{hint}")
            return False
        if test and not test(script[key]):
            errors.append(f"'{key}' is out of range{hint}")
            return False
        return True

    need("id", str, lambda v: re.fullmatch(r"[a-z0-9][a-z0-9-]{2,40}", v),
         " (lower-case letters, digits and dashes)")
    need("number", int, lambda v: 1 <= v <= 9999, " (episode number, 1-9999)")
    need("format", str, lambda v: v in VERIFIERS, f" (one of {sorted(VERIFIERS)})")
    need("difficulty", str, lambda v: v in DIFFICULTIES, f" (one of {DIFFICULTIES})")
    need("headline", str, lambda v: 3 <= len(v.replace("*", "").replace("|", " ")) <= 30,
         " (on-screen question, 3-30 characters; '|' breaks the line, *word* is accented)")
    need("hook", (str, dict), hint=" (the first spoken line)")
    need("question_lines", list, lambda v: 1 <= len(v) <= 6, " (1-6 spoken lines)")
    need("explanation_lines", list, lambda v: 2 <= len(v) <= 7, " (2-7 spoken lines)")
    need("puzzle", dict)
    need("countdown_s", int, lambda v: 5 <= v <= 10, " (5-10 seconds)")
    need("answer_display", str, lambda v: 1 <= len(v) <= 14, " (1-14 characters, drawn big)")
    need("seed", int)
    need("title", str, lambda v: 10 <= len(v) <= 100, " (10-100 characters)")
    need("teaser", str, lambda v: 10 <= len(v) <= 160, " (one line, 10-160 characters)")
    if "answer" not in script:
        errors.append("missing 'answer'")
    if "answer_say" in script and not isinstance(script["answer_say"], str):
        errors.append("'answer_say' must be a string")

    if "hook" in script:
        _check_line("hook", script["hook"], errors)
    if isinstance(script.get("answer_say"), str):
        _check_line("answer_say", script["answer_say"], errors)
    for key in ("question_lines", "explanation_lines"):
        if isinstance(script.get(key), list):
            for i, line in enumerate(script[key]):
                _check_line(f"{key}[{i}]", line, errors)
    if isinstance(script.get("explanation_lines"), list):
        steps = {l["step"] for l in script["explanation_lines"]
                 if isinstance(l, dict) and isinstance(l.get("step"), int)}
        if not 2 <= len(steps) <= 4:
            errors.append("explanation_lines: mark 2 to 4 visual steps with 'step' "
                          "(the reveal must teach, not only state the answer)")
        elif steps != set(range(1, len(steps) + 1)):
            errors.append("explanation_lines: steps must be numbered 1, 2, 3 ... without gaps")

    for where, text in _all_text(script):
        for pattern, why in _BANNED:
            if pattern.search(text):
                errors.append(f"{where}: contains {why}: {text!r}")
    return errors


def load_script(path) -> dict:
    path = Path(path)
    try:
        script = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ScriptError(f"{path.name}: not valid JSON ({exc})") from exc
    errors = validate(script)
    if errors:
        raise ScriptError(f"{path.name}: " + "; ".join(errors))
    return script
