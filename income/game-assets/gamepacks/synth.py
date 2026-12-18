"""Small synthesis toolkit (numpy only): oscillators, noise colours, filters, envelopes,
FM, reverb, saturation. Everything is made from maths here; no samples are loaded."""

import numpy as np

SR = 48000


def n_of(dur):
    return max(1, int(round(dur * SR)))


def tvec(dur):
    return np.arange(n_of(dur)) / SR


# ---------------------------------------------------------------- envelopes

def env_points(dur, points, curve=1.0):
    """Piecewise envelope from (time_s, level) points; curve > 1 bends segments down."""
    t = tvec(dur)
    ts = np.array([p[0] for p in points], dtype=np.float64)
    vs = np.array([p[1] for p in points], dtype=np.float64)
    e = np.interp(t, ts, vs)
    if curve != 1.0:
        e = np.sign(e) * np.abs(e) ** curve
    return e


def env_exp(dur, decay, attack=0.002):
    """Instant-ish attack then exponential decay (decay = time to -60 dB)."""
    t = tvec(dur)
    a = np.clip(t / max(attack, 1e-6), 0, 1)
    return a * np.exp(-6.9078 * t / max(decay, 1e-6))


def sweep(dur, f0, f1, shape="exp"):
    """Frequency trajectory from f0 to f1."""
    t = tvec(dur) / max(dur, 1e-9)
    if shape == "exp":
        return f0 * (f1 / f0) ** t
    if shape == "lin":
        return f0 + (f1 - f0) * t
    if shape == "fast":  # most of the change early
        return f1 + (f0 - f1) * np.exp(-5.0 * t)
    raise ValueError(shape)


def steps(dur, freqs, step_dur):
    """Stepped pitch sequence (arpeggio): each freq held for step_dur seconds."""
    n = n_of(dur)
    idx = np.minimum((np.arange(n) / SR / step_dur).astype(np.int64), len(freqs) - 1)
    return np.asarray(freqs, dtype=np.float64)[idx]


# ---------------------------------------------------------------- oscillators

def phase_of(freq):
    return 2 * np.pi * np.cumsum(np.asarray(freq, dtype=np.float64)) / SR


def sine(freq, phase0=0.0):
    return np.sin(phase_of(freq) + phase0)


def additive(freq, partials):
    """Band-limited tone from harmonic partials [(k, amp), ...]; partials above
    0.45 * SR are muted sample by sample, so sweeps never alias."""
    f = np.asarray(freq, dtype=np.float64)
    ph = phase_of(f)
    out = np.zeros_like(ph)
    for k, a in partials:
        mask = (k * f) < 0.45 * SR
        out += a * np.sin(k * ph) * mask
    return out


def saw(freq, n_harm=40):
    return additive(freq, [(k, 1.0 / k) for k in range(1, n_harm + 1)]) * 0.55


def square(freq, n_harm=40, duty_soft=1.0):
    return additive(freq, [(k, 1.0 / k) for k in range(1, n_harm + 1, 2)]) * 0.8 * duty_soft


def triangle(freq, n_harm=21):
    parts = []
    for i, k in enumerate(range(1, n_harm + 1, 2)):
        parts.append((k, ((-1) ** i) / (k * k)))
    return additive(freq, parts) * 0.8


def fm(carrier, ratio, index, mod_phase=0.0):
    """Two-operator FM; index may be an array (time-varying brightness)."""
    c = np.asarray(carrier, dtype=np.float64)
    pm = phase_of(c * ratio) + mod_phase
    return np.sin(phase_of(c) + np.asarray(index) * np.sin(pm))


def bell(freq, dur, decay, rng=None, ratios=(1.0, 2.76, 5.4, 8.93), amps=(1.0, 0.5, 0.25, 0.12)):
    """Inharmonic struck partials (each higher partial decays faster)."""
    t = tvec(dur)
    out = np.zeros_like(t)
    for r, a in zip(ratios, amps):
        f = freq * r
        if f > 0.45 * SR:
            continue
        out += a * np.sin(2 * np.pi * f * t) * np.exp(-6.9 * t / (decay / (0.6 + 0.4 * r)))
    return out


# ---------------------------------------------------------------- noise

def white(n, rng):
    return rng.standard_normal(n)


def coloured(n, rng, slope_db_oct=-3.0):
    """Noise with a spectral slope (dB/octave): -3 pink, -6 brown, 0 white."""
    w = rng.standard_normal(n)
    L = int(2 ** np.ceil(np.log2(n + 1)))
    f = np.fft.rfftfreq(L, 1.0 / SR)
    g = (np.maximum(f, 20.0) / 1000.0) ** (slope_db_oct / 6.0206)
    g[0] = 0.0
    y = np.fft.irfft(np.fft.rfft(w, L) * g, L)[:n]
    return y / (np.std(y) + 1e-12)


def crackle(n, rng, density=200.0, decay=0.002):
    """Sparse random clicks (fire, debris)."""
    out = np.zeros(n)
    k = rng.poisson(density * n / SR)
    pos = rng.integers(0, n, k)
    amp = rng.uniform(0.2, 1.0, k) * rng.choice([-1, 1], k)
    out[pos] += amp
    ir = np.exp(-np.arange(int(decay * SR * 5)) / (decay * SR))
    return np.convolve(out, ir)[:n]


# ---------------------------------------------------------------- filters

def fft_filter(x, lo=None, hi=None, order=4):
    """Zero-phase static band filter in the frequency domain (Butterworth-like magnitude)."""
    n = len(x)
    L = int(2 ** np.ceil(np.log2(n + SR // 10)))
    f = np.fft.rfftfreq(L, 1.0 / SR)
    g = np.ones_like(f)
    if lo:
        g *= 1.0 / np.sqrt(1.0 + (lo / np.maximum(f, 1e-9)) ** (2 * order))
    if hi:
        g *= 1.0 / np.sqrt(1.0 + (f / hi) ** (2 * order))
    return np.fft.irfft(np.fft.rfft(x, L) * g, L)[:n]


def svf(x, cutoff, q=0.7, mode="lp"):
    """Time-varying state-variable filter (TPT form). cutoff may be an array (Hz)."""
    x = np.asarray(x, dtype=np.float64)
    n = len(x)
    fc = np.broadcast_to(np.asarray(cutoff, dtype=np.float64), (n,))
    fc = np.clip(fc, 10.0, 0.45 * SR)
    g_arr = np.tan(np.pi * fc / SR)
    k = 1.0 / q
    out = np.empty(n)
    ic1 = ic2 = 0.0
    m = {"lp": 0, "bp": 1, "hp": 2}[mode]
    xs = x.tolist()
    gs = g_arr.tolist()
    for i in range(n):
        g = gs[i]
        a1 = 1.0 / (1.0 + g * (g + k))
        v3 = xs[i] - ic2
        v1 = a1 * ic1 + g * a1 * v3
        v2 = ic2 + g * v1
        ic1 = 2.0 * v1 - ic1
        ic2 = 2.0 * v2 - ic2
        if m == 0:
            out[i] = v2
        elif m == 1:
            out[i] = v1
        else:
            out[i] = xs[i] - k * v1 - v2
    return out


def comb_feedback(x, delay, g):
    """y[n] = x[n] + g * y[n - delay], computed block by block (vectorised)."""
    y = np.array(x, dtype=np.float64)
    for start in range(delay, len(y), delay):
        end = min(start + delay, len(y))
        y[start:end] += g * y[start - delay:end - delay]
    return y


def allpass(x, delay, g):
    """Schroeder allpass: y[n] = -g x[n] + x[n-d] + g y[n-d] (block-vectorised)."""
    x = np.asarray(x, dtype=np.float64)
    y = -g * x
    y[delay:] += x[:-delay]
    for start in range(delay, len(y), delay):
        end = min(start + delay, len(y))
        y[start:end] += g * y[start - delay:end - delay]
    return y


def reverb(x, size=1.0, decay=0.82, mix=0.3, damp_hz=6000.0, seed_offset=0):
    """Small Schroeder reverb: 4 combs in parallel + 2 allpasses. Adds a tail."""
    tail = int(SR * 1.2 * size)
    xp = np.concatenate([x, np.zeros(tail)])
    combs = [1557, 1617, 1491, 1422]
    combs = [int(c * size) + seed_offset * 7 for c in combs]
    wet = np.zeros_like(xp)
    for c in combs:
        wet += comb_feedback(xp, max(c, 1), decay)
    wet = fft_filter(wet, hi=damp_hz, order=1)
    wet = allpass(wet, int(225 * size) + 1, 0.5)
    wet = allpass(wet, int(556 * size) + 1, 0.5)
    wet /= len(combs) * 2.0
    return xp * (1 - mix) + wet * mix


def stereo_reverb(x, size=1.0, decay=0.82, mix=0.3, damp_hz=6000.0):
    l = reverb(x, size, decay, mix, damp_hz, 0)
    r = reverb(x, size * 1.031, decay, mix, damp_hz, 3)
    n = min(len(l), len(r))
    return np.stack([l[:n], r[:n]], axis=1)


# ---------------------------------------------------------------- shaping

def saturate(x, drive=2.0):
    return np.tanh(x * drive) / np.tanh(drive)


def bitcrush(x, bits=6, hold=4):
    """Fewer amplitude steps and a sample-and-hold rate drop (only where a recipe asks)."""
    q = 2 ** (bits - 1)
    y = np.round(x * q) / q
    idx = (np.arange(len(y)) // hold) * hold
    return y[idx]


def pan(x, position):
    """Equal-power pan; position -1 (left) .. 1 (right), may be an array."""
    p = (np.asarray(position) + 1) * np.pi / 4
    return np.stack([x * np.cos(p), x * np.sin(p)], axis=1)


def place(total_dur, *parts):
    """Mix (start_time, signal) parts into one buffer."""
    out = np.zeros(n_of(total_dur))
    for start, sig in parts:
        s = int(round(start * SR))
        if s >= len(out):
            continue
        e = min(len(out), s + len(sig))
        out[s:e] += sig[:e - s]
    return out


def place2(total_dur, *parts):
    out = np.zeros((n_of(total_dur), 2))
    for start, sig in parts:
        if sig.ndim == 1:
            sig = np.stack([sig, sig], axis=1)
        s = int(round(start * SR))
        e = min(len(out), s + len(sig))
        out[s:e] += sig[:e - s]
    return out


def note(name):
    """Note name (e.g. 'C5', 'F#4') to frequency in Hz (A4 = 440)."""
    names = {"C": -9, "C#": -8, "D": -7, "D#": -6, "E": -5, "F": -4, "F#": -3, "G": -2,
             "G#": -1, "A": 0, "A#": 1, "B": 2}
    pitch, octave = name[:-1], int(name[-1])
    return 440.0 * 2 ** ((names[pitch] + 12 * (octave - 4)) / 12.0)


def add(*sigs):
    """Sum signals of different lengths (shorter ones are zero-padded at the end)."""
    n = max(len(s) for s in sigs)
    out = np.zeros(n)
    for s in sigs:
        out[:len(s)] += s
    return out
