import tempfile
import unittest
import wave
from pathlib import Path

import numpy as np

from helpers import script

from puzzle_shorts import audio, sfx
from puzzle_shorts import timeline as TL
from puzzle_shorts.tts import FakeTTS


def tone(freq, amp, seconds):
    t = np.arange(int(audio.SR * seconds)) / audio.SR
    return (amp * np.sin(2 * np.pi * freq * t)).astype(np.float32)


class Loudness(unittest.TestCase):
    def test_reference_tone(self):
        # ITU-R BS.1770: a 997 Hz sine at -20 dBFS on both channels reads -20 LUFS
        self.assertAlmostEqual(audio.integrated_lufs(tone(997, 0.1, 5.0)), -20.0, delta=0.2)

    def test_gate_ignores_the_quiet_part(self):
        loud = tone(997, 0.1, 4.0)
        with_pause = np.concatenate((loud, np.zeros(audio.SR * 6, dtype=np.float32), loud))
        self.assertAlmostEqual(audio.integrated_lufs(with_pause), -20.0, delta=0.3)

    def test_master_hits_target_under_the_ceiling(self):
        rng = np.random.default_rng(3)
        burst = tone(220, 0.05, 6.0) * (1 + 4 * (rng.random(audio.SR * 6) > 0.999))
        out = audio.master(burst.astype(np.float32))
        self.assertAlmostEqual(audio.integrated_lufs(out), audio.TARGET_LUFS, delta=0.6)
        self.assertLessEqual(np.abs(out).max(), 10 ** (audio.CEILING_DB / 20) + 1e-4)


class Limiter(unittest.TestCase):
    def test_never_above_ceiling_and_quiet_parts_untouched(self):
        x = tone(300, 0.2, 1.0)
        x[20000:20040] = 0.95
        y = audio.limit(x, 0.5)
        self.assertLessEqual(np.abs(y).max(), 0.5 + 1e-6)
        np.testing.assert_allclose(y[:15000], x[:15000], atol=1e-6)
        np.testing.assert_allclose(y[30000:], x[30000:], atol=1e-6)

    def test_peak_in_the_first_milliseconds_is_limited_too(self):
        x = tone(300, 0.2, 0.5)
        x[100] = 0.95
        self.assertLessEqual(np.abs(audio.limit(x, 0.5)).max(), 0.5 + 1e-6)

    def test_signal_under_the_ceiling_is_returned_as_is(self):
        x = tone(300, 0.2, 0.5)
        np.testing.assert_array_equal(audio.limit(x, 0.5), x)


class Clips(unittest.TestCase):
    def test_resample_doubles_length_and_keeps_the_tone(self):
        x = np.sin(2 * np.pi * 440 * np.arange(24000) / 24000).astype(np.float32)
        y = audio.resample_x2(x)
        self.assertEqual(len(y), 48000)
        want = np.sin(2 * np.pi * 440 * np.arange(48000) / 48000)
        self.assertLess(np.abs(y - want).max(), 1e-3)

    def test_trim_removes_padding(self):
        x = np.concatenate((np.zeros(2400), tone(200, 0.5, 0.5)[:12000], np.zeros(4800)))
        y = audio.trim_silence(x.astype(np.float32), 24000)
        self.assertTrue(12000 <= len(y) <= 12000 + 2 * int(0.015 * 24000) + 2)
        self.assertEqual(len(audio.trim_silence(np.zeros(100, dtype=np.float32), 24000)), 0)


class Effects(unittest.TestCase):
    def test_bank_is_repeatable_and_bounded(self):
        a, b = sfx.bank(7), sfx.bank(7)
        self.assertEqual(set(a), set(sfx.LEVELS))
        for name in a:
            np.testing.assert_array_equal(a[name], b[name])
            self.assertLessEqual(np.abs(a[name]).max(), 1.0 + 1e-6)
            self.assertTrue(np.isfinite(a[name]).all())

    def test_tick_is_a_short_click_between_1_and_2_khz(self):
        tick = sfx.tick()
        self.assertAlmostEqual(len(tick) / sfx.SR, 0.04, places=3)
        spectrum = np.abs(np.fft.rfft(tick, 8192))
        peak_hz = np.argmax(spectrum) * sfx.SR / 8192
        self.assertTrue(1000 <= peak_hz <= 2000, peak_hz)

    def test_whoosh_is_about_300_ms_and_fades_at_both_ends(self):
        w = sfx.whoosh(1)
        self.assertTrue(0.25 <= len(w) / sfx.SR <= 0.4)
        self.assertLess(np.abs(w[:200]).max(), 0.05)
        self.assertLess(np.abs(w[-200:]).max(), 0.05)


class Mix(unittest.TestCase):
    def setUp(self):
        s = script("001")
        lines = TL.narration(s)
        self.clips = [FakeTTS().synth(l["say"]) for l in lines]
        self.tl = TL.build(s, lines, [len(c) / audio.SR for c in self.clips])

    def test_length_matches_the_video(self):
        mono = audio.mix(self.tl, self.clips)
        self.assertEqual(len(mono), round(self.tl["frames"] / self.tl["fps"] * audio.SR))

    def test_countdown_has_ticks_only(self):
        mono = audio.mix(self.tl, self.clips)
        cd = self.tl["phases"]["countdown"]
        between = mono[int((cd["t0"] + 1.2) * audio.SR): int((cd["t0"] + 1.9) * audio.SR)]
        self.assertEqual(np.abs(between).max(), 0.0)          # silence between two ticks
        tick = mono[int((cd["t0"] + 1.0) * audio.SR): int((cd["t0"] + 1.05) * audio.SR)]
        self.assertGreater(np.abs(tick).max(), 0.05)

    def test_wav_file_is_48k_stereo_16_bit(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "a.wav"
            audio.write_wav(path, audio.master(audio.mix(self.tl, self.clips)))
            with wave.open(str(path)) as f:
                self.assertEqual((f.getnchannels(), f.getsampwidth(), f.getframerate()),
                                 (2, 2, 48000))
                # frames / fps is the exact length; tl["duration"] is rounded to 0.1 ms
                self.assertEqual(f.getnframes(),
                                 round(self.tl["frames"] / self.tl["fps"] * 48000))


if __name__ == "__main__":
    unittest.main()
