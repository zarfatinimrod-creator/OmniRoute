#!/usr/bin/env python3
"""A machine "listen test": transcribe each finished video with a local speech
recogniser and compare it with what the script says.

    python3 tools/listen_check.py --out <folder> --scripts scripts [--model small]

Optional tool: needs faster-whisper (MIT) and a model that is ALREADY on this
computer (nothing is downloaded).  It reports, per video, how many script
words were heard and how far each line starts from its caption.  It does not
replace watching the video once before publishing.
"""

from __future__ import annotations

import argparse
import difflib
import json
import re
import subprocess
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from puzzle_shorts import captions, timeline  # noqa: E402
from puzzle_shorts.schema import load_script  # noqa: E402


def norm(text: str) -> list[str]:
    """Lower-case words with digits read out, so '65' and 'sixty-five' compare equal."""
    out = []
    for piece in re.findall(r"[A-Za-z']+|\d+", text.replace("-", " ")):
        if piece.isdigit():
            out += captions.number_words(int(piece)).replace("-", " ").split()
        else:
            out.append(piece.lower())
    return out


def audio_16k(media: Path) -> np.ndarray:
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(media), "-vn", "-ac", "1", "-ar",
                          "16000", "-f", "s16le", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, dtype="<i2").astype(np.float32) / 32768.0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--out", required=True)
    ap.add_argument("--scripts", default=str(ROOT / "scripts"))
    ap.add_argument("--model", default="small", help="faster-whisper model name or folder")
    ap.add_argument("--min-heard", type=float, default=0.9)
    args = ap.parse_args()
    from faster_whisper import WhisperModel
    model = WhisperModel(args.model, device="cpu", compute_type="int8", local_files_only=True)
    scripts = {s["id"]: s for s in map(load_script, sorted(Path(args.scripts).glob("*.json")))}
    worst = 1.0
    for mp4 in sorted(Path(args.out).glob("*.mp4")):
        record = json.loads(mp4.with_suffix(".verify.json").read_text())
        lines = timeline.narration(scripts[mp4.stem], record.get("end_card", "books"))
        want = [w for line in lines for w in norm(line["say"])]
        segments, _ = model.transcribe(audio_16k(mp4), language="en", word_timestamps=True,
                                       beam_size=5, condition_on_previous_text=False)
        heard_words = [(w.word, w.start) for seg in segments for w in seg.words]
        heard = [w for word, _ in heard_words for w in norm(word)]
        match = difflib.SequenceMatcher(a=want, b=heard, autojunk=False)
        same = sum(block.size for block in match.get_matching_blocks())
        ratio = same / max(1, len(want))
        worst = min(worst, ratio)
        # where each spoken line starts, as heard, against where its caption starts
        heard_at = [start for word, start in heard_words for _ in norm(word)]
        to_heard = {block.a + k: block.b + k for block in match.get_matching_blocks()
                    for k in range(block.size)}
        offsets, pos = [], 0
        for line in record.get("spoken", []):
            if pos in to_heard:
                offsets.append(heard_at[to_heard[pos]] - line["t0"])
            pos += len(norm(line["say"]))
        drift = max((abs(o) for o in offsets), default=0.0)
        missed = [" ".join(want[i1:i2]) + " -> " + (" ".join(heard[j1:j2]) or "(nothing)")
                  for tag, i1, i2, j1, j2 in match.get_opcodes() if tag in ("replace", "delete")]
        print(f"{'PASS' if ratio >= args.min_heard else 'FAIL'}  {mp4.stem}: heard {same} of "
              f"{len(want)} script words ({ratio:.0%}); line starts within {drift:.2f} s of the "
              f"captions ({len(offsets)} lines)" + (f"; differences: {missed}" if missed else ""))
    return 0 if worst >= args.min_heard else 1


if __name__ == "__main__":
    sys.exit(main())
