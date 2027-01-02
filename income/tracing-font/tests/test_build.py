"""Full build into a temp folder, the acceptance checks on it, repeatability and the CLI guards."""
import hashlib
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)

from tracingfont import checks, construct, docs, params as P  # noqa: E402
from tracingfont.fontbuild import family_metrics  # noqa: E402
from tracingfont.layout import layout_all  # noqa: E402
from tracingfont.pipeline import build  # noqa: E402


def digest(root):
    out = {}
    for sub in ("fonts", "zip"):
        for d, _, files in os.walk(os.path.join(root, sub)):
            for name in files:
                p = os.path.join(d, name)
                with open(p, "rb") as f:
                    out[os.path.relpath(p, root)] = hashlib.sha256(f.read()).hexdigest()
    return out


class FullBuild(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="tracing-font-test-")
        cls.out = os.path.join(cls.tmp, "a")
        os.makedirs(cls.out)
        build(cls.out)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_acceptance_checks_pass(self):
        results = checks.run(self.out)
        self.assertEqual(len(results), 15)
        failed = [(k, d) for k, ok, d in results if not ok]
        self.assertEqual(failed, [])

    def test_second_build_is_identical(self):
        other = os.path.join(self.tmp, "b")
        os.makedirs(other)
        build(other)
        a, b = digest(self.out), digest(other)
        self.assertEqual(len(a), 7)  # 6 fonts + the zip (which holds the PDFs)
        self.assertEqual(a, b)

    def test_free_sample_embeds_no_alef_bet_steps_font(self):
        """The free sample is given away: a font subset in it (with its cmap) is a usable
        copy of the paid font. Only DejaVu Sans, for the English text, may be embedded."""
        path = os.path.join(self.out, "free-sample", "alef-bet-steps-free-sample.pdf")
        listing = subprocess.run(["pdffonts", path], capture_output=True, text=True,
                                 check=True).stdout
        names = [line.split()[0] for line in listing.splitlines()[2:] if line.strip()]
        self.assertTrue(names)
        self.assertEqual([n for n in names if "AlefBetSteps" in n], [])
        self.assertEqual([n for n in names if not n.split("+")[-1].startswith("DejaVuSans")], [])
        with open(path, "rb") as f:
            self.assertNotIn(b"AlefBetSteps", f.read())

    def test_free_sample_check_catches_an_embedded_font(self):
        worksheet = os.path.join(self.out, "specimen", "Sample-Worksheet-A4.pdf")
        self.assertEqual(len(checks.free_sample_fonts(worksheet)), 4)  # 3 fonts + the name

    def test_outputs_present(self):
        for rel in ("specimen/AlefBetSteps-Specimen.pdf", "specimen/Sample-Worksheet-A4.pdf",
                    "specimen/Sample-Worksheet-Letter.pdf", "free-sample/alef-bet-steps-free-sample.pdf",
                    "listing/payhip.txt", "listing/gumroad.txt", "listing/owner-steps-he.md",
                    "build-report.md"):
            self.assertTrue(os.path.isfile(os.path.join(self.out, rel)), rel)


class AlternativeFonts(unittest.TestCase):
    """The fonts built from every owner alternative at once pass the font checks too."""

    def test_all_alternatives(self):
        data = construct.build({"q1": "continuous", "q2": "continuous", "q3": "arm-first",
                                "q4": "reversed", "q5": "as-drawn"})
        with tempfile.TemporaryDirectory(prefix="tracing-font-alt-") as tmp:
            build(tmp, strokes_data=data, documents=False)
            results = checks.run(tmp, only={"3a", "3b", "3c", "3d", "3e", "3f", "3i"}, strokes_data=data)
        self.assertEqual([(k, d) for k, ok, d in results if not ok], [])


class VectorText(unittest.TestCase):
    """The free sample's letters: SVG shapes laid right to left, with no font loaded."""

    def test_right_to_left_and_no_font(self):
        layouts = {st: layout_all(st) for st in P.STYLES}
        asc, desc = family_metrics(layouts)
        ctx = docs.Ctx("fonts", asc, desc, layouts).as_vector()
        svg = ctx.he("אבג", "Arrows", "22mm")
        xs = [int(x) for x in re.findall(r'translate\((\d+) ', svg)]
        self.assertEqual(len(xs), 3)
        self.assertEqual(xs, sorted(xs, reverse=True))  # alef rightmost
        self.assertEqual(xs[-1], 0)
        page = docs.free_sample(docs.Ctx("fonts", asc, desc, layouts))
        self.assertNotIn("ABS", page)
        self.assertNotIn("AlefBetSteps", page)
        self.assertEqual(docs.stray_hebrew(page), [])


class Cli(unittest.TestCase):
    def run_cli(self, *args, env_out=None):
        env = dict(os.environ)
        env.pop("TRACING_FONT_OUT", None)
        if env_out:
            env["TRACING_FONT_OUT"] = env_out
        return subprocess.run([sys.executable] + list(args), cwd=HERE, env=env,
                              capture_output=True, text=True)

    def test_build_refuses_a_folder_in_the_repo(self):
        r = self.run_cli("build.py", "--out", "./x")
        self.assertEqual(r.returncode, 2)
        self.assertIn("inside the repository", r.stderr)
        self.assertFalse(os.path.exists(os.path.join(HERE, "x")))

    def test_build_refuses_no_folder(self):
        r = self.run_cli("build.py")
        self.assertEqual(r.returncode, 2)
        self.assertIn("no output folder", r.stderr)

    def test_verify_refuses_a_folder_in_the_repo(self):
        r = self.run_cli("verify.py", "--out", "data")
        self.assertEqual(r.returncode, 2)


if __name__ == "__main__":
    unittest.main()
