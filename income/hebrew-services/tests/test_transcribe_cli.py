import contextlib
import io
import os
import tempfile
import unittest
from types import SimpleNamespace

import _path  # noqa: F401
from hebsvc import bidi, cli, sheet, srt, transcribe


class FakeModel:
    """Stands in for faster_whisper.WhisperModel: no network, no model file."""

    def __init__(self):
        self.calls = []

    def transcribe(self, path, **kw):
        self.calls.append((path, kw))
        segs = [SimpleNamespace(start=0.0, end=2.4, text=" שלום וברוכים הבאים."),
                SimpleNamespace(start=2.4, end=2.4, text=" "),
                SimpleNamespace(start=2.6, end=6.1, text=" היום נלמד איך מוסיפים כתוביות בעברית לסרטון קצר.")]
        info = SimpleNamespace(language="he", language_probability=0.98, duration=6.5)
        return iter(segs), info


class Transcribe(unittest.TestCase):
    def test_fake_model_to_cues(self):
        m = FakeModel()
        cues, meta = transcribe.transcribe("clip.wav", model=m, decode=False)
        self.assertEqual(len(cues), 2)  # empty segment dropped
        self.assertEqual((cues[0].start, cues[0].end), (0, 2400))
        self.assertEqual(cues[1].index, 2)
        self.assertTrue(all(len(x) <= 42 for x in cues[1].lines))
        self.assertEqual(m.calls[0][1]["language"], "he")
        self.assertEqual(meta["segments"], 2)
        self.assertEqual(transcribe.DEFAULT_MODEL, "ivrit-ai/whisper-large-v3-turbo-ct2")

    def test_load_audio_with_ffmpeg(self):
        import shutil
        import subprocess
        if not shutil.which("ffmpeg"):
            self.skipTest("ffmpeg not installed")
        with tempfile.TemporaryDirectory() as d:
            wav = os.path.join(d, "tone.wav")
            subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "sine=frequency=440:duration=1",
                            "-ar", "44100", wav], check=True)
            audio = transcribe.load_audio(wav)
            self.assertEqual(len(audio), 16000)


def run_cli(*args):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
        code = cli.main(list(args))
    return code, buf.getvalue()


class Cli(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.d = self.tmp.name
        self.src = os.path.join(self.d, "en.srt")
        srt.write_srt(self.src, [srt.Cue(1, 0, 2500, "Hello."), srt.Cue(2, 2600, 6000, "How are you today?")])

    def tearDown(self):
        self.tmp.cleanup()

    def test_sheet_fill_merge(self):
        csv_path = os.path.join(self.d, "sheet.csv")
        self.assertEqual(run_cli("srt", "sheet", self.src, csv_path)[0], 0)
        rows = sheet.read_rows(csv_path)
        rows[0]["target"], rows[1]["target"] = "שלום.", "מה שלומכם היום?"
        sheet.write_rows(csv_path, rows, extra=["start", "end"])
        out = os.path.join(self.d, "he.srt")
        code, text = run_cli("srt", "merge", self.src, csv_path, out)
        self.assertEqual(code, 0, text)
        merged = srt.read_srt(out)
        self.assertTrue(srt.same_timing(srt.read_srt(self.src), merged))
        self.assertTrue(merged[0].text.startswith(bidi.RLM))

    def test_check_exit_codes(self):
        self.assertEqual(run_cli("srt", "check", self.src)[0], 0)
        bad = os.path.join(self.d, "bad.srt")
        srt.write_srt(bad, [srt.Cue(1, 0, 3000, "a"), srt.Cue(2, 2000, 4000, "b")])
        code, text = run_cli("srt", "check", bad)
        self.assertEqual(code, 1)
        self.assertIn("OVERLAP", text)

    def test_strings_insert_refuses_broken_placeholders(self):
        src = os.path.join(self.d, "en.json")
        with open(src, "w", encoding="utf-8") as f:
            f.write('{"hi": "Hi {name}"}')
        csv_path = os.path.join(self.d, "s.csv")
        run_cli("strings", "extract", src, csv_path)
        rows = sheet.read_rows(csv_path)
        rows[0]["target"] = "היי"
        sheet.write_rows(csv_path, rows)
        out = os.path.join(self.d, "he.json")
        code, text = run_cli("strings", "insert", src, csv_path, out)
        self.assertEqual(code, 1)
        self.assertIn("{name}", text)
        self.assertFalse(os.path.exists(out))
        self.assertEqual(run_cli("strings", "check", csv_path)[0], 1)

    def test_error_is_reported_not_raised(self):
        broken = os.path.join(self.d, "broken.srt")
        with open(broken, "w", encoding="utf-8") as f:
            f.write("1\nnot a time\ntext\n")
        code, text = run_cli("srt", "check", broken)
        self.assertEqual(code, 2)
        self.assertIn("error:", text)


if __name__ == "__main__":
    unittest.main()
