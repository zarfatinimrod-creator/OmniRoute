#!/usr/bin/env python3
"""Render one invitation order into the outputs its package pays for.

    python3 render.py --order order.json --out DIR [--proof] [--music FILE] [--template ID] [--only LIST]

The order's "package" picks the outputs: still -> status, chat, confirm; video -> video, confirm;
both -> all five. --only overrides that with an explicit list.
Outputs in DIR (prefix 'proof' with --proof, else 'final'):
    <prefix>_status_1080x1920.png      WhatsApp Status image
    <prefix>_chat_1080x1350.png        image for a chat message
    <prefix>_print_5x7in_bleed3mm.pdf  print file, 133 x 183.8 mm (5x7 in trim + 3 mm bleed), fonts embedded
    <prefix>_video_1080x1920.mp4       18 s H.264 animated Status video (no music unless --music)
    <prefix>_confirm.txt               Hebrew text that spells back every detail for approval
    report.json                        fit check, PDF and video checks, timings
Exit code: 0 all checks passed, 1 a check failed (files are still written), 2 bad order or tool error.
"""

import argparse
import json
import os
import shutil
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from invite import JS_DIR, confirm, media, page  # noqa: E402
from invite import order as order_mod  # noqa: E402

OUTPUTS = ("status", "chat", "print", "video", "confirm")


def out_names(prefix):
    return {
        "status": f"{prefix}_status_1080x1920.png",
        "chat": f"{prefix}_chat_1080x1350.png",
        "print": f"{prefix}_print_5x7in_bleed3mm.pdf",
        "video": f"{prefix}_video_1080x1920.mp4",
        "confirm": f"{prefix}_confirm.txt",
    }


def _write(path, text):
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)


def run_driver(job, work):
    job_path = os.path.join(work, "job.json")
    with open(job_path, "w", encoding="utf-8") as fh:
        json.dump(job, fh, ensure_ascii=False)
    proc = subprocess.run(
        ["node", os.path.join(JS_DIR, "driver.cjs"), job_path], capture_output=True, text=True
    )
    if proc.returncode != 0:
        raise RuntimeError(f"browser driver failed ({proc.returncode}): {proc.stderr[-2000:]}")
    return json.loads(proc.stdout)


def render(order, out_dir, proof=False, music=None, template=None, only=None, sample=False,
           seconds=media.VIDEO_SECONDS, fps=media.VIDEO_FPS, prefix=None, today=None, stills=None):
    """Render an order dict. Returns the report dict (also written to out_dir/report.json).
    only=None renders what the order's package pays for (order.outputs_for)."""
    t0 = time.time()
    view, warnings = order_mod.build_view(order, today=today, template_override=template)
    only = tuple(only) if only else order_mod.outputs_for(view["package"])
    prefix = prefix or ("proof" if proof else "final")
    names = out_names(prefix)
    os.makedirs(out_dir, exist_ok=True)
    work = os.path.join(out_dir, "_work")
    os.makedirs(work, exist_ok=True)
    report = {"template": view["template"], "event": view["event"], "proof": proof, "warnings": warnings}
    report["hebrew_date"] = view["hebrew_date"]
    report["package"] = view["package"]
    report["date"] = view["date_num"]

    job = {"fitScript": os.path.join(JS_DIR, "fit.js"), "pages": []}
    if "status" in only or "video" in only:
        html, cfg = page.build(view, "status", proof=proof, sample=sample)
        p = os.path.join(work, f"{prefix}_status.html")
        _write(p, html)
        entry = {"id": "status", "html": p, "width": 1080, "height": 1920}
        if "status" in only:
            entry["png"] = os.path.join(out_dir, names["status"])
        if "video" in only:
            vpath = os.path.join(out_dir, names["video"])
            entry["video"] = {
                "path": vpath,
                "fps": fps,
                "seconds": seconds,
                "ffmpeg": media.ffmpeg_args(vpath, fps=fps, seconds=seconds, music=music),
                "times": media.capture_times(seconds, fps),
                "stills": stills or [],
            }
        report["font_changes"] = cfg["fontChanges"]
        job["pages"].append(entry)
    if "chat" in only:
        html, _ = page.build(view, "chat", proof=proof, sample=sample)
        p = os.path.join(work, f"{prefix}_chat.html")
        _write(p, html)
        job["pages"].append({"id": "chat", "html": p, "width": 1080, "height": 1350, "png": os.path.join(out_dir, names["chat"])})
    if "print" in only:
        html, _ = page.build(view, "print", proof=proof, sample=sample)
        p = os.path.join(work, f"{prefix}_print.html")
        _write(p, html)
        g = page.geometry("print")
        job["pages"].append(
            {
                "id": "print",
                "html": p,
                "width": g["W"],
                "height": g["H"],
                "pdf": {
                    "path": os.path.join(out_dir, names["print"]),
                    "width": f"{page.PRINT_PAGE_MM[0]}mm",
                    "height": f"{page.PRINT_PAGE_MM[1]}mm",
                },
            }
        )

    ok = True
    if job["pages"]:
        res = run_driver(job, work)
        report["pages"] = res["pages"]
        for pg in res["pages"]:
            if not pg["fit"]["ok"]:
                ok = False
            if pg["consoleErrors"]:
                ok = False
            if pg["fit"].get("watermark") != proof:
                pg["fit"]["fails"].append("watermark " + ("missing on a proof" if proof else "present on a final"))
                pg["fit"]["ok"] = ok = False
            if pg.get("video") and pg["video"]["ffmpegCode"] != 0:
                ok = False
    if "print" in only:
        pdf = os.path.join(out_dir, names["print"])
        info = media.finish_pdf(pdf)
        has_wm = media.pdf_has_text(pdf, page.WATERMARK_TEXT.split()[0])
        if has_wm != proof:
            info["problems"].append("PDF watermark " + ("missing on a proof" if proof else "present on a final"))
        info["watermark"] = has_wm
        report["pdf"] = {k: v for k, v in info.items() if k != "pdffonts"}
        if info["problems"]:
            ok = False
        check_dir = os.path.join(out_dir, "_check")
        os.makedirs(check_dir, exist_ok=True)
        media.pdf_preview(pdf, os.path.join(check_dir, f"{prefix}_print_preview.png"))
    if "video" in only:
        vinfo = media.probe_video(os.path.join(out_dir, names["video"]))
        report["video"] = vinfo
        report["video_problems"] = media.check_video(vinfo)
        if report["video_problems"]:
            ok = False
    if "confirm" in only:
        with open(os.path.join(out_dir, names["confirm"]), "w", encoding="utf-8") as fh:
            fh.write(confirm.text(view, proof=proof))
    report["ok"] = ok
    report["seconds"] = round(time.time() - t0, 1)
    report["files"] = {k: names[k] for k in only}
    with open(os.path.join(out_dir, "report.json" if not sample else f"{prefix}_report.json"), "w", encoding="utf-8") as fh:
        json.dump(report, fh, ensure_ascii=False, indent=2)
    return report


def summary_lines(report):
    lines = [f"template {report['template']}  event {report['event']}  {'PROOF' if report['proof'] else 'FINAL'}"]
    lines.append(f"date {report['date']}  hebrew {report['hebrew_date']}")
    lines.append(f"package {report['package']}  outputs {', '.join(report['files'])}")
    for w in report["warnings"]:
        lines.append(f"warning: {w}")
    for c in report.get("font_changes", []):
        lines.append(f"font: {c}")
    for pg in report.get("pages", []):
        fit = pg["fit"]
        state = "ok" if fit["ok"] else "FAIL"
        lines.append(f"{pg['id']:7s} fit {state}  k={fit['k']}  {pg['ms'] / 1000:.1f}s")
        for fl in fit["fails"]:
            lines.append(f"   - {fl}")
        for e in pg["consoleErrors"]:
            lines.append(f"   - console: {e}")
    if "pdf" in report:
        p = report["pdf"]
        emb = all(x["embedded"] for x in p.get("fonts", [])) and bool(p.get("fonts"))
        lines.append(f"pdf     {p['size_mm'][0]} x {p['size_mm'][1]} mm  fonts embedded: {emb}  trimbox: {p['trimbox']}")
        for pr in p["problems"]:
            lines.append(f"   - {pr}")
    if "video" in report:
        v = report["video"]
        lines.append(f"video   {v['codec']} {v['width']}x{v['height']} {v['seconds']}s {v['fps']}fps audio={v['audio']}")
        for pr in report["video_problems"]:
            lines.append(f"   - {pr}")
    lines.append(f"{'ALL CHECKS PASSED' if report['ok'] else 'CHECKS FAILED'} in {report['seconds']} s")
    return lines


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--order", required=True, help="order JSON file")
    ap.add_argument("--out", required=True, help="output folder")
    ap.add_argument("--proof", action="store_true", help="watermark every output with 'טיוטה לאישור'")
    ap.add_argument("--music", help="optional audio file for the video (only music you may use)")
    ap.add_argument("--template", help="override the template in the order")
    ap.add_argument("--only", help="comma list of: " + ",".join(OUTPUTS) + " (default: what the order's package pays for)")
    ap.add_argument("--sample", action="store_true", help="add the 'דוגמה' label (sales samples)")
    ap.add_argument("--prefix", help="file name prefix (default proof/final)")
    args = ap.parse_args(argv)
    for tool in ("node", "ffmpeg", "ffprobe"):
        if not shutil.which(tool):
            print(f"missing tool: {tool}", file=sys.stderr)
            return 2
    if args.music and not os.path.isfile(args.music):
        print(f"music file not found: {args.music}", file=sys.stderr)
        return 2
    only = tuple(x.strip() for x in (args.only or "").split(",") if x.strip()) or None
    bad = [x for x in only or () if x not in OUTPUTS]
    if bad:
        print(f"unknown output(s): {', '.join(bad)}", file=sys.stderr)
        return 2
    try:
        order = order_mod.load(args.order)
        report = render(order, args.out, proof=args.proof, music=args.music, template=args.template,
                        only=only, sample=args.sample, prefix=args.prefix)
    except (order_mod.OrderError, ValueError) as exc:
        print(f"order error: {exc}", file=sys.stderr)
        return 2
    except RuntimeError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    print("\n".join(summary_lines(report)))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
