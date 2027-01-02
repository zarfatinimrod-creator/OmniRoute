"""Periodic (tileable) noise fields on a square grid.

Every function returns a float64 array of shape (size, size) that wraps around: the pixel
after the last column is the first column, and the same for rows. That is what makes the
textures seamless. Spectral noise is periodic because it only uses integer frequency bins;
blurs use the FFT (wrap-around by nature); derivatives use np.roll.
"""

import numpy as np


def _freq_grid(size):
    """Integer cycles-per-tile frequency coordinates for rfft2 output."""
    fy = np.fft.fftfreq(size) * size
    fx = np.fft.rfftfreq(size) * size
    return np.meshgrid(fx, fy)


def normalize(a, lo=0.0, hi=1.0):
    """Min-max rescale to [lo, hi]."""
    mn, mx = float(a.min()), float(a.max())
    if mx - mn < 1e-12:
        return np.full_like(a, (lo + hi) / 2.0)
    return lo + (a - mn) * (hi - lo) / (mx - mn)


def standardize(a):
    """Zero mean, unit standard deviation."""
    s = float(a.std())
    return (a - a.mean()) / (s if s > 1e-12 else 1.0)


def spectral(size, rng, beta=2.0, fmin=1.0, fmax=None, stretch=(1.0, 1.0), angle=0.0):
    """Fractal noise made in the frequency domain.

    beta follows the 1-D convention (2 = smooth "brown" noise, 1 = rough "pink" noise,
    0 = white); in 2-D that is a power spectrum of 1/f^(beta + 1).
    fmin/fmax are in cycles per tile. stretch=(sx, sy) squeezes the spectrum so features
    get long in one direction (wood grain, brushed metal); angle rotates that direction.
    Result is standardized (mean 0, std 1).
    """
    fmax = fmax if fmax is not None else size / 2.0
    fx, fy = _freq_grid(size)
    ca, sa = np.cos(angle), np.sin(angle)
    u = (fx * ca + fy * sa) * stretch[0]
    v = (-fx * sa + fy * ca) * stretch[1]
    f = np.sqrt(u * u + v * v)
    f[0, 0] = 1.0
    amp = f ** (-(beta + 1.0) / 2.0)
    # soft band edges so there is no ringing
    amp *= 1.0 / (1.0 + (fmin / np.maximum(f, 1e-9)) ** 8)
    amp *= 1.0 / (1.0 + (f / fmax) ** 8)
    amp[0, 0] = 0.0
    white = rng.standard_normal((size, size))
    out = np.fft.irfft2(np.fft.rfft2(white) * amp, s=(size, size))
    return standardize(out)


def blur(a, sigma):
    """Gaussian blur with wrap-around (sigma in pixels)."""
    if sigma <= 0:
        return a.copy()
    h, w = a.shape
    fy = np.fft.fftfreq(h)[:, None]
    fx = np.fft.rfftfreq(w)[None, :]
    g = np.exp(-2.0 * (np.pi ** 2) * (sigma ** 2) * (fx * fx + fy * fy))
    return np.fft.irfft2(np.fft.rfft2(a) * g, s=(h, w))


def blur_aniso(a, sx, sy):
    """Gaussian blur with different sigma along x and y (wrap-around)."""
    h, w = a.shape
    fy = np.fft.fftfreq(h)[:, None]
    fx = np.fft.rfftfreq(w)[None, :]
    g = np.exp(-2.0 * (np.pi ** 2) * ((sx * fx) ** 2 + (sy * fy) ** 2))
    return np.fft.irfft2(np.fft.rfft2(a) * g, s=(h, w))


def sample(field, x, y):
    """Bilinear sample of a periodic field at pixel coordinates (wraps)."""
    h, w = field.shape
    x0 = np.floor(x).astype(np.int64)
    y0 = np.floor(y).astype(np.int64)
    tx = x - x0
    ty = y - y0
    x0 %= w
    y0 %= h
    x1 = (x0 + 1) % w
    y1 = (y0 + 1) % h
    a = field[y0, x0] * (1 - tx) + field[y0, x1] * tx
    b = field[y1, x0] * (1 - tx) + field[y1, x1] * tx
    return a * (1 - ty) + b * ty


def coords(size):
    """Pixel coordinate grids (x, y), each (size, size) float64."""
    r = np.arange(size, dtype=np.float64)
    return np.meshgrid(r, r)


def warp(field, dx, dy):
    """Domain warp: out(x, y) = field(x + dx, y + dy). Periodic if dx, dy are."""
    x, y = coords(field.shape[0])
    return sample(field, x + dx, y + dy)


def ridged(n):
    """Ridged transform of standardized noise: sharp crests, soft valleys, ~[0, 1]."""
    r = 1.0 - np.abs(np.tanh(n * 0.8))
    return r * r


def gradient_mag(h):
    """Slope magnitude with wrap-around central differences."""
    gx = (np.roll(h, -1, axis=1) - np.roll(h, 1, axis=1)) * 0.5
    gy = (np.roll(h, -1, axis=0) - np.roll(h, 1, axis=0)) * 0.5
    return np.sqrt(gx * gx + gy * gy)


def smoothstep(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def erode(h, iterations=6, strength=0.5, sigma=1.5):
    """Cheap erosion look: repeatedly lowers high-slope areas and deposits into hollows.

    Not a physical simulation; it softens crests and fills gullies the way weathering
    does, and stays periodic because it only uses np.roll and FFT blur.
    """
    h = h.copy()
    for _ in range(iterations):
        slope = gradient_mag(h)
        s = slope / (slope.max() + 1e-12)
        smooth = blur(h, sigma)
        h = h + (smooth - h) * strength * s
        hollow = np.clip(smooth - h, 0, None)
        h = h + hollow * 0.3
    return h


def warp_nearest(field, dx, dy):
    """Domain warp with nearest-pixel lookup, for integer labels such as cell ids."""
    h, w = field.shape
    x, y = coords(h)
    xi = np.rint(x + dx).astype(np.int64) % w
    yi = np.rint(y + dy).astype(np.int64) % h
    return field[yi, xi]
