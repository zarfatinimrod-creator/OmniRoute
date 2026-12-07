"""Command line: python3 -m puzzle_shorts <verify|render|render-all|frames> ..."""

from __future__ import annotations

import argparse
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from . import render as R
from .schema import ScriptError, load_script
from .timeline import DEFAULT_END_CARD, END_CARDS, TimelineError
from .tts import KokoroTTS, TTSError
from .verify import PuzzleError, verify

ROOT = Path(__file__).resolve().parent.parent


def check_batch(scripts: list[dict]) -> list[str]:
    """Rules across a batch: no repeated puzzle, never the same format twice in a row."""
    problems, seen = [], {}
    ordered = sorted(scripts, key=lambda s: s["number"])
    for prev, cur in zip(ordered, ordered[1:]):
        if prev["format"] == cur["format"]:
            problems.append(f"{prev['id']} and {cur['id']} are both '{cur['format']}' in a row")
        if prev["number"] == cur["number"]:
            problems.append(f"{prev['id']} and {cur['id']} share episode number {cur['number']}")
    for s in ordered:
        mark = verify(s)["fingerprint"]
        if mark in seen:
            problems.append(f"{s['id']} repeats the puzzle of {seen[mark]}")
        seen[mark] = s["id"]
    return problems


def _scripts(folder) -> list[Path]:
    found = sorted(Path(folder).glob("*.json"))
    if not found:
        raise ScriptError(f"no scripts (*.json) in {folder}")
    return found


def _config(args) -> dict:
    cfg = R.load_config(args.config)
    if getattr(args, "channel_name", None):
        cfg["channel_name"] = args.channel_name
    if getattr(args, "end_card", None):
        cfg["end_card"] = args.end_card
    if getattr(args, "font_dir", None):
        cfg["font_dir"] = args.font_dir
    return cfg


def _tts(args, cfg, work: Path) -> KokoroTTS:
    return KokoroTTS(args.model_dir, voice=args.voice or cfg.get("voice", "af_heart"),
                     speed=args.speed or cfg.get("speed", 1.0), cache_dir=work / "tts")


def cmd_verify(args) -> int:
    scripts = [load_script(p) for p in _scripts(args.scripts)]
    for s in scripts:
        v = verify(s)
        print(f"ok  {s['id']:<24} {s['format']:<12} {s['difficulty']:<7} answer {v['answer']!r}"
              f"  fingerprint {v['fingerprint']}")
    problems = check_batch(scripts)
    for line in problems:
        print("PROBLEM:", line)
    return 1 if problems else 0


def cmd_render(args) -> int:
    cfg = _config(args)
    work = Path(args.work_dir) if args.work_dir else Path(args.out) / ".work"
    tts = _tts(args, cfg, work)
    R.write_folder_note(args.out, cfg.get("end_card", DEFAULT_END_CARD))
    if args.command == "render":
        R.render(args.script, args.out, cfg, tts, work)
        return 0
    paths = _scripts(args.scripts)
    problems = check_batch([load_script(p) for p in paths])
    if problems:
        print("\n".join("PROBLEM: " + line for line in problems))
        return 1
    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        list(pool.map(lambda p: R.render(p, args.out, cfg, tts, work), paths))
    return 0


def cmd_frames(args) -> int:
    cfg = _config(args)
    work = Path(args.work_dir) if args.work_dir else Path(args.out) / ".work"
    p = R.plan(args.script, cfg, _tts(args, cfg, work))
    fps, last = p["timeline"]["fps"], p["timeline"]["frames"] - 1
    numbers = [min(last, max(0, round(float(t) * fps))) for t in args.at.split(",")]
    for frame, digest in R.frames_to_png(p["payload"], work, numbers, Path(args.out)).items():
        print(f"frame {frame}: md5 {digest}")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="puzzle_shorts", description=__doc__)
    sub = ap.add_subparsers(dest="command", required=True)

    def common(p, needs_out=True):
        p.add_argument("--config", help="config.json (default: the one next to the package)")
        if needs_out:
            p.add_argument("--out", required=True, help="output folder (outside the repository)")
            p.add_argument("--work-dir", help="scratch folder (default: <out>/.work)")
            p.add_argument("--model-dir", help="folder with the Kokoro model files "
                                               "(or set PUZZLE_SHORTS_MODEL_DIR)")
            p.add_argument("--font-dir", help=f"folder with Inter .otf files "
                                              f"(default {R.DEFAULT_FONT_DIR})")
            p.add_argument("--channel-name", help="overrides config.json")
            p.add_argument("--end-card", choices=sorted(END_CARDS), help="overrides config.json")
            p.add_argument("--voice")
            p.add_argument("--speed", type=float)

    v = sub.add_parser("verify", help="check every script and the batch rules; renders nothing")
    v.add_argument("--scripts", default=str(ROOT / "scripts"))
    v.set_defaults(fn=cmd_verify)
    r = sub.add_parser("render", help="render one script to <out>/<id>.mp4")
    r.add_argument("--script", required=True)
    common(r)
    r.set_defaults(fn=cmd_render)
    ra = sub.add_parser("render-all", help="render every script in a folder")
    ra.add_argument("--scripts", default=str(ROOT / "scripts"))
    ra.add_argument("--jobs", type=int, default=2, help="videos rendered at the same time")
    common(ra)
    ra.set_defaults(fn=cmd_render)
    f = sub.add_parser("frames", help="save single frames as PNG, to look at before encoding")
    f.add_argument("--script", required=True)
    f.add_argument("--at", required=True, help="times in seconds, comma separated")
    common(f)
    f.set_defaults(fn=cmd_frames)

    args = ap.parse_args(argv)
    try:
        return args.fn(args)
    except (ScriptError, PuzzleError, TimelineError, TTSError, R.RenderError) as exc:
        print(f"STOPPED: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
