"""Adapted from income/puzzle-web-games/tools/checks.py (2026-12-06).

Checks shared by tools/build.py and the tests. Standard library only (ffmpeg/ffprobe for media).
Every check returns a list of problems (empty list = pass).
"""

import json
import os
import re
import struct
import subprocess
import zipfile


def read_text(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def read_bytes(path):
    with open(path, "rb") as f:
        return f.read()


BANNED = ("amazing", "awesome", "best", "ultimate", "addictive", "epic")
TEXT_EXT = (".html", ".css", ".js", ".json", ".txt", ".md")
SDK_URLS = {
    "crazygames": "https://sdk.crazygames.com/crazygames-sdk-v3.js",
    "gamedistribution": "https://html5.api.gamedistribution.com/main.min.js",
    "gamepix": "https://integration.gamepix.com/sdk/v3/gamepix.sdk.js",
}
# Words that must not appear in a build for another portal (lower-case search).
PORTAL_NAMES = {
    "itch": ("crazygames", "gamedistribution", "gdsdk", "gamepix"),
    "crazygames": ("gamedistribution", "gdsdk", "gd_options", "gamepix"),
    "gamedistribution": ("crazygames", "gamepix"),
    "gamepix": ("crazygames", "gamedistribution", "gdsdk", "gd_options"),
}
URL_RE = re.compile(r"https?://[^\s\"'<>)\\]+")
WORDS = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten"]
MAX_FILES = 60
MAX_FILE_BYTES = 400 * 1024


def number_word(n):
    return WORDS[n] if 0 <= n < len(WORDS) else str(n)


def load_levels(path):
    """Read the JSON object out of levels.js without executing it."""
    text = read_text(path)
    m = re.search(r"var GAME_LEVELS = (\{.*?\});\n", text, re.S)
    if not m:
        raise ValueError("levels.js has an unexpected shape")
    return json.loads(m.group(1))


def load_dailies(path):
    text = read_text(path)
    m = re.search(r"var GAME_DAILIES = (\{.*\});\n", text, re.S)
    if not m:
        raise ValueError("dailies.js has an unexpected shape")
    return json.loads(m.group(1))


def is_emoji(ch):
    o = ord(ch)
    return (0x1F000 <= o <= 0x1FAFF or 0x2600 <= o <= 0x27BF or 0x2B00 <= o <= 0x2BFF
            or 0xFE00 <= o <= 0xFE0F or o == 0x200D or 0x1F1E6 <= o <= 0x1F1FF or 0xE0020 <= o <= 0xE007F)


def emoji_in(text):
    return sorted({hex(ord(c)) for c in text if is_emoji(c)})


def banned_in(text):
    low = text.lower()
    return [w for w in BANNED if re.search(r"\b%s\b" % w, low)]


# ---------------------------------------------------------------- zips

def check_zip(zip_path, target):
    problems = []
    z = zipfile.ZipFile(zip_path)
    names = z.namelist()
    infos = z.infolist()
    if "index.html" not in names:
        problems.append("index.html is not at the zip root")
    if len(names) > MAX_FILES:
        problems.append("more than %d files: %d" % (MAX_FILES, len(names)))
    for i in infos:
        if i.file_size > MAX_FILE_BYTES:
            problems.append("file over 400 KB: %s" % i.filename)
        if i.filename.startswith("/") or ".." in i.filename.split("/") or "\\" in i.filename:
            problems.append("bad path: %s" % i.filename)
        if len(i.filename) > 240:
            problems.append("path too long: %s" % i.filename)
    if "fonts/OFL.txt" not in names:
        problems.append("fonts/OFL.txt missing")
    allowed = {SDK_URLS[target]} if target in SDK_URLS else set()
    for name in names:
        if not name.endswith(TEXT_EXT):
            if re.search(r"\.(mp3|ogg|wav|m4a|aac|flac|webm|mp4|png|jpe?g|gif|webp|svg)$", name, re.I):
                problems.append("media file shipped: %s" % name)
            continue
        text = z.read(name).decode("utf-8")
        if emoji_in(text):
            problems.append("emoji in %s" % name)
        if name != "fonts/OFL.txt":
            for url in URL_RE.findall(text):
                if url not in allowed:
                    problems.append("url %s in %s" % (url, name))
        low = text.lower()
        for bad in PORTAL_NAMES[target]:
            if bad in low:
                problems.append("other portal name %r in %s" % (bad, name))
        if re.search(r"<a\s", text, re.I):
            problems.append("<a> tag in %s" % name)
        if 'type="module"' in text or "type='module'" in text:
            problems.append("module script in %s" % name)
        if "fetch(" in text:
            problems.append("fetch( in %s" % name)
    # Every local reference in index.html and the stylesheets exists with the same case.
    refs = []
    html = z.read("index.html").decode("utf-8") if "index.html" in names else ""
    refs += re.findall(r'(?:src|href)="([^"]+)"', html)
    for css in ("style.css", "base.css"):
        if css in names:
            refs += re.findall(r'url\("?([^")]+)"?\)', z.read(css).decode("utf-8"))
    for ref in refs:
        if ref.startswith(("http://", "https://", "data:")):
            problems.append("non-local reference %s" % ref)
        elif ref.startswith("/") or ref.startswith(".."):
            problems.append("reference outside the zip %s" % ref)
        elif ref not in names:
            problems.append("missing referenced file %s" % ref)
    for want in allowed:
        if not any(want in z.read(n).decode("utf-8") for n in names if n.endswith(".js")):
            problems.append("SDK url not found: %s" % want)
    return problems


# ---------------------------------------------------------------- text

def js_strings(text):
    out = []
    for m in re.finditer(r"'((?:[^'\\\n]|\\.)*)'|\"((?:[^\"\\\n]|\\.)*)\"", text):
        out.append(m.group(1) if m.group(1) is not None else m.group(2))
    return out


def visible_html_text(html):
    html = re.sub(r"<script.*?</script>", " ", html, flags=re.S)
    html = re.sub(r"<style.*?</style>", " ", html, flags=re.S)
    html = re.sub(r"<!--.*?-->", " ", html, flags=re.S)
    attrs = re.findall(r'(?:aria-label|title|content)="([^"]*)"', html)
    body = re.sub(r"<[^>]+>", " ", html)
    return body + " " + " ".join(attrs)


def english_strings(js):
    """String literals that read as English text (a space and letters), not selectors or code."""
    return [s for s in js_strings(js) if " " in s and re.search(r"[A-Za-z]{3}", s)
            and not s.startswith(("<", "rgba", "600 ", "400 ", "700 ", "900 "))]


def check_game_text(game_dir, extra_js=()):
    """Visible text: no '!', no banned words; no emoji anywhere in shipped files."""
    problems = []
    html = read_text(os.path.join(game_dir, "index.html"))
    texts = [("index.html", visible_html_text(html))]
    for rel in ["js/ui.js"] + list(extra_js):
        p = rel if os.path.isabs(rel) else os.path.join(game_dir, rel)
        texts.append((os.path.basename(p) + " strings", "\n".join(english_strings(read_text(p)))))
    for name, text in texts:
        if "!" in text:
            problems.append("'!' in %s" % name)
        for w in banned_in(text):
            problems.append("banned word %r in %s" % (w, name))
    for base, _d, files in os.walk(game_dir):
        for fn in files:
            if fn.endswith(TEXT_EXT):
                p = os.path.join(base, fn)
                if emoji_in(read_text(p)):
                    problems.append("emoji in %s" % os.path.relpath(p, game_dir))
    return problems


def section(md, heading):
    m = re.search(r"^## %s\s*\n(.*?)(?=^## |\Z)" % re.escape(heading), md, re.S | re.M)
    return m.group(1).strip() if m else None


def tag_list(md):
    sec = section(md, "Tags")
    if sec is None:
        return None
    return [t.strip() for t in sec.replace("\n", " ").split(",") if t.strip()]


def check_store_dir(store_dir):
    problems = []
    for fn in sorted(os.listdir(store_dir)):
        if not fn.endswith(".md"):
            continue
        md = read_text(os.path.join(store_dir, fn))
        if emoji_in(md):
            problems.append("emoji in %s" % fn)
        if "!" in md:
            problems.append("'!' in %s" % fn)
        for w in banned_in(md):
            problems.append("banned word %r in %s" % (w, fn))
        if "{{" in md:
            problems.append("unfilled placeholder in %s" % fn)
        tags = tag_list(md)
        limit = 5 if fn.startswith("gamedistribution") else 10
        if tags is not None and len(tags) > limit:
            problems.append("%s has %d tags (max %d)" % (fn, len(tags), limit))
        if fn.startswith("gamedistribution"):
            for head in ("Description", "Instructions"):
                body = section(md, head)
                if body is None:
                    problems.append("%s: no %s section" % (fn, head))
                elif not 200 <= len(body) <= 500:
                    problems.append("%s: %s is %d chars (200-500)" % (fn, head, len(body)))
    return problems


# ---------------------------------------------------------------- media

def png_size(path):
    with open(path, "rb") as f:
        head = f.read(24)
    if head[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("not a PNG: %s" % path)
    return struct.unpack(">II", head[16:24])


def gif_info(path):
    """(width, height, frames, total_delay_seconds) parsed by hand."""
    data = read_bytes(path)
    if data[:6] not in (b"GIF87a", b"GIF89a"):
        raise ValueError("not a GIF: %s" % path)
    w, h, flags = struct.unpack("<HHB", data[6:11])
    pos = 13
    if flags & 0x80:
        pos += 3 * (2 << (flags & 7))
    frames, delay = 0, 0
    while pos < len(data):
        b = data[pos]
        if b == 0x3B:
            break
        if b == 0x21:
            label = data[pos + 1]
            pos += 2
            if label == 0xF9:
                delay += struct.unpack("<H", data[pos + 2:pos + 4])[0]
            while data[pos] != 0:
                pos += data[pos] + 1
            pos += 1
        elif b == 0x2C:
            frames += 1
            lflags = data[pos + 9]
            pos += 10
            if lflags & 0x80:
                pos += 3 * (2 << (lflags & 7))
            pos += 1  # LZW minimum code size
            while data[pos] != 0:
                pos += data[pos] + 1
            pos += 1
        else:
            raise ValueError("bad GIF block at %d" % pos)
    return w, h, frames, delay / 100.0


def ffprobe(path):
    res = subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", path],
                         capture_output=True, text=True, check=True)
    return json.loads(res.stdout)


MEDIA_SPEC = {
    "itch/cover-630x500.png": (630, 500),
    "itch/screenshot-1-in-progress.png": (1280, 720),
    "itch/screenshot-2-solved.png": (1280, 720),
    "itch/screenshot-3-daily-portrait.png": (720, 1280),
    "itch/screenshot-4-levels.png": (1280, 720),
    "itch/screenshot-5-how-to-play.png": (1280, 720),
    "crazygames/cover-1920x1080.png": (1920, 1080),
    "crazygames/cover-800x1200.png": (800, 1200),
    "crazygames/cover-800x800.png": (800, 800),
    "gamedistribution/thumb-512x512.png": (512, 512),
    "gamedistribution/thumb-512x384.png": (512, 384),
    "gamedistribution/thumb-200x120.png": (200, 120),
    "gamepix/cover-1280x720.png": (1280, 720),
    "gamepix/icon-512x512.png": (512, 512),
    "poki/screenshot-1.png": (1280, 720),
    "poki/screenshot-2.png": (1280, 720),
    "poki/screenshot-3.png": (1280, 720),
}
COVERS = [
    "itch/cover-630x500.png",
    "crazygames/cover-1920x1080.png",
    "crazygames/cover-800x1200.png",
    "crazygames/cover-800x800.png",
    "gamedistribution/thumb-512x512.png",
    "gamedistribution/thumb-512x384.png",
    "gamedistribution/thumb-200x120.png",
    "gamepix/cover-1280x720.png",
    "gamepix/icon-512x512.png",
]
VIDEO_SPEC = {
    "crazygames/video-landscape-1920x1080.mp4": (1920, 1080, "crazygames/cover-1920x1080.png"),
    "crazygames/video-portrait-1080x1620.mp4": (1080, 1620, None),
}


def rgb_pixels(path, size=None):
    """(width, height, rgb24 bytes) of an image, or of a video's first frame, decoded by ffmpeg."""
    if size is None:
        size = png_size(path)
    w, h = size
    res = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-frames:v", "1", "-f", "rawvideo",
                          "-pix_fmt", "rgb24", "-"], capture_output=True, check=True)
    if len(res.stdout) != w * h * 3:
        raise ValueError("unexpected pixel data for %s" % path)
    return w, h, res.stdout


def border_problems(path, inset=6, tol=60, share=0.6):
    """A drawn border shows as an outer ring that differs from the picture just inside it all the
    way round. Flag when more than `share` of the outer-ring pixels differ by more than `tol` (any
    channel) from the pixel `inset` px further in."""
    w, h, px = rgb_pixels(path)
    total = bad = 0

    def at(x, y):
        i = 3 * (y * w + x)
        return px[i:i + 3]

    for x in range(0, w, 2):
        for y, yi in ((0, inset), (h - 1, h - 1 - inset)):
            total += 1
            if max(abs(a - b) for a, b in zip(at(x, y), at(x, yi))) > tol:
                bad += 1
    for y in range(0, h, 2):
        for x, xi in ((0, inset), (w - 1, w - 1 - inset)):
            total += 1
            if max(abs(a - b) for a, b in zip(at(x, y), at(xi, y))) > tol:
                bad += 1
    if total and bad / total > share:
        return ["%s looks framed: %d of %d edge pixels differ from the picture inside" %
                (os.path.basename(path), bad, total)]
    return []


def mean_diff(a, b):
    return sum(abs(x - y) for x, y in zip(a, b)) / max(1, len(a))


def video_freezes(path, min_s=2.0, noise=0.0005):
    """Start times of every stretch of at least `min_s` seconds in which the picture does not
    change (ffmpeg freezedetect; `noise` ignores encoder jitter)."""
    res = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", path, "-vf",
                          "freezedetect=n=%g:d=%g" % (noise, min_s), "-map", "0:v", "-f", "null", "-"],
                         capture_output=True, text=True, check=True)
    return [float(t) for t in re.findall(r"freeze_start: ([0-9.]+)", res.stderr)]


def check_media(media_dir):
    problems = []
    for rel, size in MEDIA_SPEC.items():
        p = os.path.join(media_dir, rel)
        if not os.path.exists(p):
            problems.append("missing %s" % rel)
        elif png_size(p) != size:
            problems.append("%s is %s, want %s" % (rel, png_size(p), size))
    for rel in COVERS:
        p = os.path.join(media_dir, rel)
        if os.path.exists(p):
            problems += border_problems(p)
    gif = os.path.join(media_dir, "itch", "solve.gif")
    if not os.path.exists(gif):
        problems.append("missing itch/solve.gif")
    else:
        w, h, frames, secs = gif_info(gif)
        if (w, h) != (640, 400):
            problems.append("gif is %dx%d" % (w, h))
        if not 6 <= secs <= 10:
            problems.append("gif lasts %.2f s" % secs)
        if os.path.getsize(gif) > 3 * 1024 * 1024:
            problems.append("gif over 3 MB")
    for rel, (w, h, cover) in VIDEO_SPEC.items():
        p = os.path.join(media_dir, rel)
        if not os.path.exists(p):
            problems.append("missing %s" % rel)
            continue
        info = ffprobe(p)
        streams = info["streams"]
        if any(s["codec_type"] == "audio" for s in streams):
            problems.append("%s has an audio stream" % rel)
        v = [s for s in streams if s["codec_type"] == "video"][0]
        if (v["width"], v["height"]) != (w, h):
            problems.append("%s is %dx%d" % (rel, v["width"], v["height"]))
        if v.get("codec_name") != "h264" or v.get("pix_fmt") != "yuv420p":
            problems.append("%s is %s/%s" % (rel, v.get("codec_name"), v.get("pix_fmt")))
        if v.get("r_frame_rate") not in ("30/1",):
            problems.append("%s runs at %s fps" % (rel, v.get("r_frame_rate")))
        dur = float(info["format"]["duration"])
        if not 15 <= dur <= 20:
            problems.append("%s lasts %.2f s" % (rel, dur))
        if os.path.getsize(p) > 50 * 1024 * 1024:
            problems.append("%s over 50 MB" % rel)
        for start in video_freezes(p):
            problems.append("%s stands still for 2 s or more from %.2f s" % (rel, start))
        if cover and os.path.exists(os.path.join(media_dir, cover)):
            _w, _h, first = rgb_pixels(p, (w, h))
            _w, _h, cov = rgb_pixels(os.path.join(media_dir, cover))
            d = mean_diff(first, cov)
            if d > 6:
                problems.append("%s first frame differs from %s (mean %.1f)" % (rel, cover, d))
    return problems
