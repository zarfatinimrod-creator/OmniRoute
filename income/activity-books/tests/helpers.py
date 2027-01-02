"""Test helpers: puts the project on sys.path and finds the fonts, if present."""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)


def font_folder():
    """The folder holding the pinned fonts (env ACTIVITY_FONT_DIR), or None."""
    folder = os.environ.get("ACTIVITY_FONT_DIR")
    if not folder:
        return None
    from abooks import fonts
    try:
        fonts.verify(folder)
    except fonts.FontError:
        return None
    return folder
