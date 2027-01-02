"""Find the Inter font (SIL OFL 1.1) on this system for text in images and the reel.

The font file is only used to draw text into images/video; it is never shipped in a pack.
Set GAMEPACKS_FONT_DIR to a folder with Inter-*.otf/ttf to override the system lookup."""

import functools
import os
import subprocess

from PIL import ImageFont


@functools.lru_cache(maxsize=None)
def font_path(weight="Regular"):
    env = os.environ.get("GAMEPACKS_FONT_DIR")
    if env:
        for ext in (".otf", ".ttf"):
            p = os.path.join(env, f"Inter-{weight}{ext}")
            if os.path.exists(p):
                return p
    try:
        p = subprocess.run(["fc-match", "-f", "%{file}", f"Inter:style={weight}"], capture_output=True,
                           text=True, check=True).stdout.strip()
        if p and "inter" in os.path.basename(p).lower():
            return p
    except (OSError, subprocess.CalledProcessError):
        pass
    raise FileNotFoundError("Inter font not found: install it (SIL OFL 1.1) or set GAMEPACKS_FONT_DIR")


def font(size, weight="Regular"):
    return ImageFont.truetype(font_path(weight), size)
