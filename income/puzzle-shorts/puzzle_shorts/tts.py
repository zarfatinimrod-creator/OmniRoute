"""Voice: Kokoro-82M through kokoro-onnx, one phrase per call, cached on disk.

The model files are never stored in the repository.  Their folder comes from
``--model-dir`` or the PUZZLE_SHORTS_MODEL_DIR environment variable.
"""

from __future__ import annotations

import hashlib
import os
import threading
from pathlib import Path

import numpy as np

from . import audio

MODEL_FILE, VOICES_FILE = "kokoro-v1.0.onnx", "voices-v1.0.bin"


class TTSError(RuntimeError):
    pass


class FakeTTS:
    """Stand-in for tests: a quiet tone whose length follows the letter count."""

    def synth(self, text: str) -> np.ndarray:
        letters = max(1, sum(ch.isalnum() for ch in text))
        t = np.arange(int(audio.SR * 0.06 * letters)) / audio.SR
        return (0.3 * np.sin(2 * np.pi * 220 * t) * np.minimum(1, t / 0.01)).astype(np.float32)


class KokoroTTS:
    def __init__(self, model_dir=None, voice: str = "af_heart", speed: float = 1.0,
                 cache_dir=None):
        model_dir = model_dir or os.environ.get("PUZZLE_SHORTS_MODEL_DIR")
        if not model_dir:
            raise TTSError("no voice model folder: pass --model-dir or set "
                           "PUZZLE_SHORTS_MODEL_DIR (see README, 'Voice model')")
        self.model, self.voices = Path(model_dir) / MODEL_FILE, Path(model_dir) / VOICES_FILE
        for f in (self.model, self.voices):
            if not f.is_file():
                raise TTSError(f"voice model file not found: {f.name} in the model folder")
        self.voice, self.speed = voice, speed
        self.cache_dir = Path(cache_dir) if cache_dir else None
        self._engine = None
        self._lock = threading.Lock()   # render-all runs several videos at once

    def _key(self, text: str) -> str:
        raw = f"{MODEL_FILE}|{self.voice}|{self.speed}|{text}"
        return hashlib.sha256(raw.encode()).hexdigest()[:24]

    def synth(self, text: str) -> np.ndarray:
        """48 kHz mono float32, silence trimmed from both ends."""
        cached = self.cache_dir / f"{self._key(text)}.npy" if self.cache_dir else None
        if cached and cached.is_file():
            return np.load(cached)
        with self._lock:
            if self._engine is None:
                from kokoro_onnx import Kokoro  # imported late: tests never need it
                self._engine = Kokoro(str(self.model), str(self.voices))
            samples, sr = self._engine.create(text, voice=self.voice, speed=self.speed,
                                              lang="en-us")
        if sr != 24000:
            raise TTSError(f"unexpected sample rate from the voice model: {sr}")
        clip = audio.resample_x2(audio.trim_silence(np.asarray(samples, dtype=np.float32), sr))
        if cached:
            cached.parent.mkdir(parents=True, exist_ok=True)
            np.save(cached, clip)
        return clip
