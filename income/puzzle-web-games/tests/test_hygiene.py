"""The folder is published in a public repository: no email address, no key or token, no personal
detail and no machine path in any file, and no network call in the game code outside the two
portal SDK adapters."""
import os
import re
import unittest

from helpers import GAME, ROOT

SKIP_DIRS = {"__pycache__", "node_modules"}
BINARY = (".woff", ".woff2", ".png", ".gif", ".mp4", ".zip", ".pyc")

EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+\.[A-Za-z]{2,}")
TOKENS = [
    re.compile(r"\b(?:sk|pk|rk)-[A-Za-z0-9_-]{16,}"),
    re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}"),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(r"\bxox[abpr]-[A-Za-z0-9-]{10,}"),
    re.compile(r"\bAIza[0-9A-Za-z_-]{30,}"),
    re.compile(r"\b[0-9a-f]{32,}\b"),
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
]
PATHS = ["/tmp/", "/home/", "/root/", "scratchpad", "C:\\Users", "D:/", "OneDrive"]


def text_files():
    for base, dirs, files in os.walk(ROOT):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS and not d.startswith(".git")]
        for fn in files:
            if fn.endswith(BINARY):
                continue
            yield os.path.join(base, fn)


class HygieneTest(unittest.TestCase):
    def test_no_secrets_paths_or_addresses(self):
        me = os.path.abspath(__file__)
        problems = []
        for p in text_files():
            if os.path.abspath(p) == me:
                continue
            with open(p, encoding="utf-8", errors="replace") as f:
                text = f.read()
            rel = os.path.relpath(p, ROOT)
            for m in EMAIL.finditer(text):
                problems.append("%s: address %s" % (rel, m.group(0)))
            for rx in TOKENS:
                if rx.search(text):
                    problems.append("%s: looks like a key or token (%s)" % (rel, rx.pattern))
            for s in PATHS:
                if s in text:
                    problems.append("%s: machine path %r" % (rel, s))
        self.assertEqual(problems, [])

    def test_network_only_in_the_portal_adapters(self):
        net = re.compile(r"\bfetch\(|XMLHttpRequest|WebSocket|sendBeacon|navigator\.connection|https?://")
        allowed = {os.path.join("js", "adapters", "crazygames.js"),
                   os.path.join("js", "adapters", "gamedistribution.js")}
        found = []
        for base, _, files in os.walk(GAME):
            for fn in files:
                if not fn.endswith((".js", ".html", ".css")):
                    continue
                rel = os.path.relpath(os.path.join(base, fn), GAME)
                with open(os.path.join(base, fn), encoding="utf-8") as f:
                    text = f.read()
                # the OFL notice and comments may name URLs; code may not
                code = re.sub(r"/\*.*?\*/|(?<![:\"'])//[^\n]*", "", text, flags=re.S)
                if net.search(code) and rel not in allowed:
                    found.append(rel)
        self.assertEqual(found, [])

    def test_no_math_random_or_clock_in_the_engine(self):
        with open(os.path.join(GAME, "js", "engine.js"), encoding="utf-8") as f:
            engine = re.sub(r"/\*.*?\*/|//[^\n]*", "", f.read(), flags=re.S)
        for word in ("Math.random", "Date.now", "performance.now", "new Date()"):
            self.assertFalse(word in engine, word)


if __name__ == "__main__":
    unittest.main()
