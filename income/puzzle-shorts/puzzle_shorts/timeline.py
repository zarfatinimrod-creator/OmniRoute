"""Timeline: where every spoken line, caption word, countdown tick and visual
step sits on the clock.  Pure arithmetic on the script and the measured length
of each voice clip, so it is easy to test and the page only has to draw."""

from __future__ import annotations

from . import captions
from .schema import line_text

FPS = 30
VOICE_LEAD = 0.15        # the first word starts this long after frame 0
GAP = 0.2                # silence between two spoken lines (spec: 0.15-0.25 s)
COUNTDOWN_LEAD = 0.35    # last question word -> countdown
ANSWER_LEAD = 0.55       # reveal chime -> the voice says the answer
REVEAL_HOLD = 0.7        # last explanation word -> end card
END_VOICE_LEAD = 0.45
END_TAIL = 0.45
END_MIN, END_MAX = 2.5, 3.5
HARD_MIN, HARD_MAX = 20.0, 45.0

# No end card promises an upload schedule ("every day", "tomorrow"): the owner uploads by
# hand, and one missed day would make the promise false.  "books" may only be published once
# the channel page really carries a book link, so "no-books" is the default everywhere.
END_CARDS = {
    "books": {"say": "Puzzle books: link on our channel page.",
              "lines": ["Puzzle books:", "link on our channel page"]},
    "no-books": {"say": "More puzzles on the channel.", "lines": ["More puzzles", "on the channel"]},
}
DEFAULT_END_CARD = "no-books"


class TimelineError(ValueError):
    pass


def narration(script: dict, end_card: str = DEFAULT_END_CARD) -> list[dict]:
    """The spoken lines in order, each with its display text and its TTS text."""
    if end_card not in END_CARDS:
        raise TimelineError(f"unknown end card {end_card!r}; use one of {sorted(END_CARDS)}")

    def item(section, line, index=0):
        text = line_text(line)
        extra = line if isinstance(line, dict) else {}
        return {"section": section, "index": index, "text": text,
                "say": extra.get("say") or captions.say_text(text),
                "cue": extra.get("cue"), "step": extra.get("step")}

    out = [item("hook", script["hook"])]
    out += [item("question", l, i) for i, l in enumerate(script["question_lines"])]
    out.append(item("answer", script.get("answer_say")
                    or f"The answer: {script['answer_display']}."))
    out += [item("explain", l, i) for i, l in enumerate(script["explanation_lines"])]
    out.append(item("end", {"text": END_CARDS[end_card]["say"]}))
    return out


def build(script: dict, lines: list[dict], durations: list[float], fps: int = FPS) -> dict:
    """``lines`` from narration(); ``durations`` = seconds of speech of each line."""
    if len(lines) != len(durations):
        raise TimelineError("one duration per spoken line is required")
    timed = []
    t = VOICE_LEAD
    phases = {}
    for line, dur in zip(lines, durations):
        section = line["section"]
        if section == "answer":
            countdown_t0 = t - GAP + COUNTDOWN_LEAD
            reveal_t0 = countdown_t0 + script["countdown_s"]
            phases["countdown"] = {"t0": countdown_t0, "t1": reveal_t0,
                                   "seconds": script["countdown_s"]}
            t = reveal_t0 + ANSWER_LEAD
        elif section == "end":
            end_t0 = t - GAP + REVEAL_HOLD
            t = end_t0 + END_VOICE_LEAD
            phases["end"] = {"t0": end_t0}
        pieces = line["text"].split()
        words = [{"text": piece, "t0": round(a, 4), "t1": round(b, 4)}
                 for piece, (a, b) in zip(pieces, captions.time_words(pieces, t, t + dur))]
        entry = dict(line, t0=round(t, 4), t1=round(t + dur, 4), words=words, chunks=[])
        if section != "end":  # the end card carries its own text
            for lines_idx in captions.chunk(pieces):
                first = lines_idx[0][0]
                entry["chunks"].append({"t0": words[first]["t0"], "lines": lines_idx})
        timed.append(entry)
        t += dur + GAP

    end = phases["end"]
    end_len = min(END_MAX, max(END_MIN, timed[-1]["t1"] - end["t0"] + END_TAIL))
    if timed[-1]["t1"] > end["t0"] + END_MAX:
        raise TimelineError("the end-card line is too long for a 3.5 s end card")
    frames = round((end["t0"] + end_len) * fps)
    duration = frames / fps
    end["t1"] = duration
    hook_t1 = timed[0]["t1"]
    phases["hook"] = {"t0": 0.0, "t1": hook_t1}
    phases["question"] = {"t0": hook_t1, "t1": phases["countdown"]["t0"]}
    phases["reveal"] = {"t0": phases["countdown"]["t1"], "t1": end["t0"]}
    if not HARD_MIN <= duration <= HARD_MAX:
        raise TimelineError(f"video would be {duration:.1f} s; the limits are "
                            f"{HARD_MIN:.0f}-{HARD_MAX:.0f} s. Change the script or countdown_s.")

    # A caption stays up until the next one starts, unless the pause is long.
    flat = [(entry, c) for entry in timed for c in entry["chunks"]]
    for i, (entry, c) in enumerate(flat):
        last_word = entry["words"][c["lines"][-1][-1]]["t1"]
        nxt = flat[i + 1][1]["t0"] if i + 1 < len(flat) else None
        c["t1"] = round(nxt if nxt is not None and nxt - last_word < 0.45 else last_word + 0.3, 4)
        c["t0"] = round(max(0.0, c["t0"] - 0.04), 4)
    if flat:
        flat[0][1]["t0"] = 0.0   # the hook's caption is already up in frame 0 (feed, thumbnail)

    steps, cues = {}, {}
    for entry in timed:
        if entry["step"] and str(entry["step"]) not in steps:
            steps[str(entry["step"])] = entry["t0"]
        if entry["cue"]:
            cues[entry["cue"]] = {"t0": entry["t0"], "t1": entry["t1"], "words": entry["words"]}

    cd = phases["countdown"]
    sfx = [{"t": 0.0, "name": "whoosh", "gain": 0.9}, {"t": 0.1, "name": "thud", "gain": 1.0},
           {"t": max(0.0, cd["t0"] - 0.12), "name": "whoosh", "gain": 0.6}]
    for k in range(cd["seconds"]):
        left = cd["seconds"] - k
        sfx.append({"t": cd["t0"] + k, "name": "tick_hi" if left <= 3 else "tick", "gain": 1.0})
    sfx.append({"t": cd["t1"], "name": "chime", "gain": 1.0})
    sfx += [{"t": max(0.0, ts - 0.06), "name": "pop", "gain": 0.7} for ts in steps.values()]
    sfx += [{"t": end["t0"], "name": "whoosh", "gain": 0.8},
            {"t": end["t0"] + 0.32, "name": "pop", "gain": 1.0}]
    for ev in sfx:
        ev["t"] = round(ev["t"], 4)

    return {"fps": fps, "frames": frames, "duration": round(duration, 4),
            "phases": {k: {kk: round(vv, 4) for kk, vv in v.items()} for k, v in phases.items()},
            "lines": timed, "steps": steps, "cues": cues, "sfx": sorted(sfx, key=lambda e: e["t"])}
