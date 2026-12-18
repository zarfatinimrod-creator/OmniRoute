"""S10: the mask hash must see through a recolour, a flip, a quarter turn and a quarter-tile
shift (all score below the threshold) while different artwork scores above it."""
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)

import numpy as np  # noqa: E402
from PIL import Image, ImageDraw  # noqa: E402

from designcat import maskhash, registry, render  # noqa: E402

NEED = maskhash.min_bits()


def chromium_available():
    if not shutil.which("node"):
        return False
    probe = subprocess.run(["node", "-e", "require('playwright')"], capture_output=True)
    return probe.returncode == 0


def svg_parts(text):
    head, rest = text.split("<svg", 1)
    i = rest.index(">")
    return head, "<svg" + rest[: i + 1], rest[i + 1: rest.rindex("</svg>")]


def recolour(text, seed):
    """Swap every colour for a different one, keeping colours apart from each other."""
    rng = random.Random(seed)
    cols = sorted(set(re.findall(r"#[0-9a-f]{6}", text)))
    new = {}
    for c in cols:
        while True:
            n = "#%06x" % rng.randrange(1 << 24)
            far = all(max(abs(int(n[k:k + 2], 16) - int(m[k:k + 2], 16)) for k in (1, 3, 5)) > 60
                      for m in list(new.values()) + ["#ffffff"])
            if far:
                break
        new[c] = n
    return re.sub(r"#[0-9a-f]{6}", lambda m: new[m.group(0)], text)


def flip(text, w, h):
    head, tag, inner = svg_parts(text)
    return head + tag + '<g transform="translate(%d 0) scale(-1 1)">%s</g></svg>' % (w, inner)


def quarter_turn(text, w, h):
    head, tag, inner = svg_parts(text)
    tag = re.sub(r'viewBox="[^"]*"', 'viewBox="0 0 %d %d"' % (h, w), tag)
    tag = re.sub(r'\bwidth="[^"]*"', 'width="%d"' % h, tag, count=1)
    tag = re.sub(r'\bheight="[^"]*"', 'height="%d"' % w, tag, count=1)
    return head + tag + '<g transform="translate(%d 0) rotate(90)">%s</g></svg>' % (h, inner)


def quarter_shift(text, w, h):
    """The tile moved by a quarter of its width and height, wrapping around."""
    head, tag, inner = svg_parts(text)
    copies = "".join('<g transform="translate(%g %g)">%s</g>' % (ox, oy, inner)
                     for ox in (-w / 4, 3 * w / 4) for oy in (-h / 4, 3 * h / 4))
    return head + tag + copies + "</svg>"


class SyntheticHashTest(unittest.TestCase):
    def art(self):
        im = Image.new("RGB", (1024, 1024), (250, 245, 235))
        d = ImageDraw.Draw(im)
        d.ellipse([100, 120, 600, 520], outline=(40, 40, 40), width=18)
        d.rectangle([640, 600, 960, 980], fill=(180, 90, 60))
        for k in range(8):
            d.line([(80, 600 + 45 * k), (560, 640 + 45 * k)], fill=(60, 110, 90), width=10)
        return np.array(im)

    def bits(self, arr):
        return maskhash.mask_bits(np.array(Image.fromarray(arr).resize((256, 256), Image.LANCZOS)))

    def test_exact_transforms_score_zero(self):
        a = self.art()
        ha = self.bits(a)
        self.assertEqual(maskhash.distance(ha, self.bits(a[:, ::-1])), 0)
        self.assertEqual(maskhash.distance(ha, self.bits(np.rot90(a).copy())), 0)
        self.assertEqual(maskhash.distance(ha, self.bits(np.roll(a, 256, axis=1)), shifts=True), 0)

    def test_hex_round_trip(self):
        h = self.bits(self.art())
        self.assertTrue((maskhash.from_hex(maskhash.to_hex(h)) == h).all())

    def test_render_size_is_enforced(self):
        with self.assertRaises(ValueError):
            maskhash.mask_bits(np.zeros((100, 100, 3), np.uint8))


@unittest.skipUnless(chromium_available(), "node with playwright is needed to render")
class RenderedTransformTest(unittest.TestCase):
    """Transforms are applied to the SVG and rendered by the same Chromium path the build uses."""

    @classmethod
    def setUpClass(cls):
        registry.load_all()
        cls.tmp = tempfile.mkdtemp(prefix="designcat-test-")
        cls.samples = {}
        jobs = []
        for fid in ("QG04", "CF03", "SS06"):
            spec = registry.REGISTRY[fid]
            text = spec.fn(random.Random("unit-test:%s" % fid)).doc.to_string()
            w, h = spec.width, spec.height
            variants = {"orig": text, "recolour": recolour(text, fid), "flip": flip(text, w, h),
                        "turn": quarter_turn(text, w, h)}
            if spec.tiled:
                variants["shift"] = quarter_shift(text, w, h)
            cls.samples[fid] = variants
            for name, body in variants.items():
                path = os.path.join(cls.tmp, "%s-%s.svg" % (fid, name))
                with open(path, "w", encoding="utf-8") as fh:
                    fh.write(body)
                jobs.append(dict(svg=path, out=path[:-4] + ".png", width=256, height=256,
                                 stretch=True, background="#ffffff"))
        render.render(jobs, workers=3)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def bits(self, fid, name):
        rgb = np.array(Image.open(os.path.join(self.tmp, "%s-%s.png" % (fid, name))).convert("RGB"))
        return maskhash.mask_bits(rgb)

    def test_same_artwork_scores_below_the_threshold(self):
        for fid, variants in self.samples.items():
            tiled = registry.REGISTRY[fid].tiled
            base = self.bits(fid, "orig")
            for name in variants:
                if name == "orig":
                    continue
                with self.subTest(fid=fid, transform=name):
                    d = maskhash.distance(base, self.bits(fid, name), shifts=tiled)
                    self.assertLess(d, NEED)

    def test_different_artwork_scores_above_the_threshold(self):
        a, b, c = self.bits("QG04", "orig"), self.bits("SS06", "orig"), self.bits("CF03", "orig")
        self.assertGreaterEqual(maskhash.distance(a, b, shifts=True), NEED)
        self.assertGreaterEqual(maskhash.distance(a, c, shifts=True), NEED)


if __name__ == "__main__":
    unittest.main()
