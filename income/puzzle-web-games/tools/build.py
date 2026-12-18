#!/usr/bin/env python3
"""Build Margin Line: three zips (itch, crazygames, gamedistribution), store texts, media, checks.

    python3 tools/build.py --out OUT [--targets itch,crazygames,gamedistribution]
                           [--gd-game-id ID] [--version 1.0.0] [--skip-media] [--skip-verify]
                           [--daily-start YYYY-MM-DD] [--daily-days 400] [--brand NAME]
                           [--font-dir DIR] [--dev-fonts]

OUT comes from the argument only. Without --gd-game-id the GameDistribution zip is skipped and
build-report.json says so. Every zip carries js/dailies.js, the daily puzzles for --daily-days
days from --daily-start (default: today). Zips are deterministic for the same --daily-start:
sorted entries, fixed 2026-01-01 timestamps, mode 0644. --dev-fonts only writes the subset fonts
into game/fonts (for running the folder).

The publisher name comes from --brand only (default "Margin Line"); it is not written in this
folder. The build puts it into the title screen, the About screen, build.json and the store
texts ({{BRAND}}). {{DAILY_START}} in the store texts is this build's --daily-start, so the GD
rebuild line matches the zips already made. The About screen's privacy line is written per target
(PRIVACY).
"""

import argparse
import datetime
import hashlib
import html as htmlmod
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GAME = os.path.join(ROOT, "game")
TOOLS = os.path.join(ROOT, "tools")
STORE = os.path.join(ROOT, "store")
sys.path.insert(0, TOOLS)

import checks  # noqa: E402  (tools/checks.py)


def read_text(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def write_text(path, text):
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def read_bytes(path):
    with open(path, "rb") as f:
        return f.read()


TARGETS = ("itch", "crazygames", "gamedistribution")
ZIP_NAMES = {"itch": "margin-line-itch.zip", "crazygames": "margin-line-crazygames.zip",
             "gamedistribution": "margin-line-gd.zip"}
ADAPTERS = {"itch": "none.js", "crazygames": "crazygames.js", "gamedistribution": "gamedistribution.js"}
SDK_URLS = {"crazygames": "https://sdk.crazygames.com/crazygames-sdk-v3.js",
            "gamedistribution": "https://html5.api.gamedistribution.com/main.min.js"}
FONTS = {  # output name -> (system subfolder, file)
    "caladea-regular.woff": ("truetype/crosextra", "Caladea-Regular.ttf"),
    "caladea-bold.woff": ("truetype/crosextra", "Caladea-Bold.ttf"),
    "inter-regular.woff": ("opentype/inter", "Inter-Regular.otf"),
    "inter-semibold.woff": ("opentype/inter", "Inter-SemiBold.otf"),
}
# Basic Latin plus a few typographic marks used in the game text.
UNICODES = list(range(0x20, 0x7F)) + [0xA0, 0xB7, 0xD7, 0x2013, 0x2014, 0x2018, 0x2019, 0x201C, 0x201D, 0x2026]
GAME_FILES = ["index.html", "style.css", "js/engine.js", "js/levels.js", "js/storage.js", "js/audio.js", "js/ui.js"]
FIXED_DATE = (2026, 1, 1, 0, 0, 0)
GD_ID_RE = re.compile(r"^[A-Za-z0-9-]{8,64}$")
DEFAULT_BRAND = "Margin Line"
BRAND_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9 .,'&-]{0,59}$")
BRAND_SPAN = '<span class="brand">%s</span>'
# The About screen says where progress is kept and who tracks what, true for each build.
PRIVACY = {
    "itch": "Progress is saved on this device only. No account, no tracking.",
    "crazygames": "Progress is saved by CrazyGames for your account, or in this browser. The game itself "
                  "collects nothing; ads and their tracking are run by CrazyGames.",
    "gamedistribution": "Progress is saved in this browser. The game itself collects nothing; ads are run by "
                        "GameDistribution.",
}
PRIVACY_TAG = '<p id="a-privacy">%s</p>'


def make_fonts(font_dir, dest):
    from fontTools import subset
    from fontTools.ttLib import TTFont

    os.makedirs(dest, exist_ok=True)
    for name, (sub, fname) in FONTS.items():
        src = os.path.join(font_dir, sub, fname)
        if not os.path.exists(src):
            src = os.path.join(font_dir, fname)
        font = TTFont(src, recalcTimestamp=False)
        opts = subset.Options()
        opts.flavor = "woff"
        opts.layout_features = ["kern", "liga", "tnum", "lnum"]
        opts.name_IDs = ["*"]
        opts.notdef_outline = True
        sub_ = subset.Subsetter(opts)
        sub_.populate(unicodes=UNICODES)
        sub_.subset(font)
        font.flavor = "woff"
        font.save(os.path.join(dest, name), reorderTables=True)
    ofl = os.path.join(GAME, "fonts", "OFL.txt")
    if os.path.abspath(dest) != os.path.dirname(ofl):
        shutil.copyfile(ofl, os.path.join(dest, "OFL.txt"))


def level_stats():
    data = checks.load_levels(os.path.join(GAME, "js", "levels.js"))
    levels = data["levels"]
    sizes = sorted({lv["size"] for lv in levels})
    return {
        "levels": len(levels),
        "chapters": len(data["chapters"]),
        "chapter_names": [c["name"] for c in data["chapters"]],
        "min_size": sizes[0],
        "max_size": sizes[-1],
        "marks_total": sum(len(lv["marks"]) for lv in levels),
        "grades_by_chapter": [[lv["grade"] for lv in levels if lv["chapter"] == i] for i in range(len(data["chapters"]))],
    }


def stage(target, version, gd_id, fonts_src, dest, dailies, brand=DEFAULT_BRAND):
    if os.path.exists(dest):
        shutil.rmtree(dest)
    os.makedirs(os.path.join(dest, "js", "adapters"))
    for rel in GAME_FILES:
        shutil.copyfile(os.path.join(GAME, rel), os.path.join(dest, rel))
    shutil.copyfile(os.path.join(GAME, "js", "adapters", ADAPTERS[target]),
                    os.path.join(dest, "js", "adapters", ADAPTERS[target]))
    shutil.copytree(fonts_src, os.path.join(dest, "fonts"))
    shutil.copyfile(dailies, os.path.join(dest, "js", "dailies.js"))
    html_path = os.path.join(dest, "index.html")
    html = read_text(html_path)
    old = '<script src="js/adapters/none.js"></script>'
    assert old in html
    html = html.replace(old, '<script src="js/adapters/%s"></script>' % ADAPTERS[target])
    old = BRAND_SPAN % DEFAULT_BRAND
    assert html.count(old) == 3, "index.html must name the brand in 3 marked spans"
    html = html.replace(old, BRAND_SPAN % htmlmod.escape(brand))
    old = PRIVACY_TAG % PRIVACY["itch"]
    assert old in html
    html = html.replace(old, PRIVACY_TAG % PRIVACY[target])
    write_text(html_path, html)
    cfg = {"version": version, "target": target, "gdGameId": gd_id if target == "gamedistribution" else ""}
    with open(os.path.join(dest, "js", "config.js"), "w", encoding="utf-8") as f:
        f.write("/* Written by tools/build.py. */\nvar QPP_CONFIG = %s;\n" % json.dumps(cfg, sort_keys=True))
    src_hash = hashlib.sha256()
    for rel in GAME_FILES + ["js/adapters/" + a for a in sorted(set(ADAPTERS.values()))]:
        src_hash.update(read_bytes(os.path.join(GAME, rel)))
    build = {"game": "Margin Line", "brand": brand, "version": version, "target": target,
             "levels": level_stats()["levels"], "source_sha256": src_hash.hexdigest()}
    with open(os.path.join(dest, "build.json"), "w", encoding="utf-8") as f:
        json.dump(build, f, indent=1, sort_keys=True)
        f.write("\n")


def write_zip(src_dir, zip_path):
    entries = []
    for base, _dirs, files in os.walk(src_dir):
        for fn in files:
            full = os.path.join(base, fn)
            entries.append((os.path.relpath(full, src_dir).replace(os.sep, "/"), full))
    entries.sort()
    os.makedirs(os.path.dirname(zip_path), exist_ok=True)
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for rel, full in entries:
            info = zipfile.ZipInfo(rel, FIXED_DATE)
            info.external_attr = 0o644 << 16
            info.compress_type = zipfile.ZIP_DEFLATED
            info.create_system = 3
            z.writestr(info, read_bytes(full))


def sha256(path):
    return hashlib.sha256(read_bytes(path)).hexdigest()


def fill_store(stats, version, out_dir, brand, daily_start):
    os.makedirs(out_dir, exist_ok=True)
    values = {
        "{{BRAND}}": brand,
        "{{DAILY_START}}": daily_start,
        "{{LEVELS}}": str(stats["levels"]),
        "{{CHAPTERS}}": str(stats["chapters"]),
        "{{CHAPTER_WORD}}": checks.number_word(stats["chapters"]),
        "{{MIN_SIZE}}": str(stats["min_size"]),
        "{{MAX_SIZE}}": str(stats["max_size"]),
        "{{VERSION}}": version,
    }
    written = []
    for fn in sorted(os.listdir(STORE)):
        if not fn.endswith(".md"):
            continue
        text = read_text(os.path.join(STORE, fn))
        for k, v in values.items():
            text = text.replace(k, v)
        if "{{" in text:
            raise SystemExit("unfilled placeholder in store/" + fn)
        with open(os.path.join(out_dir, fn), "w", encoding="utf-8") as f:
            f.write(text)
        written.append(fn)
    return written


def run_node(script, args, timeout=1800):
    cmd = ["node", os.path.join(TOOLS, script)] + args
    res = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    if res.returncode != 0:
        sys.stderr.write(res.stdout[-4000:] + res.stderr[-4000:])
        raise SystemExit("%s failed" % script)
    return json.loads(res.stdout.strip().splitlines()[-1])


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", help="output folder (required unless --dev-fonts)")
    ap.add_argument("--targets", default=",".join(TARGETS))
    ap.add_argument("--gd-game-id", default="")
    ap.add_argument("--version", default="1.0.0")
    ap.add_argument("--skip-media", action="store_true")
    ap.add_argument("--skip-verify", action="store_true")
    ap.add_argument("--font-dir", default="/usr/share/fonts")
    ap.add_argument("--dev-fonts", action="store_true", help="write subset fonts into game/fonts and stop")
    ap.add_argument("--pdf-preview", default="", help="preview-1-cover.png of the printable PDF (for its itch cover)")
    ap.add_argument("--stage-dir", default="", help="keep the unpacked builds in this folder")
    ap.add_argument("--daily-start", default="", help="first date in js/dailies.js (default: today)")
    ap.add_argument("--daily-days", type=int, default=400, help="days in js/dailies.js (default 400)")
    ap.add_argument("--brand", default=DEFAULT_BRAND,
                    help="publisher name shown in the game and the store texts (default: %s)" % DEFAULT_BRAND)
    a = ap.parse_args(argv)

    if a.dev_fonts:
        make_fonts(a.font_dir, os.path.join(GAME, "fonts"))
        print("fonts written to game/fonts")
        return 0
    if not a.out:
        ap.error("--out is required")
    if not re.match(r"^\d+\.\d+\.\d+$", a.version):
        ap.error("--version must look like 1.0.0")
    if a.gd_game_id and not GD_ID_RE.match(a.gd_game_id):
        ap.error("--gd-game-id must be 8-64 letters, digits or dashes")
    daily_start = a.daily_start or datetime.date.today().isoformat()
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", daily_start):
        ap.error("--daily-start must be a date like 2026-12-06")
    try:
        datetime.date.fromisoformat(daily_start)
    except ValueError:
        ap.error("--daily-start must be a date like 2026-12-06")
    if not 1 <= a.daily_days <= 2000:
        ap.error("--daily-days must be 1-2000")
    if not BRAND_RE.match(a.brand):
        ap.error("--brand must be 1-60 letters, digits, spaces or . , ' & -")
    targets = [t.strip() for t in a.targets.split(",") if t.strip()]
    for t in targets:
        if t not in TARGETS:
            ap.error("unknown target " + t)

    out = os.path.join(os.path.abspath(a.out), "margin-line", a.version)
    os.makedirs(out, exist_ok=True)
    report = {"game": "Margin Line", "brand": a.brand, "version": a.version, "targets": {}, "skipped": {},
              "checks": {}}
    stats = level_stats()
    report["level_stats"] = stats

    work = tempfile.mkdtemp(prefix="qpp-build-")
    stage_root = os.path.abspath(a.stage_dir) if a.stage_dir else work
    try:
        fonts = os.path.join(work, "fonts")
        make_fonts(a.font_dir, fonts)
        dailies = os.path.join(work, "dailies.js")
        report["daily_table"] = run_node("gen_dailies.js", ["--start", daily_start, "--days", str(a.daily_days),
                                                            "--out", dailies])
        staged = {}
        for t in targets:
            if t == "gamedistribution" and not a.gd_game_id:
                report["skipped"][t] = ("no --gd-game-id given; rebuild with the same --brand \"%s\" --daily-start %s"
                                        " and --gd-game-id <ID from the GD dashboard>" % (a.brand, daily_start))
                continue
            d = os.path.join(stage_root, t)
            stage(t, a.version, a.gd_game_id, fonts, d, dailies, a.brand)
            zp = os.path.join(out, t, ZIP_NAMES[t])
            write_zip(d, zp)
            staged[t] = d
            problems = checks.check_zip(zp, t, SDK_URLS)
            report["targets"][t] = {
                "zip": os.path.relpath(zp, out),
                "bytes": os.path.getsize(zp),
                "sha256": sha256(zp),
                "files": len(zipfile.ZipFile(zp).namelist()),
                "unpacked_bytes": sum(i.file_size for i in zipfile.ZipFile(zp).infolist()),
                "largest_file_bytes": max(i.file_size for i in zipfile.ZipFile(zp).infolist()),
                "problems": problems,
            }
        report["store_files"] = fill_store(stats, a.version, os.path.join(out, "store"), a.brand, daily_start)
        report["checks"]["store_text"] = checks.check_store_dir(os.path.join(out, "store"))
        report["checks"]["game_text"] = checks.check_game_text(GAME)

        if not a.skip_verify and "itch" in staged:
            args = ["--out", os.path.join(out, "checks")]
            for t, d in staged.items():
                args += ["--build", "%s=%s" % (t, d)]
            report["checks"]["browser"] = run_node("verify.js", args)
        if not a.skip_media and "itch" in staged:
            media = os.path.join(out, "media")
            cap_args = ["--game", staged["itch"], "--out", media]
            if a.pdf_preview:
                cap_args += ["--pdf-preview", os.path.abspath(a.pdf_preview)]
            report["media"] = run_node("capture.js", cap_args)
            report["checks"]["media"] = checks.check_media(media)
    finally:
        shutil.rmtree(work, ignore_errors=True)

    failed = [t for t, r in report["targets"].items() if r["problems"]]
    for k in ("store_text", "game_text", "media"):
        if report["checks"].get(k):
            failed.append(k)
    if report["checks"].get("browser") and not report["checks"]["browser"].get("ok"):
        failed.append("browser")
    report["ok"] = not failed
    with open(os.path.join(out, "build-report.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, indent=1, sort_keys=True)
        f.write("\n")
    print(json.dumps({"ok": report["ok"], "failed": failed, "targets": sorted(report["targets"]),
                      "skipped": sorted(report["skipped"])}))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
