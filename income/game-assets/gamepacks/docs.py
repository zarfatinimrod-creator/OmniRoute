"""Every text that ships: licence, disclosure, pack READMEs, import notes, store pages, handover.

The fixed texts (licence, disclosure) are pasted verbatim from the spec. Nothing here may claim
hand work, recordings, photos or realism; verify.py checks the banned-word list on the output.
"""

from . import tex_recipes as tr
from . import sfx_recipes as sr

# ---------------------------------------------------------------- fixed texts (verbatim)

DISCLOSURE_CORE = (
    "How this was made: every texture and sound in this pack is produced by procedural code - noise, "
    "Voronoi cells, filters and audio synthesis written in Python. The code was written with the help of an "
    "AI coding assistant (Claude, by Anthropic). No image-generation or audio-generation model was used, and "
    "the pack contains no photos, recordings or third-party samples."
)
REVIEW_SENTENCE = "Every material and sound was reviewed by a person before release."

LICENSE_BODY = """1. You may use these files, changed or unchanged, in any number of your own commercial or non-commercial
   projects: games, apps, prototypes, videos, trailers, streams and printed or digital game material.
2. No credit is required (credit is welcome).
3. You may not sell, share, give away or re-upload the files themselves, alone or as part of another asset pack,
   texture or sound library, template or marketplace item, even if changed.
4. You may not use the files to train or fine-tune machine-learning models, or include them in datasets for that.
5. One purchase covers one person, or one team working on the same projects.
6. Shipping the files inside a compiled or packaged game is fine, even if a player could extract them.
7. The files are provided as is, without warranty of any kind.
"""

LICENSE_SUMMARY = (
    "Licence: royalty-free. Use the files in any number of your own commercial or non-commercial projects; "
    "no credit required. Do not resell, share or re-upload the files themselves, and do not use them to "
    "train machine-learning models. Full text in LICENSE.txt inside every zip."
)

BANNED_WORDS = ["hand-made", "handmade", "handcrafted", "hand-painted", "hand painted", "painted", "drawn",
                "recorded", "human-made", "No AI", "photoreal", "photo-scanned", "scanned", "best",
                "ultimate", "#1", "guaranteed"]


def disclosure(reviewed=False):
    """The disclosure paragraph. The last sentence only when the owner really reviewed the files."""
    return DISCLOSURE_CORE + (" " + REVIEW_SENTENCE if reviewed else "")


def licence_text(title):
    return f"Royalty-free licence - {title}\n" + LICENSE_BODY


# ---------------------------------------------------------------- products

SAMPLER_MATERIALS = [("sbr", "cobblestone"), ("sbr", "red_brick_old"), ("wmp", "steel_diamond_plate")]
SAMPLER_SOUNDS = [
    "sfx_ui_click_soft_01", "sfx_ui_confirm_chime_01", "sfx_ui_error_buzz_01", "sfx_ui_toggle_on_01",
    "sfx_pickup_coin_01", "sfx_pickup_gem_01", "sfx_jump_jump_01", "sfx_hit_punch_01", "sfx_hit_sword_01",
    "sfx_explosion_medium_01", "sfx_magic_cast_01", "sfx_magic_heal_01", "sfx_whoosh_fast_01",
    "sfx_power_powerup_01", "sfx_laser_laser_01",
]

SFX_TITLE = "Synth Game SFX - 100 UI, Coin, Jump, Hit, Magic & Explosion Sounds (WAV + OGG)"
SAMPLER_TITLE = "Procedural Asset Sampler - 3 PBR Materials + 15 Sound Effects (Free)"
LISTEN_TITLE = "Synth Game SFX - Listen to Every Sound (browser preview)"

PRODUCTS = {
    "A": {
        "dir": "A_stone_brick_ruins", "pack": "sbr", "title": tr.PACKS["sbr"]["title"],
        "zip": "Stone_Brick_and_Ruins_PBR_1K_Retro_Previews.zip",
        "tagline": "15 tileable stone, brick and ruin PBR materials made by code. 1K maps + 256 px retro colour maps.",
        "tags": ["textures", "pbr", "seamless", "3d", "medieval", "dungeon", "stone", "unity", "godot", "blender"],
        "price": "Paid, $5.00, tick \"Let people pay more\"", "ai": ["Code", "Graphics"],
        "unity_price": "$9.99", "unity_category": "Textures & Materials",
    },
    "B": {
        "dir": "B_wood_metal_panels", "pack": "wmp", "title": tr.PACKS["wmp"]["title"],
        "zip": "Wood_Metal_and_Panels_PBR_1K_Retro_Previews.zip",
        "tagline": "15 tileable wood, metal and panel PBR materials made by code, incl. a see-through grate.",
        "tags": ["textures", "pbr", "seamless", "3d", "sci-fi", "industrial", "wood", "unity", "godot", "blender"],
        "price": "Paid, $5.00, tick \"Let people pay more\"", "ai": ["Code", "Graphics"],
        "unity_price": "$9.99", "unity_category": "Textures & Materials",
    },
    "C": {
        "dir": "C_synth_sfx_100", "title": SFX_TITLE, "zip": "Synth_Game_SFX_100_WAV_OGG.zip",
        "tagline": "100 synthesized game sounds: UI, coins, jumps, hits, magic, explosions. WAV 24-bit + OGG.",
        "tags": ["sound-effects", "ui", "arcade", "casual", "magic", "platformer", "rpg", "fantasy", "unity",
                 "godot"],
        "price": "Paid, $5.00, tick \"Let people pay more\"", "ai": ["Code", "Sound"],
        "unity_price": "$7.99", "unity_category": "Audio > Sound FX",
    },
    "D": {
        "dir": "D_free_sampler", "title": SAMPLER_TITLE, "zip": "Procedural_Asset_Sampler_Free.zip",
        "tagline": "Free sampler: 3 tileable PBR materials and 15 synthesized sound effects from the paid packs.",
        "tags": ["textures", "pbr", "sound-effects", "3d", "ui", "seamless", "rpg", "unity", "godot", "blender"],
        "price": "No payments (or \"$0 or donate\")", "ai": ["Code", "Graphics", "Sound"],
    },
    "E": {
        "dir": "E_listen_page", "title": LISTEN_TITLE, "zip": "listen_page.zip",
        "tagline": "Listen to all 100 sounds of Synth Game SFX in your browser before you buy.",
        "tags": ["sound-effects", "ui", "arcade", "casual", "magic", "platformer", "rpg", "fantasy", "unity",
                 "godot"],
        "price": "No payments", "ai": ["Code", "Sound"],
    },
}

MAP_INFO = [
    ("basecolor", "colour, sRGB, RGB 8-bit"),
    ("normal_gl", "normal map, OpenGL convention (Y+, green up): Unity, Godot, Blender"),
    ("normal_dx", "the same normal map with green inverted, DirectX convention (Y-): Unreal"),
    ("roughness", "linear, 8-bit grey; white = rough"),
    ("metallic", "linear, 8-bit grey; 0 for non-metal, near 255 for bare metal"),
    ("height", "16-bit grey PNG; mid-grey = base plane, white = high"),
    ("ao", "ambient occlusion, linear, 8-bit grey"),
    ("orm", "packed: R = ambient occlusion, G = roughness, B = metallic (Godot ORM, Unreal)"),
    ("metallic_smoothness", "packed for Unity: RGB = metallic, A = smoothness (1 - roughness)"),
    ("opacity", "see-through mask, 8-bit grey (metal_grate_floor only)"),
]


def human_size(n):
    for unit in ("bytes", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return f"{n:.0f} {unit}" if unit == "bytes" else f"{n:.1f} {unit}"
        n /= 1024.0


def materials_of(pack):
    return [(slug, intent) for slug, _fn, _s, intent in tr.PACKS[pack]["materials"]]


def sounds_by_category(stems=None):
    out = {}
    for cat, name, var, desc, _fn, _kw in sr.SOUNDS:
        stem = sr.file_stem(cat, name, var)
        if stems is not None and stem not in stems:
            continue
        out.setdefault(cat, []).append((stem, desc))
    return out


# ---------------------------------------------------------------- texture pack docs

IMPORT_NOTES = """IMPORT NOTES - {title}

All maps are 1024 x 1024 PNG and tile seamlessly. Only basecolor is colour (sRGB); every other map is data:
turn sRGB / colour off for them. File names: <prefix>_<material>_1k_<map>.png.

UNITY (Universal Render Pipeline, Lit shader)
- Base Map: basecolor.
- Metallic Map: metallic_smoothness. Smoothness Source: Metallic Alpha. Texture import: sRGB (Color Texture) off.
- Normal Map: normal_gl. Texture import: Texture Type = Normal map.
- Height Map: height (sRGB off).
- Occlusion Map: ao (sRGB off).
- metal_grate_floor: put opacity in the alpha of the Base Map or use Alpha Clipping with your own mask setup.

GODOT 4 (ORMMaterial3D)
- Albedo > Texture: basecolor.
- ORM > Texture: orm.
- Normal Map: enable, Texture = normal_gl (Godot uses the OpenGL convention).
- Height: enable, Texture = height.

UNREAL ENGINE
- Base Color: basecolor.
- Normal: normal_dx. Texture settings: Compression Settings = Normalmap.
- orm: Compression Settings = Masks (no sRGB), sRGB unticked. In the material: R -> Ambient Occlusion,
  G -> Roughness, B -> Metallic.

BLENDER
- Principled BSDF: basecolor -> Base Color; roughness -> Roughness; metallic -> Metallic.
- Every map except basecolor: Image Texture node Color Space = Non-Color.
- normal_gl -> Normal Map node (Blender uses the OpenGL convention) -> Normal input of the BSDF.
- height -> Displacement node Height, Midlevel 0.5 (mid-grey is the base plane), then Material Output Displacement.

OTHER ENGINES
- If your engine expects DirectX normals, use normal_dx; otherwise normal_gl.
- Retro256/ holds a 256 x 256 colour map per material with at most 32 colours, for low-resolution styles;
  use point (nearest) filtering for a crisp pixel look.
"""


def pack_readme(pack, zip_name, reviewed=False, sampler=False, pack_title=None, slugs=None):
    title = pack_title or tr.PACKS[pack]["title"]
    mats = materials_of(pack) if slugs is None else slugs
    lines = [title, "=" * len(title), ""]
    lines.append(f"{len(mats)} seamless PBR materials, each as a full map set at 1024 x 1024 px plus a "
                 "256 x 256 px retro colour map (max 32 colours).")
    lines += ["", "MATERIALS"]
    for slug, intent in mats:
        lines.append(f"- {slug}: {intent}")
    lines += ["", "MAPS (per material, in 1K/<material>/)"]
    for name, info in MAP_INFO:
        lines.append(f"- {name}: {info}")
    lines += ["", "FOLDERS",
              "- 1K/<material>/   the map set",
              "- Retro256/        256 px colour maps",
              "- Previews/        a lit sphere and a 2 x 2 tiled plane per material (JPEG, 1024 px)",
              "- README.txt, LICENSE.txt, IMPORT_NOTES.txt (Unity, Godot, Unreal, Blender),",
              "  manifest.csv (every file with its SHA-256 checksum)", ""]
    lines += ["LICENCE (summary)", LICENSE_SUMMARY, "", disclosure(reviewed), ""]
    if sampler:
        lines += ["This is a free sampler of the paid packs:",
                  f"- {tr.PACKS['sbr']['title']}", f"- {tr.PACKS['wmp']['title']}", f"- {SFX_TITLE}", ""]
    return "\n".join(lines)


# ---------------------------------------------------------------- SFX docs

def sfx_readme(rows, reviewed=False, title=SFX_TITLE, sampler=False):
    cats = {}
    for r in rows:
        cats.setdefault(r["category"], []).append(r)
    lines = [title, "=" * len(title), ""]
    lines.append(f"{len(rows)} synthesized sound effects, each as WAV (48,000 Hz, 24-bit PCM) and OGG Vorbis "
                 "(48,000 Hz, quality 6). Mono, except explosions, long whooshes and magic, which are stereo "
                 "(see the channels column in manifest.csv).")
    lines += ["", "Every file: sample peak and true peak at or below -1.0 dBFS / dBTP, no DC offset, clean start "
              "and a fade-out, loudness matched within each category (max momentary loudness in manifest.csv).", ""]
    lines.append("SOUNDS")
    for cat in sr.CATEGORY_ORDER if hasattr(sr, "CATEGORY_ORDER") else cats:
        if cat not in cats:
            continue
        lines.append(f"{sr.CATEGORY_TITLES[cat]} ({len(cats[cat])}):")
        for r in cats[cat]:
            lines.append(f"- {r['file']}: {r['description']}")
    lines += ["", "FOLDERS",
              "- WAV/<category>/   24-bit WAV files",
              "- OGG/<category>/   OGG Vorbis files"]
    if not sampler:
        lines += ["- Preview/          sfx_preview_reel.mp4 (every sound with its name), sfx_highlight_30s.mp4,",
                  "                    sfx_spectrogram_sheet.png"]
    lines += ["- README.txt, LICENSE.txt, manifest.csv (file, category, description, channels, duration_s,",
              "  peak_dbfs, true_peak_dbtp, m_max_lufs, sha256)", "",
              "LICENCE (summary)", LICENSE_SUMMARY, "", disclosure(reviewed), ""]
    return "\n".join(lines)


def sampler_readme(sound_rows, reviewed=False):
    lines = [SAMPLER_TITLE, "=" * len(SAMPLER_TITLE), "",
             f"{len(SAMPLER_MATERIALS)} seamless PBR materials (1K map sets + 256 px retro colour maps) and "
             f"{len(sound_rows)} sound effects (WAV 48 kHz 24-bit + OGG), taken from three paid packs:",
             f"- {tr.PACKS['sbr']['title']}", f"- {tr.PACKS['wmp']['title']}", f"- {SFX_TITLE}", "",
             "MATERIALS"]
    for pack, slug in SAMPLER_MATERIALS:
        lines.append(f"- {pack}_{slug}: {tr.recipe(pack, slug)[2]}")
    lines += ["", "SOUNDS"]
    for r in sound_rows:
        lines.append(f"- {r['file']}: {r['description']}")
    lines += ["", "MAPS (per material)"]
    for name, info in MAP_INFO[:-1]:
        lines.append(f"- {name}: {info}")
    lines += ["", "FOLDERS",
              "- Textures/1K/<material>/, Textures/Retro256/, Textures/Previews/",
              "- Sounds/WAV/<category>/, Sounds/OGG/<category>/",
              "- README.txt, LICENSE.txt, IMPORT_NOTES.txt, manifest.csv (SHA-256 of every file)", "",
              "LICENCE (summary)", LICENSE_SUMMARY, "", disclosure(reviewed), ""]
    return "\n".join(lines)


# ---------------------------------------------------------------- store texts

def _md_list(items):
    return "\n".join(f"- {i}" for i in items)


def _zip_line(info):
    return f"`{info['zip']}` ({human_size(info['zip_size'])})"


def store_description(key, info, reviewed=False):
    """Markdown description used for itch, Gumroad and Payhip (structure from spec section 7)."""
    p = PRODUCTS[key]
    out = []
    if key in ("A", "B"):
        pack = p["pack"]
        mats = materials_of(pack)
        out.append(f"{len(mats)} seamless PBR materials for 3D games, made entirely by procedural code "
                   f"({tr.PACKS[pack]['short'].lower()}).")
        out.append("")
        out.append(f"**What you get:** {len(mats)} materials x 9 maps at 1024 x 1024 px "
                   f"({info['n_png_1k']} PNG files" + (", plus an opacity map for the grate" if pack == "wmp" else "")
                   + f"), {len(mats)} retro colour maps at 256 x 256 px (max 32 colours), and a lit sphere + "
                   "2 x 2 tiled preview of every material.")
        out.append("")
        out.append("**Maps per material:** basecolor, normal (OpenGL and DirectX), roughness, metallic, height "
                   "(16-bit), ambient occlusion, ORM (AO/roughness/metallic packed), metallic-smoothness "
                   "(packed for Unity).")
        out.append("")
        out.append("**Materials:**")
        out.append(_md_list(f"{slug.replace('_', ' ')} - {intent}" for slug, intent in mats))
        out.append("")
        out.append(f"**Download:** {_zip_line(info)} with README, LICENSE, IMPORT_NOTES and a manifest with "
                   "SHA-256 checksums.")
        out.append("")
        out.append("**Engines:** IMPORT_NOTES.txt lists the exact slots for Unity (URP Lit), Godot 4 "
                   "(ORMMaterial3D), Unreal Engine and Blender (Principled BSDF). Every map tiles without seams; "
                   "each material was checked on a 2 x 2 repeat.")
    elif key == "C":
        cats = sounds_by_category()
        n = sum(len(v) for v in cats.values())
        out.append(f"{n} synthesized sound effects for games: interface, coins and pickups, jumps, hits, "
                   "explosions, magic, whooshes, power-ups and lasers.")
        out.append("")
        out.append(f"**What you get:** {n} WAV files (48,000 Hz, 24-bit) and the same {n} as OGG Vorbis. Mono, "
                   "with stereo for explosions, long whooshes and magic. Peaks at or below -1 dBFS, no DC offset, "
                   "clean starts and fade-outs, loudness matched within each category.")
        out.append("")
        out.append("**Sounds:**")
        out.append(_md_list(f"{sr.CATEGORY_TITLES[c]}: {len(v)}" for c, v in cats.items()))
        out.append("")
        out.append("Listen to every sound before you buy: [LISTEN_URL]")
        out.append("")
        out.append(f"**Download:** {_zip_line(info)} with README, LICENSE, a manifest (channels, length, peak, "
                   "loudness and SHA-256 per file), a preview video of all sounds and a spectrogram sheet.")
        out.append("")
        out.append("**Engines:** plain WAV and OGG files work in Unity, Godot, Unreal, GameMaker, Defold, web "
                   "games and any audio middleware.")
    elif key == "D":
        out.append(f"A free sampler: {len(SAMPLER_MATERIALS)} seamless PBR materials and {len(SAMPLER_SOUNDS)} "
                   "sound effects, made entirely by procedural code.")
        out.append("")
        out.append("**Materials (1K map sets + 256 px retro maps):** "
                   + ", ".join(s.replace("_", " ") for _p, s in SAMPLER_MATERIALS) + ".")
        out.append("")
        out.append(f"**Sounds (WAV 48 kHz 24-bit + OGG):** {len(SAMPLER_SOUNDS)} files across "
                   "interface, pickups, jumps, hits, explosions, magic, whooshes, power-ups and lasers.")
        out.append("")
        out.append(f"**Download:** {_zip_line(info)} with README, LICENSE, IMPORT_NOTES and a manifest.")
        out.append("")
        out.append("**The full packs:**")
        out.append(_md_list([f"{tr.PACKS['sbr']['title']}: [URL_A]", f"{tr.PACKS['wmp']['title']}: [URL_B]",
                             f"{SFX_TITLE}: [URL_C]"]))
    elif key == "E":
        n = sum(len(v) for v in sounds_by_category().values())
        out.append(f"A page with a button for each of the {n} sounds in {SFX_TITLE}, grouped by category. "
                   "Click to listen. Works offline; nothing loads from outside the page.")
        out.append("")
        out.append("These are small mono OGG previews (about 96 kbps); the paid pack has 48 kHz 24-bit WAV and "
                   "full-quality OGG files: [URL_C]")
    if key in ("A", "B", "C"):
        out.append("")
        out.append("Free sampler with 3 materials and 15 sounds: [URL_D]")
    out.append("")
    out.append(LICENSE_SUMMARY if key != "E" else "The sounds on this page are previews; the licence comes with "
               "the paid pack.")
    out.append("")
    out.append(disclosure(reviewed))
    return "\n".join(out)


def md_to_html(md):
    """Tiny converter for the description markdown used here (paragraphs, bullet lists, bold, code)."""
    import html
    import re
    out, in_list = [], False
    for line in md.split("\n"):
        esc = html.escape(line)
        esc = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", esc)
        esc = re.sub(r"`(.+?)`", r"<code>\1</code>", esc)
        if line.startswith("- "):
            if not in_list:
                out.append("<ul>")
                in_list = True
            out.append(f"<li>{esc[2:]}</li>")
            continue
        if in_list:
            out.append("</ul>")
            in_list = False
        if line.strip():
            out.append(f"<p>{esc}</p>")
    if in_list:
        out.append("</ul>")
    return "\n".join(out) + "\n"


def itch_md(key, info, reviewed=False):
    p = PRODUCTS[key]
    kind = "HTML (\"This file will be played in the browser\", embed 1280 x 720)" if key == "E" else "Downloadable"
    lines = [f"# {p['title']}", "",
             f"**Title:** {p['title']}", f"**Short description / tagline ({len(p['tagline'])} chars):** {p['tagline']}",
             "**Classification:** Game assets", f"**Kind of project:** {kind}", "**Release status:** Released",
             f"**Pricing:** {p['price']}", f"**Upload:** {p['zip']} ({human_size(info['zip_size'])})",
             f"**Tags ({len(p['tags'])}):** {', '.join(p['tags'])}",
             f"**AI disclosure:** Yes. Types: {' + '.join(p['ai'])}",
             "**Cover image:** cover_630x500.png", "**Screenshots:** screenshot_01.png ... in order",
             "**Visibility:** Public", "", "## Description", "", store_description(key, info, reviewed), ""]
    return "\n".join(lines)


def shop_md(key, info, store, reviewed=False):
    p = PRODUCTS[key]
    lines = [f"# {p['title']} ({store})", "", f"**Product name:** {p['title']}", "**Type:** Digital product",
             "**Price:** $5 (buyers may pay more)" if key != "D" else "**Price:** $0+ (free, pay what you want)",
             f"**File:** {p['zip']} ({human_size(info['zip_size'])})",
             "**Cover image:** gumroad_cover_1280x720.png; **thumbnail:** thumb_1000x1000.png",
             "", "## Description", "", store_description(key, info, reviewed), ""]
    return "\n".join(lines)


def unity_md(key, info, reviewed=False):
    p = PRODUCTS[key]
    tech = []
    if key in ("A", "B"):
        tech = ["1024 x 1024 PNG map sets, tileable", "Maps: basecolor, normal (OpenGL/DirectX), roughness, "
                "metallic, height (16-bit), AO, ORM, metallic-smoothness (URP Lit Metallic Map)",
                "256 x 256 retro colour maps (max 32 colours)", "Works with the URP Lit shader; Unity materials are "
                "to be set up and validated on the owner's PC before upload (phase 2)"]
    elif key == "C":
        tech = ["WAV 48 kHz 24-bit + OGG Vorbis 48 kHz", "Mono; stereo for explosions, long whooshes and magic",
                "Sample peak and true peak <= -1 dBFS / dBTP, loudness matched within categories"]
    lines = [f"# {p['title']} (Unity Asset Store, phase 2)", "",
             f"**Package title:** {p['title']}", f"**Category:** {p['unity_category']}",
             f"**Price:** {p['unity_price']}", "**Key images:** unity/card_420x280.png, unity/cover_1950x1300.png, "
             "unity/icon_160x160.png, unity/social_1200x630.png", "", "## Technical details", "",
             _md_list(tech), "", "## Description", "", store_description(key, info, reviewed), ""]
    return "\n".join(lines)


# ---------------------------------------------------------------- handover (Hebrew)

def handover_he(infos, out_dir_name="game-asset-packs"):
    def z(k):
        return f"`{PRODUCTS[k]['dir']}/dist/{PRODUCTS[k]['zip']}`"
    tags = {k: ", ".join(PRODUCTS[k]["tags"]) for k in "ABCD"}
    return f"""# חבילות נכסים למשחקים - מה נמרוד לוחץ (handover)

כל הקבצים נמצאים בתיקייה `{out_dir_name}`. כל ערך להדבקה נמצא ב-`store/<מוצר>/itch.md`.
שום דבר לא עולה לפני שאתה רואה את גיליונות התצוגה ואת סרטון הצלילים (ראה שלב 0).

## 0. לפני הכול: לראות ולאשר
1. פתח את `store/A_stone_brick_ruins/screenshot_01.png` ו-`screenshot_02.png` (כל 15 החומרים של חבילה A).
2. פתח את `store/B_wood_metal_panels/screenshot_01.png` ו-`screenshot_02.png` (חבילה B).
3. צפה ב-`review/sfx_preview_reel.mp4` עם אוזניות (כל 100 הצלילים, כל אחד עם השם שלו).
4. אם משהו נראה או נשמע רע: כתוב לי את שם הקובץ ואני מחליף אותו.
5. רק אחרי שראית ושמעת הכול: אמור לי "בדקתי". אז אני מוסיף לטקסט את המשפט "Every material and sound was reviewed by a person before release." (בלי זה המשפט לא מופיע, כי זה צריך להיות אמת).

## 1. פעם אחת: חשבון itch.io (רק אתה)
1. היכנס ל-itch.io עם החשבון שלך (אני לא פותח חשבונות).
2. Settings > Payment / Payouts: בחר **Payouts** (itch גובה ומשלם לך), שיטת תשלום **PayPal** (או Payoneer).
3. Revenue share: להשאיר **10%** (ברירת המחדל).
4. מלא בעצמך את **שאלון המס** (tax interview): Individual, Israel, מספר תעודת זהות כ-TIN. אני לא מקליד אותו. זה לא ייעוץ מס; ייתכן שתצטרך תיק עוסק פטור וקבלות.

## 2. עמוד A (אבן ולבנים)
1. Dashboard > Create new project.
2. Title: `{PRODUCTS['A']['title']}`
3. Short description: הטקסט בשורת tagline ב-`store/A_stone_brick_ruins/itch.md`.
4. Classification: **Game assets**. Kind of project: **Downloadable**. Release status: **Released**.
5. Pricing: **Paid**, **$5.00**, סמן "Let people pay more" (אם הניסוח שונה, בחר את האפשרות לאפשר תשלום גבוה יותר).
6. Uploads: העלה את {z('A')} ({infos['A']['zip_size_h']}).
7. Description: הדבק את התוכן של `store/A_stone_brick_ruins/itch.html` (או את הטקסט תחת Description ב-itch.md).
8. Tags (בדיוק אלה): `{tags['A']}`
9. AI disclosure: **Yes**, וסמן **Code** + **Graphics**. לעולם לא להקליד תגיות `no-ai` או `ai-generated`.
10. Cover image: `cover_630x500.png`. Screenshots: `screenshot_01.png` עד האחרון, לפי הסדר.
11. Visibility: **Public**. Save.

## 3. עמוד B (עץ ומתכת)
כמו שלב 2, מתוך `store/B_wood_metal_panels/`:
- Title: `{PRODUCTS['B']['title']}`
- קובץ: {z('B')} ({infos['B']['zip_size_h']})
- Tags: `{tags['B']}`
- AI disclosure: **Yes**, **Code** + **Graphics**. מחיר **$5.00** + "Let people pay more".

## 4. עמוד C (100 צלילים)
כמו שלב 2, מתוך `store/C_synth_sfx_100/`:
- Title: `{PRODUCTS['C']['title']}`
- קובץ: {z('C')} ({infos['C']['zip_size_h']})
- Tags: `{tags['C']}`
- AI disclosure: **Yes**, **Code** + **Sound**. מחיר **$5.00** + "Let people pay more".
- בתיאור יש `[LISTEN_URL]`: אחרי שלב 6 מחליפים אותו בכתובת של עמוד ההאזנה.

## 5. עמוד D (דוגמית חינם)
כמו שלב 2, מתוך `store/D_free_sampler/`:
- Title: `{PRODUCTS['D']['title']}`
- קובץ: {z('D')} ({infos['D']['zip_size_h']})
- Pricing: **No payments** (או "$0 or donate").
- Tags: `{tags['D']}`
- AI disclosure: **Yes**, **Code** + **Graphics** + **Sound**.

## 6. עמוד E (האזנה בדפדפן)
1. Create new project. Title: `{PRODUCTS['E']['title']}`. Kind of project: **HTML**.
2. העלה את {z('E')} ({infos['E']['zip_size_h']}) וסמן "This file will be played in the browser".
3. Embed size: **1280 x 720**. Pricing: **No payments**. AI disclosure: **Yes**, **Code** + **Sound**. Cover: `store/E_listen_page/cover_630x500.png`.
4. Save, העתק את הכתובת של העמוד, והדבק אותה במקום `[LISTEN_URL]` בתיאור של עמוד C.

## 7. קישורים בין העמודים
אחרי שכל העמודים קיימים: בכל תיאור יש `[URL_A]`, `[URL_B]`, `[URL_C]`, `[URL_D]`. החלף כל אחד בכתובת של העמוד המתאים (Edit > Description > Save).

## 8. רשות: חבילה משולבת
itch > Bundles > צור "Code-Made Asset Starter Bundle (A + B + C)", מחיר **$11**.

## 9. רשות: מראות (Gumroad / Payhip)
אין להם תנועה משלהם. אם רוצה: מוצר דיגיטלי, מחיר $5, קובץ וטקסט מ-`gumroad.md` / `payhip.md`, תמונות `gumroad_cover_1280x720.png` + `thumb_1000x1000.png`. ב-Gumroad התשלום לבנק ישראלי בשקלים, מינימום $100.

## 10. שלב 2: Unity Asset Store (רק במחשב שלך, אחרי ש-itch חי)
1. Unity ID + פרופיל מוכר ב-publisher.unity.com, אימות דו-שלבי, פרופיל תשלום PayPal, פרטי מס בעצמך.
2. ב-Unity 2022.3 ומעלה: Package Manager > My Assets > "Asset Store Publishing Tools". Tools > Asset Store > Validator, לתקן מה שהוא מראה, ואז Uploader. Claude Code במחשב שלך יכול להכין את החומרים; אתה לוחץ Upload.
3. כותרת, קטגוריה ומחיר מ-`unity.md` (A ו-B: $9.99, C: $7.99), תמונות מ-`store/<מוצר>/unity/`.

## 11. ציפיות כסף (כנות)
חודש 1: 0-50 ש"ח. חודש 3: 0-200 ש"ח לשלוש החבילות יחד, כנראה קרוב לתחתית. תשלום ראשון מ-itch בערך 3-5 שבועות אחרי המכירה הראשונה. על מכירה של $5 נשאר בערך $4.05 לפני עמלות PayPal ומס.
"""
