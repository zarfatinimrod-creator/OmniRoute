"""Shared test helpers: paths, running small Node snippets against the real engine, loading levels."""
import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GAME = os.path.join(ROOT, "game")
TOOLS = os.path.join(ROOT, "tools")
LEVELS_JS = os.path.join(GAME, "js", "levels.js")

if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)

# Every snippet starts with the engine and the level set loaded as Q and L.
PRELUDE = "const Q = require('./game/js/engine.js'); const L = require('./game/js/levels.js');\n"


def node_json(code, timeout=600):
    """Run `code` in Node (cwd = project root) and parse the last line it prints as JSON."""
    out = subprocess.run(["node", "-e", PRELUDE + code], cwd=ROOT, capture_output=True, text=True,
                         timeout=timeout)
    if out.returncode != 0:
        raise AssertionError("node failed: " + out.stderr[-2000:])
    return json.loads(out.stdout.strip().splitlines()[-1])


def run(cmd, timeout=900, **kw):
    """Run a command in the project root; raise with its output if it fails."""
    out = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, timeout=timeout, **kw)
    if out.returncode != 0:
        raise AssertionError("%s failed (%d):\n%s\n%s" % (cmd, out.returncode, out.stdout[-3000:],
                                                         out.stderr[-3000:]))
    return out


def same_path(a, b):
    return list(a) == list(b) or list(a) == list(reversed(b))
