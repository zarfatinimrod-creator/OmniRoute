#!/usr/bin/env python3
"""Acceptance checks on a folder of finished videos.

    python3 tools/check_output.py --out <folder> [--expect 6] [--repo-hygiene]

Every line printed is PASS or FAIL.  The exit code is 0 only if all pass.
Needs ffmpeg and ffprobe.  Reads the files that render wrote next to each
video: <id>.txt, <id>.verify.json and <id>_sheet.png.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from puzzle_shorts import metadata, mp4atoms  # noqa: E402
from puzzle_shorts.render import FOLDER_NOTE, FOLDER_NOTES, measure_loudness  # noqa: E402

RESULTS: list[bool] = []


def report(ok: bool, what: str, detail: str = "") -> bool:
    RESULTS.append(bool(ok))
    print(f"{'PASS' if ok else 'FAIL'}  {what}" + (f"  [{detail}]" if detail else ""))
    return bool(ok)


def probe(path: Path, stream: str, entries: str) -> dict:
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", stream, "-show_entries",
                          f"stream={entries}", "-of", "json", str(path)],
                         capture_output=True, text=True, check=True).stdout
    return json.loads(out)["streams"][0]


def detect(path: Path, flt: str, audio: bool) -> str:
    cmd = ["ffmpeg", "-hide_banner", "-nostats", "-i", str(path)]
    cmd += ["-vn", "-af", flt] if audio else ["-an", "-vf", flt]
    return subprocess.run(cmd + ["-f", "null", "-"], capture_output=True, text=True).stderr


def check_video(mp4: Path) -> dict:
    name = mp4.stem
    v = probe(mp4, "v:0", "codec_name,profile,width,height,pix_fmt,r_frame_rate,field_order,"
                         "duration,nb_frames")
    want = {"codec_name": "h264", "profile": "High", "width": 1080, "height": 1920,
            "pix_fmt": "yuv420p", "r_frame_rate": "30/1", "field_order": "progressive"}
    got = {k: v.get(k) for k in want}
    report(got == want, f"{name}: video is H.264 High 1080x1920 yuv420p 30 fps progressive",
           "" if got == want else str(got))
    a = probe(mp4, "a:0", "codec_name,sample_rate,channels,duration")
    report(a["codec_name"] == "aac" and a["sample_rate"] == "48000" and a["channels"] in (1, 2),
           f"{name}: audio is AAC 48 kHz", f"{a['codec_name']} {a['sample_rate']} {a['channels']}ch")
    vd, ad = float(v["duration"]), float(a["duration"])
    report(20.0 <= vd <= 45.0, f"{name}: length 20-45 s", f"{vd:.2f} s")
    report(abs(vd - ad) < 0.1, f"{name}: video and audio lengths match", f"{vd:.3f} / {ad:.3f}")
    atoms = mp4atoms.summary(mp4)
    report(atoms["fast_start"], f"{name}: fast start (moov before mdat)", str(atoms["top_level"]))
    report(atoms["edit_lists"] == 0, f"{name}: no edit lists", f"{atoms['edit_lists']} elst")
    loud = measure_loudness(mp4)
    report(-16.0 <= loud["lufs"] <= -12.0, f"{name}: loudness -16..-12 LUFS", f"{loud['lufs']}")
    report(loud["true_peak"] <= -1.0, f"{name}: true peak <= -1 dBTP", f"{loud['true_peak']}")
    black = re.findall(r"black_start:([\d.]+)", detect(mp4, "blackdetect=d=0.5", audio=False))
    report(not black, f"{name}: no black stretch", ",".join(black))

    record_path = mp4.with_suffix(".verify.json")
    record = json.loads(record_path.read_text()) if record_path.is_file() else {}
    report(bool(record) and record.get("solution_count") == 1
           and record.get("solutions") == [record.get("answer")],
           f"{name}: verifier found exactly one solution, equal to the script's answer",
           str(record.get("answer")))
    quiet = [(float(s), float(e)) for s, e in re.findall(
        r"silence_start: ([\d.]+)[\s\S]*?silence_end: ([\d.]+)",
        detect(mp4, "silencedetect=n=-45dB:d=2", audio=True))]
    cd = record.get("phases", {}).get("countdown", {"t0": 0, "t1": 0})
    outside = [q for q in quiet if not (q[0] >= cd["t0"] - 0.5 and q[1] <= cd["t1"] + 0.5)]
    report(not outside, f"{name}: no silence over 2 s outside the countdown", str(outside or ""))

    txt = mp4.with_suffix(".txt")
    problems = metadata.check(txt.read_text(encoding="utf-8")) if txt.is_file() else ["missing"]
    report(not problems, f"{name}: upload text follows the rules", "; ".join(problems))
    if record.get("end_card") == "no-books":
        mentions = txt.is_file() and "book" in txt.read_text(encoding="utf-8").lower()
        report(not mentions, f"{name}: no-books upload text does not mention books")
    report((mp4.parent / f"{name}_sheet.png").is_file(), f"{name}: contact sheet exists")
    return record


def repo_hygiene() -> None:
    # the words are assembled from halves so that this file does not match itself
    words = ["api[_-]?k" "ey", "tok" "en", "sec" "ret", "@gm" "ail", "/tmp/cl" "aude", "scratch" "pad"]
    pattern = re.compile("(" + "|".join(words) + ")", re.I)
    media = {".mp4", ".wav", ".onnx", ".bin", ".otf", ".ttf", ".m4a", ".npy", ".png"}
    hits, stray = [], []
    for path in ROOT.rglob("*"):
        if not path.is_file() or "__pycache__" in path.parts:
            continue
        if path.suffix.lower() in media:
            stray.append(path.name)
            continue
        if path.name == "test_hygiene.py":
            continue  # the test holds the forbidden words as fixtures
        for n, line in enumerate(path.read_text(encoding="utf-8", errors="ignore").splitlines(), 1):
            if pattern.search(line):
                hits.append(f"{path.relative_to(ROOT)}:{n}")
    report(not hits, "repository: no credential, mail address or temp path", ", ".join(hits))
    report(not stray, "repository: no media, model or font file", ", ".join(stray))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--out", required=True)
    ap.add_argument("--expect", type=int, help="number of videos the folder must hold")
    ap.add_argument("--repo-hygiene", action="store_true")
    args = ap.parse_args()
    videos = sorted(Path(args.out).glob("*.mp4"))
    texts = sorted(p.stem for p in Path(args.out).glob("*.txt") if p.name != FOLDER_NOTE)
    if args.expect is not None:
        report(len(videos) == args.expect, f"batch: {args.expect} videos", str(len(videos)))
    report([v.stem for v in videos] == texts, "batch: every video has its upload text")
    records = [check_video(v) for v in videos]
    formats = [r.get("format") for r in records]
    marks = [r.get("fingerprint") for r in records]
    report(len(set(formats)) == min(len(formats), 6), "batch: formats differ across the batch",
           ", ".join(map(str, formats)))
    report(all(a != b for a, b in zip(formats, formats[1:])), "batch: no format twice in a row")
    report(len(set(marks)) == len(marks), "batch: no puzzle repeats")
    cards = {r.get("end_card") for r in records}
    note = Path(args.out) / FOLDER_NOTE
    report(len(cards) == 1 and note.is_file()
           and note.read_text(encoding="utf-8") == FOLDER_NOTES.get(next(iter(cards))),
           f"batch: one end card in the folder, and {FOLDER_NOTE} says whether to upload it",
           ", ".join(sorted(map(str, cards))))
    if args.repo_hygiene:
        repo_hygiene()
    print(f"\n{sum(RESULTS)} of {len(RESULTS)} checks passed")
    return 0 if all(RESULTS) else 1


if __name__ == "__main__":
    sys.exit(main())
