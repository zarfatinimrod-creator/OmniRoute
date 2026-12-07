"""Shared helpers for the tests: put the code folder on sys.path, and probe optional tools."""

import os
import shutil
import subprocess
import sys

CODE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if CODE_DIR not in sys.path:
    sys.path.insert(0, CODE_DIR)


def browser_available():
    """True when node can load Playwright and ffmpeg/ffprobe exist (integration tests need them)."""
    if not (shutil.which("node") and shutil.which("ffmpeg") and shutil.which("ffprobe")):
        return False
    try:
        res = subprocess.run(["node", "-e", "require('playwright')"], capture_output=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        return False
    return res.returncode == 0
