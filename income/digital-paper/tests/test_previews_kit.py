"""Preview images, the store kit and the owner's steps. Synthetic papers, no browser."""

import os
import re
import sys
import tempfile
import unittest
import zipfile

import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import dpaper  # noqa: E402
from dpaper import kit, previews  # noqa: E402

import build  # noqa: E402


def paper(seed, size=2400):
    rng = np.random.default_rng(seed)
    base = rng.integers(60, 230, 3)
    x = np.arange(size)
    stripes = ((x // 40) % 2)[None, :, None] * 25
    img = np.clip(base[None, None, :] + stripes + np.zeros((size, 1, 1)), 0, 255).astype(np.uint8)
    return Image.fromarray(img)


class PreviewsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sheets = [paper(i) for i in range(6)]

    def test_four_previews_are_1200_by_800(self):
        imgs = [previews.grid(self.sheets), previews.repeat_2x2(self.sheets[0]),
                previews.mockup(self.sheets, (190, 90, 70), (60, 60, 60), seed=1), previews.swatch(self.sheets[3])]
        for im in imgs:
            self.assertEqual(im.size, (1200, 800))
            self.assertEqual(im.mode, "RGB")
            self.assertGreater(float(np.asarray(im.convert("L")).std()), 3)

    def test_mockup_is_repeatable(self):
        a = previews.mockup(self.sheets, (190, 90, 70), (60, 60, 60), seed=3)
        b = previews.mockup(self.sheets, (190, 90, 70), (60, 60, 60), seed=3)
        self.assertEqual(a.tobytes(), b.tobytes())


class KitTest(unittest.TestCase):
    def test_logo_and_banner_sizes(self):
        lg = kit.logo()
        self.assertGreaterEqual(min(lg.size), 500)
        self.assertEqual(lg.size[0], lg.size[1])
        bn = kit.banner([paper(i, 400) for i in range(6)], lg)
        self.assertEqual(bn.size, (1220, 250))

    def test_application_carries_the_given_store_name_only(self):
        md = kit.application_md("Example Store Name", 8, 6)
        self.assertIn("Example Store Name", md)
        for site in ("Payhip", "Gumroad", "itch.io", "Adobe Stock", "TeePublic"):
            self.assertIn(site, md)
        self.assertIn("no image-generation model", kit.reason_text(8, 6))
        self.assertNotRegex(md, r"https?://|www\.")

    def test_ownership_line(self):
        self.assertTrue(kit.ownership_line().startswith("Creative Fabrica account ID ends in NN"))

    def test_owner_steps(self):
        schedule = [(1, ["A Name", "B Name"]), (2, ["C Name"])]
        steps = kit.owner_steps_he("Example Store Name", schedule, {"A Name": "A.zip", "B Name": "B.zip", "C Name": "C.zip"})
        first = re.search(r"^1\. (.*)$", steps, re.M).group(1)
        self.assertIn("Designers Terms", first)
        self.assertIn("V1.5", first)
        self.assertIn("עוצרים", steps.split("\n4.")[0])
        self.assertNotIn("!", steps)
        self.assertNotRegex(steps, r"https?://|www\.")
        self.assertRegex(steps, "[֐-׿]")
        nums = [int(n) for n in re.findall(r"^(\d+)\. ", steps, re.M)]
        self.assertEqual(nums, list(range(1, len(nums) + 1)))
        self.assertIn("`zips/C.zip`", steps)


class BuildPiecesTest(unittest.TestCase):
    def test_flat_zip_with_fixed_dates(self):
        with tempfile.TemporaryDirectory() as d:
            a = os.path.join(d, "A_B.jpg")
            with open(a, "wb") as fh:
                fh.write(b"x" * 100)
            z1 = build.write_zip(os.path.join(d, "one.zip"), [("A_B.jpg", a)])
            z2 = build.write_zip(os.path.join(d, "two.zip"), [("A_B.jpg", a)])
            with zipfile.ZipFile(z1) as z:
                self.assertEqual(z.namelist(), ["A_B.jpg"])
                self.assertEqual(z.getinfo("A_B.jpg").date_time, build.ZIP_TIME)
            with open(z1, "rb") as f1, open(z2, "rb") as f2:
                self.assertEqual(f1.read(), f2.read())

    def test_output_inside_the_repository_is_refused(self):
        inside = os.path.join(dpaper.HERE, "out-test")
        with self.assertRaises(SystemExit):
            build.main(["--out", inside, "--seed", "x", "--adobe", inside])
        self.assertFalse(os.path.exists(inside))

    def test_seed_is_required(self):
        env = os.environ.pop("DIGITALPAPER_SEED", None)
        try:
            with self.assertRaises(SystemExit):
                build.parse_args(["--out", "x", "--adobe", "y"])
        finally:
            if env is not None:
                os.environ["DIGITALPAPER_SEED"] = env

    def test_label_text_uses_the_stroke_alphabet(self):
        self.assertEqual(build.label_text("Garden_Trellis_Dove_Grey"), "garden trellis dove grey")
        self.assertRegex(build.label_text("A&B (c) 2!"), r"^[a-z0-9 .\-]*$")


class HygieneTest(unittest.TestCase):
    def test_code_folder_is_clean(self):
        self.assertEqual(dpaper.scan_code_folder(dpaper.HERE, dpaper.private_words()), [])

    def test_scanner_finds_planted_problems(self):
        with tempfile.TemporaryDirectory() as d:
            with open(os.path.join(d, "a.py"), "w", encoding="utf-8") as fh:
                fh.write("x = 'someone" + "@" + "example.org'\ny = 'Planted Words'\n")
            with open(os.path.join(d, "b.png"), "wb") as fh:
                fh.write(b"\x89PNG")
            bad = dpaper.scan_code_folder(d, ["planted words"])
            self.assertTrue(any("e-mail" in b for b in bad))
            self.assertTrue(any("output file" in b for b in bad))
            self.assertTrue(any("private word" in b for b in bad))


if __name__ == "__main__":
    unittest.main()
