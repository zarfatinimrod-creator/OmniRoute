"""Command line: python3 -m hebsvc <group> <command> ...  (run with no arguments for help)."""

from __future__ import annotations

import argparse
import json
import sys

from . import office_rtl, sheet, srt, strings


def _srt_check(a) -> int:
    cues = srt.read_srt(a.file)
    issues = srt.validate(cues, a.max_chars, a.max_lines, a.max_cps)
    for i in issues:
        print(i)
    errors = sum(1 for i in issues if i.level == "error")
    print(f"{len(cues)} cues, {errors} errors, {len(issues) - errors} warnings")
    return 1 if errors else 0


def _srt_sheet(a) -> int:
    cues = srt.read_srt(a.file)
    sheet.write_rows(a.out, srt.to_rows(cues), extra=["start", "end"])
    print(f"wrote {len(cues)} rows to {a.out}")
    return 0


def _srt_merge(a) -> int:
    cues = srt.read_srt(a.file)
    targets = srt.targets_from_rows(cues, sheet.read_rows(a.sheet))
    out = srt.merge_translation(cues, targets, wrap=not a.no_wrap, rtl=not a.no_rtl_fix)
    assert srt.same_timing(cues, out)
    srt.write_srt(a.out, out, crlf=a.crlf)
    issues = srt.validate(out)
    for i in issues:
        print(i)
    print(f"wrote {a.out}: {len(out)} cues, every timecode kept, {len(issues)} notes")
    return 0


def _srt_simple(fn):
    def run(a) -> int:
        cues = srt.read_srt(a.file)
        out = fn(cues, a)
        srt.write_srt(a.out, out, crlf=getattr(a, "crlf", False))
        print(f"wrote {a.out}: {len(out)} cues")
        return 0
    return run


def _office_fix(a) -> int:
    rep = office_rtl.repair(a.input, a.output)
    print(rep.to_text())
    if a.report:
        with open(a.report, "w", encoding="utf-8") as f:
            f.write(rep.to_json())
    return 0 if rep.text_unchanged else 2


def _strings_extract(a) -> int:
    entries = strings.extract(a.file)
    sheet.write_rows(a.out, strings.to_rows(entries))
    print(f"wrote {len(entries)} strings to {a.out}")
    return 0


def _strings_check(a) -> int:
    rows = sheet.read_rows(a.sheet)
    bad = 0
    for r in strings.check_rows(rows):
        if not r.ok or r.warnings:
            print(r)
        bad += 0 if r.ok else 1
    print(f"{len(rows)} rows, {bad} with placeholder problems")
    return 1 if bad else 0


def _strings_insert(a) -> int:
    rows = sheet.read_rows(a.sheet)
    problems = [r for r in strings.check_rows(rows) if not r.ok]
    if problems and not a.force:
        for r in problems:
            print(r)
        print("not written: fix the placeholders above or pass --force")
        return 1
    n = strings.insert(a.template, {r["key"]: r.get("target", "") for r in rows}, a.out)
    print(f"wrote {a.out}: {n} values replaced")
    return 0


def _transcribe(a) -> int:
    from . import transcribe

    if a.model == transcribe.DEFAULT_MODEL and not transcribe.model_host_reachable():
        print("huggingface.co is not reachable: using the cached model if there is one")
    cues, meta = transcribe.transcribe(a.audio, language=a.language, model_name=a.model)
    srt.write_srt(a.out, cues)
    print(json.dumps(meta, ensure_ascii=False))
    print(f"wrote {a.out}: {len(cues)} cues (a draft: listen and correct it)")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="python3 -m hebsvc", description=__doc__)
    g = p.add_subparsers(dest="group", required=True)

    s = g.add_parser("srt", help="subtitle files").add_subparsers(dest="cmd", required=True)
    c = s.add_parser("check", help="validate line length, line count, reading speed, timing, RTL marks")
    c.add_argument("file")
    c.add_argument("--max-chars", type=int, default=srt.MAX_CHARS)
    c.add_argument("--max-lines", type=int, default=srt.MAX_LINES)
    c.add_argument("--max-cps", type=float, default=srt.MAX_CPS)
    c.set_defaults(func=_srt_check)
    c = s.add_parser("sheet", help="export cues to a CSV translation sheet")
    c.add_argument("file")
    c.add_argument("out")
    c.set_defaults(func=_srt_sheet)
    c = s.add_parser("merge", help="merge a filled sheet back, keeping every timecode")
    c.add_argument("file")
    c.add_argument("sheet")
    c.add_argument("out")
    c.add_argument("--no-wrap", action="store_true")
    c.add_argument("--no-rtl-fix", action="store_true")
    c.add_argument("--crlf", action="store_true")
    c.set_defaults(func=_srt_merge)
    for name, helptext, fn, extra in [
        ("renumber", "renumber cues 1..n", lambda cues, a: srt.renumber(cues), []),
        ("rtl-fix", "add RLM marks to Hebrew lines", lambda cues, a: srt.rtl_fix(cues), []),
        ("regroup", "join short caption fragments into readable cues", lambda cues, a: srt.regroup(cues), []),
        ("shift", "move every cue by MS milliseconds", lambda cues, a: srt.shift(cues, a.ms), [("ms", int)]),
        ("cut", "keep an excerpt START_MS..END_MS and move it to zero",
         lambda cues, a: srt.cut(cues, a.start_ms, a.end_ms), [("start_ms", int), ("end_ms", int)]),
    ]:
        c = s.add_parser(name, help=helptext)
        c.add_argument("file")
        c.add_argument("out")
        for arg, typ in extra:
            c.add_argument(arg, type=typ)
        c.set_defaults(func=_srt_simple(fn))

    o = g.add_parser("office", help="Word / PowerPoint").add_subparsers(dest="cmd", required=True)
    c = o.add_parser("fix", help="repair right-to-left direction and alignment, report every change")
    c.add_argument("input")
    c.add_argument("output")
    c.add_argument("--report", help="also write the report as JSON here")
    c.set_defaults(func=_office_fix)

    t = g.add_parser("strings", help="app string files").add_subparsers(dest="cmd", required=True)
    c = t.add_parser("extract", help="JSON / strings.xml / .strings -> CSV sheet")
    c.add_argument("file")
    c.add_argument("out")
    c.set_defaults(func=_strings_extract)
    c = t.add_parser("check", help="check placeholders, tags and escapes in a filled sheet")
    c.add_argument("sheet")
    c.set_defaults(func=_strings_check)
    c = t.add_parser("insert", help="write a translated file from the template and a filled sheet")
    c.add_argument("template")
    c.add_argument("sheet")
    c.add_argument("out")
    c.add_argument("--force", action="store_true", help="write even if placeholders do not match")
    c.set_defaults(func=_strings_insert)

    c = g.add_parser("transcribe", help="speech to a draft SRT (faster-whisper, CPU)")
    c.add_argument("audio")
    c.add_argument("out")
    c.add_argument("--language", default="he")
    c.add_argument("--model", default="ivrit-ai/whisper-large-v3-turbo-ct2")
    c.set_defaults(func=_transcribe)
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except (srt.SrtError, srt.MergeError, ValueError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
