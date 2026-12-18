"""Product E: a static, offline listen page (index.html + small mono OGG previews)."""

import html
import os
import subprocess

from . import sfx_recipes as sr

PAGE = """<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Synth Game SFX - listen</title>
<style>
:root {{ color-scheme: dark; --bg:#121417; --card:#1b1e23; --fg:#e8e4dc; --dim:#9a958d; --acc:#e0a040; }}
* {{ box-sizing: border-box; }}
body {{ margin:0; background:var(--bg); color:var(--fg); font:15px/1.4 system-ui, -apple-system, "Segoe UI", sans-serif; }}
main {{ max-width:1180px; margin:0 auto; padding:20px 16px 40px; }}
h1 {{ font-size:22px; margin:0 0 4px; }}
p.note {{ color:var(--dim); margin:0 0 16px; }}
h2 {{ font-size:15px; color:var(--acc); text-transform:uppercase; letter-spacing:.06em; margin:22px 0 8px; }}
.grid {{ display:grid; grid-template-columns:repeat(auto-fill, minmax(170px, 1fr)); gap:8px; }}
button {{ background:var(--card); color:var(--fg); border:1px solid #2a2e35; border-radius:8px; padding:9px 10px;
  text-align:left; font:inherit; cursor:pointer; min-height:44px; }}
button:hover {{ border-color:var(--acc); }}
button.playing {{ border-color:var(--acc); background:#2a2318; }}
button small {{ display:block; color:var(--dim); font-size:12px; }}
</style></head>
<body><main>
<h1>Synth Game SFX - {count} sounds</h1>
<p class="note">Click a button to play. These are small mono previews; the pack has 48 kHz 24-bit WAV and full-quality OGG files.</p>
{sections}
</main>
<script>
const audio = new Audio();
let current = null;
document.querySelectorAll('button[data-src]').forEach((b) => {{
  b.addEventListener('click', () => {{
    if (current) current.classList.remove('playing');
    current = b; b.classList.add('playing');
    audio.src = b.dataset.src; audio.currentTime = 0;
    audio.play().catch(() => {{}});
  }});
}});
audio.addEventListener('ended', () => {{ if (current) current.classList.remove('playing'); }});
</script>
</body></html>
"""


def build_listen_page(rows, out_dir):
    """rows: SFX rows (file, category, description, wav). Writes index.html + sounds/<cat>/<stem>.ogg."""
    os.makedirs(out_dir, exist_ok=True)
    by_cat = {}
    for r in rows:
        by_cat.setdefault(r["category"], []).append(r)
    sections = []
    for cat, rs in by_cat.items():
        btns = []
        for r in rs:
            rel = f"sounds/{cat}/{r['file']}.ogg"
            dst = os.path.join(out_dir, rel)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", r["wav"],
                            "-fflags", "+bitexact", "-flags:a", "+bitexact", "-map_metadata", "-1",
                            "-ac", "1", "-ar", "48000", "-c:a", "libvorbis", "-b:a", "96k", dst], check=True)
            label = r["file"][4:]
            btns.append(f'<button data-src="{html.escape(rel)}">{html.escape(label)}'
                        f'<small>{html.escape(r["description"])}</small></button>')
        sections.append(f"<h2>{html.escape(sr.CATEGORY_TITLES[cat])} ({len(rs)})</h2>\n"
                        f"<div class=\"grid\">\n" + "\n".join(btns) + "\n</div>")
    page = PAGE.format(count=len(rows), sections="\n".join(sections))
    with open(os.path.join(out_dir, "index.html"), "w", encoding="utf-8") as fh:
        fh.write(page)
    return os.path.join(out_dir, "index.html")


def page_sources(index_html):
    """All data-src values in the page (used by verify)."""
    import re
    with open(index_html, encoding="utf-8") as fh:
        return re.findall(r'data-src="([^"]+)"', fh.read())
