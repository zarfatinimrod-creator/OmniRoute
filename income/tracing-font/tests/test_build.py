"""Full build into a temp folder, the acceptance checks on it, repeatability and the CLI guards."""
import hashlib
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)

from tracingfont import checks, construct  # noqa: E402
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
