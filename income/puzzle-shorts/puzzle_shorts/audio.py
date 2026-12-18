"""Mixing, loudness (ITU-R BS.1770) and peak limiting with numpy and the standard library."""

from __future__ import annotations

import wave

import numpy as np

from . import sfx

SR = 48000
TARGET_LUFS = -14.0
CEILING_DB = -3.0   # sample-peak ceiling; AAC and inter-sample peaks need the headroom


def resample_x2(x: np.ndarray) -> np.ndarray:
    """Exact 2x upsampling (24 kHz -> 48 kHz) by zero-padding the spectrum."""
    n = len(x)
    spec = np.fft.rfft(x.astype(np.float64))
    padded = np.zeros(n + 1, dtype=complex)
    padded[: len(spec)] = spec
    if n % 2 == 0:
        padded[len(spec) - 1] *= 0.5
    return (np.fft.irfft(padded, 2 * n) * 2).astype(np.float32)


def trim_silence(x: np.ndarray, sr: int, floor: float = 0.02, keep: float = 0.015) -> np.ndarray:
    """Cut the silence a TTS model pads around a phrase, then fade both ends."""
    if len(x) == 0:
        return x
    level = np.abs(x)
    loud = np.nonzero(level > floor * level.max())[0]
    if len(loud) == 0:
        return x[:0]
    pad = int(keep * sr)
    out = x[max(0, loud[0] - pad): loud[-1] + pad + 1].astype(np.float32).copy()
    fade = min(int(0.005 * sr), len(out) // 2)
    if fade:
        ramp = np.linspace(0.0, 1.0, fade, dtype=np.float32)
        out[:fade] *= ramp
        out[-fade:] *= ramp[::-1]
    return out


def mix(timeline: dict, clips: list[np.ndarray], seed: int = 1) -> np.ndarray:
    """Voice clips at their line start times plus the timeline's sound effects.  Mono."""
    total = int(round(timeline["frames"] / timeline["fps"] * SR))
    out = np.zeros(total, dtype=np.float64)

    def place(clip, t0, gain=1.0):
        start = int(round(t0 * SR))
        end = min(total, start + len(clip))
        if end > start:
            out[start:end] += gain * clip[: end - start]

    for line, clip in zip(timeline["lines"], clips):
        place(clip, line["t0"])
    sounds = sfx.bank(seed)
    for ev in timeline["sfx"]:
        place(sounds[ev["name"]], ev["t"], ev["gain"] * sfx.LEVELS[ev["name"]])
    return out.astype(np.float32)


def _k_weight(x: np.ndarray) -> np.ndarray:
    """BS.1770 K-weighting at 48 kHz, applied in the frequency domain."""
    stages = (((1.53512485958697, -2.69169618940638, 1.19839281085285),
               (1.0, -1.69065929318241, 0.73248077421585)),
              ((1.0, -2.0, 1.0), (1.0, -1.99004745483398, 0.99007225036621)))
    spec = np.fft.rfft(x.astype(np.float64))
    z = np.exp(-2j * np.pi * np.arange(len(spec)) / len(x))
    for b, a in stages:
        spec *= (b[0] + b[1] * z + b[2] * z * z) / (a[0] + a[1] * z + a[2] * z * z)
    return np.fft.irfft(spec, len(x))


def integrated_lufs(mono: np.ndarray, channels: int = 2) -> float:
    """Gated integrated loudness of a mono signal played on ``channels`` equal channels."""
    y = _k_weight(mono)
    block, step = int(0.4 * SR), int(0.1 * SR)
    if len(y) < block:
        return float("-inf")
    csum = np.concatenate(([0.0], np.cumsum(y * y)))
    starts = np.arange(0, len(y) - block + 1, step)
    power = channels * (csum[starts + block] - csum[starts]) / block
    loud = -0.691 + 10 * np.log10(np.maximum(power, 1e-12))
    kept = power[loud > -70.0]
    if len(kept) == 0:
        return float("-inf")
    relative = -0.691 + 10 * np.log10(kept.mean()) - 10.0
    kept = power[(loud > -70.0) & (loud > relative)]
    return float(-0.691 + 10 * np.log10(kept.mean()))


def limit(x: np.ndarray, ceiling: float, window_s: float = 0.006) -> np.ndarray:
    """Look-ahead peak limiter: the gain dips smoothly before each peak, so no
    sample ends above ``ceiling`` and nothing is clipped."""
    n = max(2, int(window_s * SR))
    need = np.minimum(1.0, ceiling / np.maximum(np.abs(x), 1e-9)).astype(np.float64)
    if need.min() >= 1.0:
        return x.astype(np.float32)
    ahead = np.concatenate((need, np.ones(n)))
    gain = np.lib.stride_tricks.sliding_window_view(ahead, n + 1).min(axis=1)
    lead = np.full(n - 1, gain[0])   # gain[0] already covers every peak of the first window
    smooth = np.convolve(np.concatenate((lead, gain)), np.ones(n) / n, mode="valid")
    return (x * smooth).astype(np.float32)


def master(mono: np.ndarray, target: float = TARGET_LUFS, ceiling_db: float = CEILING_DB,
           gain_db: float = 0.0) -> np.ndarray:
    """Bring the mix to the loudness target under the peak ceiling."""
    ceiling = 10 ** (ceiling_db / 20)
    out = mono
    for _ in range(4):  # limiting lowers loudness a little, so settle in a few passes
        loudness = integrated_lufs(out)
        if not np.isfinite(loudness):
            break
        delta = target + gain_db - loudness
        if abs(delta) < 0.05:
            break
        out = limit(out * 10 ** (delta / 20), ceiling)
    return out


def write_wav(path, mono: np.ndarray) -> None:
    """48 kHz, 16-bit, the same signal on both channels."""
    pcm = np.clip(np.round(mono * 32767.0), -32768, 32767).astype("<i2")
    with wave.open(str(path), "wb") as f:
        f.setnchannels(2)
        f.setsampwidth(2)
        f.setframerate(SR)
        f.writeframes(np.repeat(pcm, 2).tobytes())
