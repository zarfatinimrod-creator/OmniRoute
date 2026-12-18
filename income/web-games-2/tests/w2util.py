"""Shared helpers for the web-games-2 tests (no network: Node runs local files only)."""

import json
import os
import subprocess
import sys

TESTS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TESTS)
TOOLS = os.path.join(ROOT, "tools")
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)

import checks  # noqa: E402  (tools/checks.py)

FULL = os.environ.get("W2_FULL") == "1"


def read(path, n=-1):
    with open(path, encoding="utf-8", errors="replace") as f:
        return f.read(n)


def levels(game):
    return checks.load_levels(os.path.join(ROOT, game, "game", "js", "levels.js"))


def probe(request, timeout=1800):
    """Run tests/js_probe.js with one JSON request and return its JSON answer."""
    r = subprocess.run(["node", os.path.join(TESTS, "js_probe.js")], input=json.dumps(request),
                       capture_output=True, text=True, timeout=timeout, check=False)
    if r.returncode != 0:
        raise AssertionError("js_probe failed: " + r.stderr[-2000:])
    return json.loads(r.stdout)


def node(script, args, timeout=3600):
    """Run a Node script under ROOT and return its stdout (raises with stderr on failure)."""
    r = subprocess.run(["node", os.path.join(ROOT, script)] + list(args), capture_output=True, text=True,
                       timeout=timeout, check=False, cwd=ROOT)
    if r.returncode != 0:
        raise AssertionError("%s failed: %s" % (script, r.stderr[-2000:]))
    return r.stdout


def chapters(data):
    out = []
    for ch in data["chapters"]:
        out.append(data["levels"][ch["first"] - 1:ch["first"] - 1 + ch["count"]])
    return out


def rl_entry_to_level(e):
    w, h, k, c, sol, start, pins = e
    return {"w": w, "h": h, "k": k, "c": c, "sol": sol, "start": start, "pins": pins}


def bw_entry_to_level(e):
    n, gate, winch, posts, pieces, start, par, sol = e
    return {"n": n, "gate": gate, "winch": winch, "posts": posts, "pieces": pieces, "start": start, "par": par,
            "sol": sol}
