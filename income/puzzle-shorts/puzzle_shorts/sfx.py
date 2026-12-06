"""Sound effects made from arithmetic: no samples, no downloads, no music.

Every function returns mono float32 at 48 kHz with a peak of about 1.0; the
mixer sets the level.  Noise comes from a seeded generator so a render is
repeatable.
"""

from __future__ import annotations

import numpy as np

SR = 48000


def _t(seconds: float) -> np.ndarray:
    return np.arange(int(SR * seconds), dtype=np.float64) / SR


def _norm(x: np.ndarray) -> np.ndarray:
    peak = float(np.max(np.abs(x))) or 1.0
    return (x / peak).astype(np.float32)


def tick(freq: float = 1400.0) -> np.ndarray:
    """Countdown tick: a 40 ms click, 1-2 kHz, with a softer octave below."""
    t = _t(0.04)
    body = np.sin(2 * np.pi * freq * t) * np.exp(-t / 0.007)
    low = 0.5 * np.sin(2 * np.pi * freq / 2 * t) * np.exp(-t / 0.012)
    return _norm(body + low)


def tick_hi() -> np.ndarray:
    return tick(1900.0)


def pop() -> np.ndarray:
    """Soft pop: a sine that drops from 620 Hz to 240 Hz in 70 ms."""
    t = _t(0.09)
    freq = 240 + 380 * np.exp(-t / 0.018)
    phase = 2 * np.pi * np.cumsum(freq) / SR
    return _norm(np.sin(phase) * np.exp(-t / 0.022) * np.minimum(1.0, t / 0.002))


def thud() -> np.ndarray:
    """Low hit under the first frame."""
    t = _t(0.22)
    freq = 70 + 60 * np.exp(-t / 0.03)
    phase = 2 * np.pi * np.cumsum(freq) / SR
    return _norm(np.sin(phase) * np.exp(-t / 0.06) * np.minimum(1.0, t / 0.003))


def chime() -> np.ndarray:
    """Reveal chime: three rising notes (C6, E6, G6), each three sine partials."""
    total = _t(1.1)
    out = np.zeros_like(total)
    for k, f0 in enumerate((1046.5, 1318.5, 1568.0)):
        start = int(SR * 0.07 * k)
        t = total[: len(total) - start]
        note = sum(amp * np.sin(2 * np.pi * f0 * mult * t) * np.exp(-t / decay)
                   for mult, amp, decay in ((1, 1.0, 0.30), (2, 0.35, 0.16), (3, 0.12, 0.09)))
        out[start:] += note * np.minimum(1.0, t / 0.004)
    return _norm(out)


def whoosh(seed: int = 1, seconds: float = 0.32) -> np.ndarray:
    """Scene-change whoosh: noise through a band-pass that sweeps 400 -> 3200 Hz."""
    n = int(SR * seconds)
    noise = np.random.default_rng(seed).uniform(-1.0, 1.0, n)
    out = np.empty(n)
    low = band = 0.0
    for i in range(n):  # state-variable filter with a moving centre frequency
        f = 2 * np.sin(np.pi * (400 * 8 ** (i / n)) / SR)
        low += f * band
        band += f * (noise[i] - low - 0.5 * band)
        out[i] = band
    return _norm(out * np.sin(np.pi * np.arange(n) / n) ** 2)


def bank(seed: int = 1) -> dict[str, np.ndarray]:
    return {"tick": tick(), "tick_hi": tick_hi(), "pop": pop(), "thud": thud(), "chime": chime(),
            "whoosh": whoosh(seed)}


# Mixer level of each effect, relative to the voice clips as synthesized.
LEVELS = {"tick": 0.16, "tick_hi": 0.2, "pop": 0.09, "thud": 0.22, "chime": 0.26, "whoosh": 0.22}
