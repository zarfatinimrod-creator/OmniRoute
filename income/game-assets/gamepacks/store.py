"""Store images: covers, screenshots, Unity key images and shop thumbnails (no engine/store logos).

Material pictures come from the three.js previews (sphere + 2x2 plane) and the shipped maps; sound
pictures from the WAV files. All text is set in Inter (SIL OFL 1.1)."""

import os

import numpy as np
from PIL import Image, ImageDraw

from . import audio_io as aio
from . import fonts
from . import reel
from . import sfx_recipes as sr
from . import tex_recipes as tr
from .texbuild import map_filename

BG = (22, 24, 28)  # same as the sphere render background
FG = (232, 228, 220)
DIM = (150, 146, 140)
ACCENT = (224, 160, 64)
SHOT = (1920, 1080)


def _canvas(size, bg=BG):
    img = Image.new("RGB", size, bg)
    return img, ImageDraw.Draw(img)


def _sphere(path, size):
    im = Image.open(path).convert("RGB")
    w, h = im.size
    c = int(w * 0.04)
    return im.crop((c, c, w - c, h - c)).resize((size, size), Image.LANCZOS)


def _save(img, path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    img.save(path, optimize=True)
    return path


def _fit_font(d, text, max_w, size, weight="SemiBold", min_size=12):
    while size > min_size:
        f = fonts.font(size, weight)
        if d.textlength(text, font=f) <= max_w:
            return f
        size -= 2
    return fonts.font(min_size, weight)


# ---------------------------------------------------------------- texture products

def texture_cover(spheres, title, sub, size):
    """Title + a row of spheres. Rendered at 2x and scaled down for clean edges."""
    W, H = size[0] * 2, size[1] * 2
    img, d = _canvas((W, H))
    f = _fit_font(d, title, W * 0.9, int(H * 0.11))
    d.text((W / 2, H * 0.14), title, font=f, fill=FG, anchor="mm")
    d.text((W / 2, H * 0.25), sub, font=_fit_font(d, sub, W * 0.9, int(H * 0.05), "Medium"), fill=ACCENT,
           anchor="mm")
    n = len(spheres)
    s = int(min(W * 0.92 / n, H * 0.62))
    x0 = (W - s * n) // 2
    y0 = int(H * 0.31 + (H * 0.69 - s) / 2)
    for i, p in enumerate(spheres):
        img.paste(_sphere(p, s), (x0 + i * s, y0))
    return img.resize(size, Image.LANCZOS)


def grid_sheet(images, labels, title, cols, cell, path):
    img, d = _canvas(SHOT)
    d.text((60, 40), title, font=fonts.font(40, "SemiBold"), fill=FG)
    rows = (len(images) + cols - 1) // cols
    lab = 26
    gx = 14
    x0 = (SHOT[0] - (cols * cell + (cols - 1) * gx)) // 2
    y0 = 110 + max(0, (SHOT[1] - 110 - rows * (cell + lab + 10)) // 2)
    f = fonts.font(18, "Medium")
    for i, (p, label) in enumerate(zip(images, labels)):
        x = x0 + (i % cols) * (cell + gx)
        y = y0 + (i // cols) * (cell + lab + 10)
        img.paste(_sphere(p, cell) if p.endswith("_sphere.jpg") else
                  Image.open(p).convert("RGB").resize((cell, cell), Image.LANCZOS), (x, y))
        d.text((x + cell / 2, y + cell + 4), label, font=f, fill=DIM, anchor="ma")
    return _save(img, path)


def closeup(sphere, tile, name, intent, path):
    img, d = _canvas(SHOT)
    s = 900
    img.paste(_sphere(sphere, s), (40, 120))
    img.paste(Image.open(tile).convert("RGB").resize((s, s), Image.LANCZOS), (SHOT[0] - 40 - s, 120))
    d.text((40, 30), name.replace("_", " "), font=fonts.font(44, "SemiBold"), fill=FG)
    d.text((40, 82), intent, font=fonts.font(24), fill=DIM)
    d.text((SHOT[0] - 40, 30), "lit sphere  ·  2 x 2 repeat", font=fonts.font(24, "Medium"), fill=ACCENT,
           anchor="ra")
    return _save(img, path)


def map_set_sheet(mat_dir, pack, slug, path):
    names = ["basecolor", "normal_gl", "normal_dx", "roughness", "metallic", "height", "ao", "orm",
             "metallic_smoothness"]
    if os.path.exists(os.path.join(mat_dir, map_filename(pack, slug, "1k", "opacity"))):
        names.append("opacity")
    img, d = _canvas(SHOT)
    d.text((60, 36), f"{slug.replace('_', ' ')} - map set (1024 px each)", font=fonts.font(40, "SemiBold"),
           fill=FG)
    cols, cell = 5, 330
    x0 = (SHOT[0] - (cols * cell + (cols - 1) * 16)) // 2
    f = fonts.font(20, "Medium")
    for i, n in enumerate(names):
        im = Image.open(os.path.join(mat_dir, map_filename(pack, slug, "1k", n)))
        if im.mode == "I;16":
            im = Image.fromarray((np.asarray(im, dtype=np.uint16) >> 8).astype(np.uint8))
        elif im.mode == "RGBA":
            im = im.getchannel("A")  # show the smoothness channel
        im = im.convert("RGB").resize((cell, cell), Image.LANCZOS)
        x = x0 + (i % cols) * (cell + 16)
        y = 130 + (i // cols) * (cell + 60)
        img.paste(im, (x, y))
        label = n + (" (alpha = smoothness)" if n == "metallic_smoothness" else "")
        d.text((x + cell / 2, y + cell + 8), label, font=f, fill=DIM, anchor="ma")
    return _save(img, path)


def seam_sheet(tiles, names, path):
    img, d = _canvas(SHOT)
    d.text((60, 36), "2 x 2 repeat: the tile edges run through the middle of each square (arrows)",
           font=fonts.font(34, "SemiBold"), fill=FG)
    n = len(tiles)
    s = min(580, (SHOT[0] - 120 - (n - 1) * 30) // n)
    x0 = (SHOT[0] - (n * s + (n - 1) * 30)) // 2
    y = 200
    for i, (t, name) in enumerate(zip(tiles, names)):
        x = x0 + i * (s + 30)
        img.paste(Image.open(t).convert("RGB").resize((s, s), Image.LANCZOS), (x, y))
        m = s // 2
        for (ax, ay, bx, by) in [(x + m, y - 18, x + m, y - 4), (x + m, y + s + 4, x + m, y + s + 18),
                                 (x - 18, y + m, x - 4, y + m), (x + s + 4, y + m, x + s + 18, y + m)]:
            d.line([(ax, ay), (bx, by)], fill=ACCENT, width=4)
        d.text((x + s / 2, y + s + 30), name.replace("_", " "), font=fonts.font(24, "Medium"), fill=DIM, anchor="ma")
    return _save(img, path)


def texture_store(pack, prev_dir, pack_dir, store_dir, title_short, closeups, map_sets, seam_mats,
                  extra_slugs=None):
    """All images for one texture pack. Returns the list of written paths."""
    slugs = extra_slugs or [m[0] for m in tr.PACKS[pack]["materials"]]
    sph = {s: os.path.join(prev_dir, f"{s}_sphere.jpg") for s in slugs}
    til = {s: os.path.join(prev_dir, f"{s}_tile2x2.jpg") for s in slugs}
    out = []
    n = len(slugs)
    cover_pick = closeups[:3]
    sub = f"{n} seamless PBR materials  ·  made by code"
    for size in [(630, 500), (1260, 1000)]:
        out.append(_save(texture_cover([sph[s] for s in cover_pick], title_short, sub, size),
                         os.path.join(store_dir, f"cover_{size[0]}x{size[1]}.png")))
    k = 1
    out.append(grid_sheet([sph[s] for s in slugs], slugs, f"{title_short}: all {n} materials", 5, 270,
                          os.path.join(store_dir, f"screenshot_{k:02d}.png")))
    k += 1
    out.append(grid_sheet([til[s] for s in slugs], slugs, f"{title_short}: every material tiled 2 x 2", 5, 270,
                          os.path.join(store_dir, f"screenshot_{k:02d}.png")))
    k += 1
    for s in closeups:
        out.append(closeup(sph[s], til[s], s, tr.recipe(pack, s)[2], os.path.join(store_dir, f"screenshot_{k:02d}.png")))
        k += 1
    for s in map_sets:
        out.append(map_set_sheet(os.path.join(pack_dir, "1K", s), pack, s,
                                 os.path.join(store_dir, f"screenshot_{k:02d}.png")))
        k += 1
    out.append(seam_sheet([til[s] for s in seam_mats], seam_mats, os.path.join(store_dir, f"screenshot_{k:02d}.png")))
    out += key_images([sph[s] for s in cover_pick], title_short, sub, store_dir)
    return out


def key_images(spheres, title, sub, store_dir, unity=True):
    """Unity key images (phase 2) and Gumroad/Payhip images."""
    out = []
    if unity:
        u = os.path.join(store_dir, "unity")
        out.append(_save(texture_cover(spheres, title, sub, (420, 280)), os.path.join(u, "card_420x280.png")))
        out.append(_save(texture_cover(spheres, title, sub, (1950, 1300)), os.path.join(u, "cover_1950x1300.png")))
        out.append(_save(no_text(spheres, (160, 160)), os.path.join(u, "icon_160x160.png")))
        out.append(_save(no_text(spheres, (1200, 630)), os.path.join(u, "social_1200x630.png")))
    out.append(_save(texture_cover(spheres, title, sub, (1280, 720)), os.path.join(store_dir, "gumroad_cover_1280x720.png")))
    out.append(_save(texture_cover(spheres, title, sub, (1000, 1000)), os.path.join(store_dir, "thumb_1000x1000.png")))
    return out


def no_text(spheres, size):
    W, H = size
    img, _d = _canvas(size)
    if W <= 200:
        img.paste(_sphere(spheres[0], min(W, H)), (0, 0))
        return img
    n = len(spheres)
    s = int(min(W * 0.95 / n, H * 0.9))
    x0 = (W - s * n) // 2
    for i, p in enumerate(spheres):
        img.paste(_sphere(p, s), (x0 + i * s, (H - s) // 2))
    return img


# ---------------------------------------------------------------- sound products

def _wave_art(rows, size):
    """Abstract cover art from real waveforms/spectrograms of a few sounds (no text)."""
    W, H = size
    img, _d = _canvas(size, (18, 20, 23))
    n = len(rows)
    band = H // n
    for i, r in enumerate(rows):
        x, _s, _c, _w = aio.read_wav(r["wav"])
        sp = reel.spectro_image(x, W, band - 6)
        img.paste(sp, (0, i * band + 3))
    return img


def sound_cover(rows, title, sub, size):
    W, H = size[0] * 2, size[1] * 2
    art = _wave_art(rows, (W, int(H * 0.62)))
    img, d = _canvas((W, H), (18, 20, 23))
    img.paste(art, (0, int(H * 0.36)))
    f = _fit_font(d, title, W * 0.9, int(H * 0.11))
    d.text((W / 2, H * 0.14), title, font=f, fill=FG, anchor="mm")
    d.text((W / 2, H * 0.26), sub, font=_fit_font(d, sub, W * 0.9, int(H * 0.05), "Medium"), fill=ACCENT,
           anchor="mm")
    return img.resize(size, Image.LANCZOS)


def overview_sheet(rows, path, title):
    img, d = _canvas(SHOT, (18, 20, 23))
    d.text((60, 36), title, font=fonts.font(40, "SemiBold"), fill=FG)
    by = {}
    for r in rows:
        by.setdefault(r["category"], []).append(r["file"][4:])
    cols = 5
    colw = (SHOT[0] - 120) // cols
    f_h = fonts.font(20, "SemiBold")
    f = fonts.font(16)
    col_y = [110] * cols
    for cat, names in by.items():
        c = int(np.argmin(col_y))
        x = 60 + c * colw
        y = col_y[c]
        d.text((x, y), f"{sr.CATEGORY_TITLES[cat]} ({len(names)})", font=f_h, fill=ACCENT)
        y += 30
        for nm in names:
            d.text((x, y), nm, font=f, fill=FG)
            y += 21
        col_y[c] = y + 18
    return _save(img, path)


def tree_sheet(lines, path, title):
    img, d = _canvas(SHOT, (18, 20, 23))
    d.text((60, 36), title, font=fonts.font(40, "SemiBold"), fill=FG)
    f = fonts.font(22)
    y = 120
    per_col = 38
    for i, ln in enumerate(lines):
        col = i // per_col
        d.text((60 + col * 920, y + (i % per_col) * 24), ln, font=f,
               fill=ACCENT if ln.rstrip().endswith("/") else FG)
    return _save(img, path)


def sfx_store(rows, spectro_png, store_dir, tree_lines):
    out = []
    art_rows = [r for r in rows if r["file"] in ("sfx_magic_shimmer_01", "sfx_pickup_coin_02",
                                                  "sfx_explosion_large_01", "sfx_laser_laser_01")]
    sub = f"{len(rows)} synthesized sounds  ·  WAV 24-bit + OGG"
    for size in [(630, 500), (1260, 1000)]:
        out.append(_save(sound_cover(art_rows, "Synth Game SFX", sub, size),
                         os.path.join(store_dir, f"cover_{size[0]}x{size[1]}.png")))
    k = 1
    out.append(overview_sheet(rows, os.path.join(store_dir, f"screenshot_{k:02d}.png"),
                              f"All {len(rows)} sounds by category"))
    groups = [["ui"], ["pickup", "jump"], ["hit", "explosion"], ["magic", "whoosh"], ["power", "laser"]]
    for g in groups:
        k += 1
        rs = [r for r in rows if r["category"] in g]
        title = " + ".join(f"{sr.CATEGORY_TITLES[c]} ({sum(1 for r in rs if r['category'] == c)})" for c in g)
        reel.category_sheet(rs, os.path.join(store_dir, f"screenshot_{k:02d}.png"), title,
                            cols=5 if len(rs) > 20 else 4)
        out.append(os.path.join(store_dir, f"screenshot_{k:02d}.png"))
    k += 1
    sp = Image.open(spectro_png).convert("RGB")
    sp.thumbnail(SHOT, Image.LANCZOS)
    img, _d = _canvas(SHOT, (18, 20, 23))
    img.paste(sp, ((SHOT[0] - sp.width) // 2, (SHOT[1] - sp.height) // 2))
    out.append(_save(img, os.path.join(store_dir, f"screenshot_{k:02d}.png")))
    k += 1
    out.append(tree_sheet(tree_lines, os.path.join(store_dir, f"screenshot_{k:02d}.png"), "What is in the zip"))
    u = os.path.join(store_dir, "unity")
    out.append(_save(sound_cover(art_rows, "Synth Game SFX", sub, (420, 280)), os.path.join(u, "card_420x280.png")))
    out.append(_save(sound_cover(art_rows, "Synth Game SFX", sub, (1950, 1300)), os.path.join(u, "cover_1950x1300.png")))
    out.append(_save(_wave_art(art_rows, (160, 160)), os.path.join(u, "icon_160x160.png")))
    out.append(_save(_wave_art(art_rows, (1200, 630)), os.path.join(u, "social_1200x630.png")))
    out.append(_save(sound_cover(art_rows, "Synth Game SFX", sub, (1280, 720)),
                     os.path.join(store_dir, "gumroad_cover_1280x720.png")))
    out.append(_save(sound_cover(art_rows, "Synth Game SFX", sub, (1000, 1000)),
                     os.path.join(store_dir, "thumb_1000x1000.png")))
    return out


def sampler_store(mats, sound_rows, store_dir, tree_lines, prev_dirs, pack_dirs):
    """mats: [(pack, slug)]; prev_dirs/pack_dirs: {pack: dir}."""
    out = []
    sph = [os.path.join(prev_dirs[p], f"{s}_sphere.jpg") for p, s in mats]
    til = [os.path.join(prev_dirs[p], f"{s}_tile2x2.jpg") for p, s in mats]
    sub = f"{len(mats)} PBR materials + {len(sound_rows)} sounds  ·  free"
    for size in [(630, 500), (1260, 1000)]:
        W, H = size[0] * 2, size[1] * 2
        img, d = _canvas((W, H))
        title = "Procedural Asset Sampler"
        d.text((W / 2, H * 0.13), title, font=_fit_font(d, title, W * 0.9, int(H * 0.1)), fill=FG, anchor="mm")
        d.text((W / 2, H * 0.24), sub, font=_fit_font(d, sub, W * 0.9, int(H * 0.05), "Medium"), fill=ACCENT,
               anchor="mm")
        s = int(min(W * 0.92 / 3, H * 0.5))
        x0 = (W - 3 * s) // 2
        for i, p in enumerate(sph):
            img.paste(_sphere(p, s), (x0 + i * s, int(H * 0.3)))
        art = _wave_art(sound_rows[:3], (W, int(H * 0.16)))
        img.paste(art, (0, int(H * 0.82)))
        out.append(_save(img.resize(size, Image.LANCZOS), os.path.join(store_dir, f"cover_{size[0]}x{size[1]}.png")))
    out += key_images(sph, "Procedural Asset Sampler", sub, store_dir, unity=False)
    k = 1
    imgs, labels = [], []
    for (p, s), a, b in zip(mats, sph, til):
        imgs += [a, b]
        labels += [s, f"{s} (2 x 2)"]
    out.append(grid_sheet(imgs, labels, "The 3 materials: lit sphere and 2 x 2 repeat", 3, 400,
                          os.path.join(store_dir, f"screenshot_{k:02d}.png")))
    k += 1
    p, s = mats[0]
    out.append(map_set_sheet(os.path.join(pack_dirs[p], "1K", s), p, s, os.path.join(store_dir, f"screenshot_{k:02d}.png")))
    k += 1
    reel.category_sheet(sound_rows, os.path.join(store_dir, f"screenshot_{k:02d}.png"),
                        f"The {len(sound_rows)} sounds", cols=4)
    out.append(os.path.join(store_dir, f"screenshot_{k:02d}.png"))
    k += 1
    out.append(seam_sheet(til, [s for _p, s in mats], os.path.join(store_dir, f"screenshot_{k:02d}.png")))
    k += 1
    out.append(tree_sheet(tree_lines, os.path.join(store_dir, f"screenshot_{k:02d}.png"), "What is in the zip"))
    return out


def listen_cover(rows, store_dir):
    out = []
    art_rows = [r for r in rows if r["file"] in ("sfx_ui_confirm_chime_01", "sfx_magic_heal_01",
                                                  "sfx_hit_sword_01")]
    for size in [(630, 500), (1260, 1000)]:
        out.append(_save(sound_cover(art_rows, "Listen: Synth Game SFX", f"all {len(rows)} sounds in the browser",
                                     size), os.path.join(store_dir, f"cover_{size[0]}x{size[1]}.png")))
    return out
