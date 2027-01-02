#!/usr/bin/env python3
"""Adapted from income/puzzle-web-games/tools/build.py (2026-12-06).

Build one game (Rootlace or Bargeway): up to four zips (itch, crazygames, gamedistribution,
gamepix), store texts, media and checks.

    python3 tools/build.py --game rootlace|bargeway --out OUT --brand NAME
                           [--targets itch,crazygames,gamedistribution,gamepix]
                           [--gd-game-id ID] [--version 1.0.0] [--daily-start YYYY-MM-DD]
                           [--daily-days 400] [--skip-media] [--skip-verify] [--font-dir DIR]
                           [--stage-dir DIR] [--dev-fonts]

OUT and the brand come from the arguments only. Without --gd-game-id the GameDistribution zip is
skipped and build-report.json says how to add it later. Every zip carries js/dailies.js, the
daily puzzles for --daily-days days from --daily-start (default: today). Zips are deterministic
for the same arguments: sorted entries, fixed 2026-01-01 timestamps, mode 0644.
--dev-fonts only writes the subset fonts into <game>/game/fonts (for running the folder).

Output: OUT/<game>/<version>/{itch,crazygames,gamedistribution,gamepix}/<game>-<target>.zip,
media/<portal>/, store/, checks/, build-report.json.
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
TOOLS = os.path.join(ROOT, "tools")
SHARED = os.path.join(ROOT, "shared")
sys.path.insert(0, TOOLS)

import checks  # noqa: E402  (tools/checks.py)

TARGETS = ("itch", "crazygames", "gamedistribution", "gamepix")
ADAPTERS = {"itch": "none.js", "crazygames": "crazygames.js", "gamedistribution": "gamedistribution.js",
            "gamepix": "gamepix.js"}
GAMES = {
    "rootlace": {
        "title": "Rootlace",
        "save_key": "w2.rootlace.v1",
        "fonts": {  # output name -> (system subfolder, file)
            "caladea-bold.woff": ("truetype/crosextra", "Caladea-Bold.ttf"),
            "inter-regular.woff": ("opentype/inter", "Inter-Regular.otf"),
            "inter-semibold.woff": ("opentype/inter", "Inter-SemiBold.otf"),
        },
    },
    "bargeway": {
        "title": "Bargeway",
        "save_key": "w2.bargeway.v1",
        "fonts": {
            "interdisplay-black.woff": ("opentype/inter", "InterDisplay-Black.otf"),
            "inter-regular.woff": ("opentype/inter", "Inter-Regular.otf"),
            "inter-semibold.woff": ("opentype/inter", "Inter-SemiBold.otf"),
        },
    },
}
# Basic Latin plus a few typographic marks used in the game text.
UNICODES = list(range(0x20, 0x7F)) + [0xA0, 0xB7, 0xD7, 0x2013, 0x2014, 0x2018, 0x2019, 0x201C, 0x201D, 0x2026]
GAME_FILES = ["index.html", "style.css", "js/engine.js", "js/levels.js", "js/audio.js", "js/ui.js"]
SHARED_FILES = ["js/storage.js", "js/audio.js", "js/shell.js"]
FIXED_DATE = (2026, 1, 1, 0, 0, 0)
GD_ID_RE = re.compile(r"^[A-Za-z0-9-]{8,64}$")
BRAND_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9 .,'&-]{0,59}$")
BRAND_SPAN = '<span class="brand">%s</span>'
# The About screen says where progress is kept and who tracks what, true for each build.
PRIVACY = {
    "itch": "Progress is saved on this device only. No account, no tracking.",
    "crazygames": "Progress is saved by CrazyGames for your account, or in this browser. The game itself "
                  "collects nothing; ads and their tracking are run by CrazyGames.",
    "gamedistribution": "Progress is saved in this browser. The game itself collects nothing; ads are run by "
                        "GameDistribution.",
    "gamepix": "Progress is saved in this browser. The game itself collects nothing; ads are run by GamePix.",
}
PRIVACY_TAG = '<p id="a-privacy">%s</p>'


def read_text(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def write_text(path, text):
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def read_bytes(path):
    with open(path, "rb") as f:
        return f.read()


def game_dir(game):
    return os.path.join(ROOT, game, "game")


def make_fonts(game, font_dir, dest):
    from fontTools import subset
    from fontTools.ttLib import TTFont

    os.makedirs(dest, exist_ok=True)
    for name, (sub, fname) in GAMES[game]["fonts"].items():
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
    ofl = os.path.join(game_dir(game), "fonts", "OFL.txt")
    if os.path.abspath(dest) != os.path.dirname(ofl):
        shutil.copyfile(ofl, os.path.join(dest, "OFL.txt"))


def level_stats(game):
    data = checks.load_levels(os.path.join(game_dir(game), "js", "levels.js"))
    levels = data["levels"]
    chapters = data["chapters"]
    st = {"levels": len(levels), "chapters": len(chapters), "chapter_names": [c["name"] for c in chapters]}
    if game == "rootlace":
        sizes = sorted({(lv["w"] * lv["h"], "%dx%d" % (lv["w"], lv["h"])) for lv in levels})
        st.update({
            "min_size": sizes[0][1], "max_size": sizes[-1][1],
            "two_seed_levels": sum(1 for lv in levels if "1" in lv["c"]),
            "bridge_levels": sum(1 for lv in levels if "X" in lv["k"]),
            "pins_total": sum(len(lv["pins"]) for lv in levels),
            "grades_by_chapter": [[lv["grade"] for lv in levels if lv["ch"] == i] for i in range(len(chapters))],
        })
    else:
        pars = [lv["par"] for lv in levels]
        st.update({
            "min_size": "%dx%d" % ((min(lv["n"] for lv in levels),) * 2),
            "max_size": "%dx%d" % ((max(lv["n"] for lv in levels),) * 2),
            "par_min": min(pars), "par_max": max(pars),
            "states_max": max(lv["states"] for lv in levels),
            "winch_levels": sum(1 for lv in levels if lv["winch"] >= 0),
            "ferry_levels": sum(1 for lv in levels if any(p[0] == "f" for p in lv["pieces"])),
            "par_by_chapter": [[lv["par"] for lv in levels if lv["ch"] == i] for i in range(len(chapters))],
        })
    return st


def source_files(game):
    g = game_dir(game)
    files = [os.path.join(g, rel) for rel in GAME_FILES]
    files += [os.path.join(SHARED, rel) for rel in SHARED_FILES + ["base.css"]]
    files += [os.path.join(SHARED, "js", "adapters", a) for a in sorted(set(ADAPTERS.values()))]
    return files


def stage(game, target, version, gd_id, fonts_src, dest, dailies, brand):
    """Unpacked build in `dest`: the game files, the shared kit under js/shared/ and base.css."""
    g = game_dir(game)
    title = GAMES[game]["title"]
    if os.path.exists(dest):
        shutil.rmtree(dest)
    os.makedirs(os.path.join(dest, "js", "shared", "adapters"))
    for rel in GAME_FILES:
        shutil.copyfile(os.path.join(g, rel), os.path.join(dest, rel))
    for rel in SHARED_FILES:
        shutil.copyfile(os.path.join(SHARED, rel), os.path.join(dest, "js", "shared", os.path.basename(rel)))
    shutil.copyfile(os.path.join(SHARED, "base.css"), os.path.join(dest, "base.css"))
    shutil.copyfile(os.path.join(SHARED, "js", "adapters", ADAPTERS[target]),
                    os.path.join(dest, "js", "shared", "adapters", ADAPTERS[target]))
    shutil.copytree(fonts_src, os.path.join(dest, "fonts"))
    shutil.copyfile(dailies, os.path.join(dest, "js", "dailies.js"))
    html_path = os.path.join(dest, "index.html")
    html = read_text(html_path)
    old = '<script src="../../shared/js/adapters/none.js"></script>'
    assert old in html, "index.html must load the none adapter"
    html = html.replace(old, '<script src="../../shared/js/adapters/%s"></script>' % ADAPTERS[target])
    html = html.replace('"../../shared/js/', '"js/shared/').replace('"../../shared/base.css"', '"base.css"')
    assert "../" not in html, "index.html still points outside the build"
    old = BRAND_SPAN % title
    assert html.count(old) == 3, "index.html must name the brand in 3 marked spans"
    html = html.replace(old, BRAND_SPAN % htmlmod.escape(brand))
    old = PRIVACY_TAG % PRIVACY["itch"]
    assert old in html, "index.html must carry the itch privacy line"
    html = html.replace(old, PRIVACY_TAG % htmlmod.escape(PRIVACY[target]))
    write_text(html_path, html)
    cfg = {"version": version, "target": target, "gdGameId": gd_id if target == "gamedistribution" else ""}
    write_text(os.path.join(dest, "js", "config.js"),
               "/* Written by tools/build.py. */\nvar GAME_CONFIG = %s;\nvar GAME_SAVE_KEY = %s;\n"
               % (json.dumps(cfg, sort_keys=True), json.dumps(GAMES[game]["save_key"])))
    src_hash = hashlib.sha256()
    for p in source_files(game):
        src_hash.update(read_bytes(p))
    build = {"game": title, "brand": brand, "version": version, "target": target,
             "levels": level_stats(game)["levels"], "source_sha256": src_hash.hexdigest()}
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


def store_values(game, stats, version, brand, daily_start, daily_days):
    values = {
        "{{BRAND}}": brand,
        "{{DAILY_START}}": daily_start,
        "{{DAILY_DAYS}}": str(daily_days),
        "{{LEVELS}}": str(stats["levels"]),
        "{{CHAPTERS}}": str(stats["chapters"]),
        "{{CHAPTER_WORD}}": checks.number_word(stats["chapters"]),
        "{{MIN_SIZE}}": stats["min_size"],
        "{{MAX_SIZE}}": stats["max_size"],
        "{{VERSION}}": version,
    }
    if game == "bargeway":
        values["{{PAR_MIN}}"] = str(stats["par_min"])
        values["{{PAR_MAX}}"] = str(stats["par_max"])
    return values


def fill_store(game, values, out_dir):
    src = os.path.join(ROOT, game, "store")
    os.makedirs(out_dir, exist_ok=True)
    written = []
    for fn in sorted(os.listdir(src)):
        if not fn.endswith(".md"):
            continue
        text = read_text(os.path.join(src, fn))
        for k, v in values.items():
            text = text.replace(k, v)
        if "{{" in text:
            raise SystemExit("unfilled placeholder in %s/store/%s" % (game, fn))
        write_text(os.path.join(out_dir, fn), text)
        written.append(fn)
    return written


def run_node(script, args, timeout=3600):
    cmd = ["node", os.path.join(TOOLS, script)] + args
    res = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    if res.returncode != 0:
        sys.stderr.write(res.stdout[-4000:] + res.stderr[-4000:])
        raise SystemExit("%s failed" % script)
    return json.loads(res.stdout.strip().splitlines()[-1])


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[2])
    ap.add_argument("--game", required=True, choices=sorted(GAMES))
    ap.add_argument("--out", help="output folder (required unless --dev-fonts)")
    ap.add_argument("--brand", default="", help="publisher name shown in the game and the store texts")
    ap.add_argument("--targets", default=",".join(TARGETS))
    ap.add_argument("--gd-game-id", default="")
    ap.add_argument("--version", default="1.0.0")
    ap.add_argument("--skip-media", action="store_true")
    ap.add_argument("--skip-verify", action="store_true")
    ap.add_argument("--font-dir", default="/usr/share/fonts")
    ap.add_argument("--dev-fonts", action="store_true", help="write subset fonts into <game>/game/fonts and stop")
    ap.add_argument("--stage-dir", default="", help="keep the unpacked builds in this folder")
    ap.add_argument("--daily-start", default="", help="first date in js/dailies.js (default: today)")
    ap.add_argument("--daily-days", type=int, default=400, help="days in js/dailies.js (default 400)")
    a = ap.parse_args(argv)

    if a.dev_fonts:
        make_fonts(a.game, a.font_dir, os.path.join(game_dir(a.game), "fonts"))
        print("fonts written to %s/game/fonts" % a.game)
        return 0
    if not a.out:
        ap.error("--out is required")
    if not a.brand:
        ap.error("--brand is required")
    if not re.match(r"^\d+\.\d+\.\d+$", a.version):
        ap.error("--version must look like 1.0.0")
    if a.gd_game_id and not GD_ID_RE.match(a.gd_game_id):
        ap.error("--gd-game-id must be 8-64 letters, digits or dashes")
    daily_start = a.daily_start or datetime.date.today().isoformat()
    try:
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", daily_start):
            raise ValueError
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

    title = GAMES[a.game]["title"]
    out = os.path.join(os.path.abspath(a.out), a.game, a.version)
    os.makedirs(out, exist_ok=True)
    report = {"game": title, "brand": a.brand, "version": a.version, "daily_start": daily_start,
              "targets": {}, "skipped": {}, "checks": {}}
    stats = level_stats(a.game)
    report["level_stats"] = stats

    work = tempfile.mkdtemp(prefix="w2-build-")
    stage_root = os.path.abspath(a.stage_dir) if a.stage_dir else work
    try:
        fonts = os.path.join(work, "fonts")
        make_fonts(a.game, a.font_dir, fonts)
        dailies = os.path.join(work, "dailies.js")
        report["daily_table"] = run_node("gen_dailies.js", ["--game", a.game, "--start", daily_start,
                                                            "--days", str(a.daily_days), "--out", dailies])
        staged = {}
        for t in targets:
            if t == "gamedistribution" and not a.gd_game_id:
                report["skipped"][t] = ("no --gd-game-id given; rebuild with --game %s --brand \"%s\" --daily-start %s"
                                        " --version %s --gd-game-id <ID from the GD dashboard>"
                                        % (a.game, a.brand, daily_start, a.version))
                continue
            d = os.path.join(stage_root, a.game, t)
            stage(a.game, t, a.version, a.gd_game_id, fonts, d, dailies, a.brand)
            zp = os.path.join(out, t, "%s-%s.zip" % (a.game, t))
            write_zip(d, zp)
            staged[t] = d
            zf = zipfile.ZipFile(zp)
            report["targets"][t] = {
                "zip": os.path.relpath(zp, out),
                "bytes": os.path.getsize(zp),
                "sha256": sha256(zp),
                "files": len(zf.namelist()),
                "unpacked_bytes": sum(i.file_size for i in zf.infolist()),
                "largest_file_bytes": max(i.file_size for i in zf.infolist()),
                "problems": checks.check_zip(zp, t),
            }
        values = store_values(a.game, stats, a.version, a.brand, daily_start, a.daily_days)
        report["store_files"] = fill_store(a.game, values, os.path.join(out, "store"))
        report["checks"]["store_text"] = checks.check_store_dir(os.path.join(out, "store"))
        report["checks"]["game_text"] = checks.check_game_text(
            game_dir(a.game), [os.path.join(SHARED, "js", "shell.js")])

        if not a.skip_verify and "itch" in staged:
            args = ["--game", a.game, "--out", os.path.join(out, "checks")]
            for t, d in staged.items():
                args += ["--build", "%s=%s" % (t, d)]
            report["checks"]["browser"] = run_node("verify.js", args)
        if not a.skip_media and "itch" in staged:
            media = os.path.join(out, "media")
            report["media"] = run_node("capture.js", ["--game", a.game, "--build", staged["itch"], "--out", media])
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
