"""WAV writing/reading (24-bit PCM, standard library `wave`) and the mastering steps:
DC removal, trim, fades, true-peak-safe gain, loudness measurement (BS.1770 K-weighting).

All signals are float64 numpy arrays, shape (n,) for mono or (n, 2) for stereo, range -1..1.
"""

import wave

import numpy as np

SR = 48000


# ---------------------------------------------------------------- 24-bit WAV

def write_wav24(path, x, sr=SR):
    x = np.asarray(x, dtype=np.float64)
    ch = 1 if x.ndim == 1 else x.shape[1]
    q = np.clip(np.rint(x * 8388607.0), -8388608, 8388607).astype("<i4")
    b = q.reshape(-1).view(np.uint8).reshape(-1, 4)[:, :3]  # little-endian: drop the top byte
    with wave.open(path, "wb") as w:
        w.setnchannels(ch)
        w.setsampwidth(3)
        w.setframerate(sr)
        w.writeframes(b.tobytes())


def read_wav(path):
    """Read 16- or 24-bit PCM WAV -> (float array, sr, channels, sampwidth)."""
    with wave.open(path, "rb") as w:
        ch, sw, sr, n = w.getnchannels(), w.getsampwidth(), w.getframerate(), w.getnframes()
        raw = w.readframes(n)
    if sw == 3:
        b = np.frombuffer(raw, dtype=np.uint8).reshape(-1, 3)
        v = (b[:, 0].astype(np.int32) | (b[:, 1].astype(np.int32) << 8) | (b[:, 2].astype(np.int32) << 16))
        v = np.where(v >= 1 << 23, v - (1 << 24), v)
        x = v / 8388608.0
    elif sw == 2:
        x = np.frombuffer(raw, dtype="<i2") / 32768.0
    else:
        raise ValueError(f"unsupported sample width {sw}")
    if ch > 1:
        x = x.reshape(-1, ch)
    return x.astype(np.float64), sr, ch, sw


# ---------------------------------------------------------------- mastering steps

def db(v):
    return 20.0 * np.log10(max(float(v), 1e-12))


def as2d(x):
    return x[:, None] if x.ndim == 1 else x


def highpass_fft(x, cutoff=18.0, sr=SR):
    """Zero-phase DC / sub-bass removal in the frequency domain (padded, so no wrap)."""
    x2 = as2d(x)
    n = x2.shape[0]
    pad = int(2 ** np.ceil(np.log2(n + sr // 2)))
    f = np.fft.rfftfreq(pad, 1.0 / sr)
    g = 1.0 / np.sqrt(1.0 + (cutoff / np.maximum(f, 1e-9)) ** 8)
    g[0] = 0.0
    out = np.fft.irfft(np.fft.rfft(x2, n=pad, axis=0) * g[:, None], n=pad, axis=0)[:n]
    return out[:, 0] if x.ndim == 1 else out


def trim_tail(x, threshold_db=-66.0, min_len=0):
    """Cut the silent end: keep up to the last sample louder than threshold."""
    a = np.abs(as2d(x)).max(axis=1)
    thr = 10 ** (threshold_db / 20.0) * max(a.max(), 1e-12)
    idx = np.nonzero(a > thr)[0]
    end = int(idx[-1]) + 1 if idx.size else len(a)
    end = max(end, min_len)
    return x[:end]


def trim_head(x, threshold_db=-50.0):
    a = np.abs(as2d(x)).max(axis=1)
    thr = 10 ** (threshold_db / 20.0) * max(a.max(), 1e-12)
    idx = np.nonzero(a > thr)[0]
    start = max(int(idx[0]) - 8, 0) if idx.size else 0
    return x[start:]


def trim_lead(x, level_db=-40.0, keep_ms=2.5, fade_in_ms=0.8, sr=SR):
    """After the final gain: cut a quiet lead-in so the first sample above level_db
    (absolute dBFS) sits keep_ms after the start, then fade in again from zero."""
    x2 = as2d(x)
    idx = np.nonzero(np.abs(x2).max(axis=1) > 10 ** (level_db / 20.0))[0]
    start = max(int(idx[0]) - int(sr * keep_ms / 1000.0), 0) if idx.size else 0
    if start == 0:
        return x
    y = x2[start:].copy()
    fi = max(2, int(sr * fade_in_ms / 1000.0))
    y[:fi] *= (0.5 - 0.5 * np.cos(np.linspace(0, np.pi, fi)))[:, None]
    y[0] = 0.0
    return y if x.ndim > 1 else y[:, 0]


def fades(x, fade_in_ms=0.8, fade_out_ms=12.0, tail_silence_ms=3.0, sr=SR):
    """Raised-cosine fade in/out, then a few ms of digital silence so the last 2 ms
    are below -60 dBFS and the first sample is 0."""
    x = as2d(x).copy()
    n = x.shape[0]
    fi = max(2, int(sr * fade_in_ms / 1000.0))
    fo = max(2, int(sr * fade_out_ms / 1000.0))
    fi = min(fi, n // 4)
    fo = min(fo, n // 2)
    x[:fi] *= (0.5 - 0.5 * np.cos(np.linspace(0, np.pi, fi)))[:, None]
    x[n - fo:] *= (0.5 + 0.5 * np.cos(np.linspace(0, np.pi, fo)))[:, None]
    x[0] = 0.0
    x = np.vstack([x, np.zeros((int(sr * tail_silence_ms / 1000.0), x.shape[1]))])
    return x


def remove_dc(x):
    """Subtract the remaining mean inside a smooth window (keeps the ends at zero)."""
    x2 = as2d(x).copy()
    n = x2.shape[0]
    w = np.sin(np.linspace(0, np.pi, n)) ** 2
    for c in range(x2.shape[1]):
        m = x2[:, c].mean()
        x2[:, c] -= m * w / w.mean()
    return x2


def oversample_peak(x, factor=4):
    """True-peak estimate by FFT band-limited oversampling."""
    x2 = as2d(x)
    n = x2.shape[0]
    pad = int(2 ** np.ceil(np.log2(n + 64)))
    spec = np.fft.rfft(x2, n=pad, axis=0)
    up = np.fft.irfft(spec, n=pad * factor, axis=0) * factor
    return float(np.abs(up).max())


def sample_peak(x):
    return float(np.abs(x).max())


# ---------------------------------------------------------------- loudness (BS.1770)

_K1_B = (1.53512485958697, -2.69169618940638, 1.19839281085285)
_K1_A = (1.0, -1.69065929318241, 0.73248077421585)
_K2_B = (1.0, -2.0, 1.0)
_K2_A = (1.0, -1.99004745483398, 0.99007225036621)
_KIR = None


def _biquad_ir(b, a, n):
    x = np.zeros(n)
    x[0] = 1.0
    y = np.zeros(n)
    x1 = x2 = y1 = y2 = 0.0
    b0, b1, b2 = b
    _, a1, a2 = a
    for i in range(n):
        xi = x[i]
        yi = b0 * xi + b1 * x1 + b2 * x2 - a1 * y1 - a2 * y2
        x2, x1 = x1, xi
        y2, y1 = y1, yi
        y[i] = yi
    return y


def k_weight_ir():
    """Impulse response of the two K-weighting stages at 48 kHz (computed once)."""
    global _KIR
    if _KIR is None:
        n = SR
        h1 = _biquad_ir(_K1_B, _K1_A, n)
        h2 = _biquad_ir(_K2_B, _K2_A, n)
        _KIR = np.fft.irfft(np.fft.rfft(h1, 2 * n) * np.fft.rfft(h2, 2 * n), 2 * n)[:n]
    return _KIR


def momentary_max(x, pad_s=1.0, hop_s=0.01):
    """Maximum momentary loudness (400 ms window) in LUFS, file padded with silence."""
    x2 = as2d(x)
    padn = int(SR * pad_s)
    x2 = np.vstack([x2, np.zeros((padn, x2.shape[1]))])
    h = k_weight_ir()
    n = x2.shape[0]
    L = int(2 ** np.ceil(np.log2(n + len(h))))
    y = np.fft.irfft(np.fft.rfft(x2, L, axis=0) * np.fft.rfft(h, L)[:, None], L, axis=0)[:n]
    p = (y ** 2).sum(axis=1)
    c = np.concatenate([[0.0], np.cumsum(p)])
    win = int(0.4 * SR)
    hop = int(hop_s * SR)
    starts = np.arange(0, max(1, n - win + 1), hop)
    ms = (c[starts + win] - c[starts]) / win
    m = float(ms.max())
    return -0.691 + 10.0 * np.log10(max(m, 1e-20))


def limit(x, ceiling, window_ms=2.0, sr=SR):
    """Zero-phase peak limiter: per-sample gain min(1, ceiling/|x|), spread by a minimum
    filter and then a moving average of the same width. Each averaged gain is a mean of
    values that are all <= the raw gain at that sample, so no sample ends above ceiling."""
    x2 = as2d(x)
    a = np.abs(x2).max(axis=1)
    g = np.minimum(1.0, ceiling / np.maximum(a, 1e-12))
    w = max(3, int(sr * window_ms / 1000.0) | 1)
    h = w // 2
    gp = np.concatenate([np.ones(h), g, np.ones(h)])
    m = np.lib.stride_tricks.sliding_window_view(gp, w).min(axis=1)
    mp = np.concatenate([np.ones(h), m, np.ones(h)])
    c = np.concatenate([[0.0], np.cumsum(mp)])
    gs = (c[w:] - c[:-w]) / w
    gs = np.minimum(gs, g)  # guard against float rounding
    y = x2 * gs[:, None]
    return y[:, 0] if x.ndim == 1 else y


def master(x, target_lufs, peak_ceiling_db=-1.3, max_reduction_db=8.0, sr=SR):
    """DC removal, trim, fades, loudness gain, a short peak limiter, then a true-peak cap.

    Short sounds with sharp transients would end far below the loudness target if the gain
    were only capped by the peak, so the transient peaks are first limited (by at most
    max_reduction_db). The true-peak cap at the end always wins: the result is never clipped."""
    x = highpass_fft(x, 18.0, sr)
    x = trim_head(x)
    x = trim_tail(x)
    x = fades(x)
    x = remove_dc(x)
    ceiling = 10 ** (peak_ceiling_db / 20.0)
    y = x
    unlimited_peak = None
    for _ in range(3):
        g = 10 ** ((target_lufs - momentary_max(y)) / 20.0)
        y = y * g
        unlimited_peak = sample_peak(y) if unlimited_peak is None else unlimited_peak * g
        tp = oversample_peak(y)
        if tp <= ceiling:
            break
        want = ceiling * 0.97 * sample_peak(y) / tp
        lowest = unlimited_peak * 10 ** (-max_reduction_db / 20.0)
        y = limit(y, max(want, lowest))
    tp = oversample_peak(y)
    if tp > ceiling:
        y = y * (ceiling / tp)
    y = trim_lead(y)
    y = remove_dc(y)
    y = as2d(y)
    return y if y.shape[1] > 1 else y[:, 0]
