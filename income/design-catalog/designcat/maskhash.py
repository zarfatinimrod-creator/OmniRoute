"""Near-duplicate detection on rendered art.

A file's mask hash: render it at 256 x 256 (over white), take the most common colour as the
background, mark every pixel that differs from it by more than 24 in any channel as ink, and
average the ink over 8 x 8 blocks (32 x 32 values). Each block keeps one bit: 1 where it holds
more ink than the mean of its 5 x 5 block neighbourhood (wrapping at the edges). Comparing a
block with its neighbours rather than with one global level keeps the inner structure of the
art (lines, gaps, texture); a global level reduces sparse line art to a filled silhouette, and
two unrelated centred motifs of the same outline would look alike.

The distance between two files is the smallest Hamming distance over the 8 rotations and
mirror images, and, when a seamless pattern is involved, over cyclic shifts in steps of 1/8 of
the tile. A recolour, a flip, a quarter turn or a shifted crop of the same artwork lands near
0 (tests/test_maskhash.py renders each one); different artwork must land at THRESHOLD x 1024
bits or more.
"""
import numpy as np

SIZE = 256
BITS = 32
INK_DELTA = 24
THRESHOLD = 0.21  # x 1024 bits: 216 bits (raised from 0.20 to keep a margin)
NEIGHBOURHOOD = 2  # blocks on each side: a 5 x 5 window


def ink_mask(rgb):
    """Boolean ink mask of an RGB uint8 array."""
    flat = rgb.reshape(-1, 3)
    keys = (flat[:, 0].astype(np.int64) << 16) | (flat[:, 1].astype(np.int64) << 8) | flat[:, 2]
    vals, counts = np.unique(keys, return_counts=True)
    bg = vals[np.argmax(counts)]
    bgc = np.array([(bg >> 16) & 255, (bg >> 8) & 255, bg & 255], dtype=np.int16)
    diff = np.abs(rgb.astype(np.int16) - bgc[None, None, :])
    return (diff > INK_DELTA).any(axis=2)


def block_ink(rgb):
    """32 x 32 ink fractions from a 256 x 256 RGB render."""
    if rgb.shape[0] != SIZE or rgb.shape[1] != SIZE:
        raise ValueError("render at %d x %d first" % (SIZE, SIZE))
    b = SIZE // BITS
    return ink_mask(rgb).astype(np.float64).reshape(BITS, b, BITS, b).mean(axis=(1, 3))


def mask_bits(rgb):
    """32 x 32 boolean array from a 256 x 256 RGB render."""
    frac = block_ink(rgb)
    local = np.zeros_like(frac)
    for dy in range(-NEIGHBOURHOOD, NEIGHBOURHOOD + 1):
        for dx in range(-NEIGHBOURHOOD, NEIGHBOURHOOD + 1):
            local += np.roll(np.roll(frac, dy, axis=0), dx, axis=1)
    local /= (2 * NEIGHBOURHOOD + 1) ** 2
    return frac > local + 1e-9


def to_hex(bits):
    flat = np.packbits(bits.astype(np.uint8).reshape(-1))
    return flat.tobytes().hex()


def from_hex(text):
    raw = np.frombuffer(bytes.fromhex(text), dtype=np.uint8)
    return np.unpackbits(raw)[: BITS * BITS].reshape(BITS, BITS).astype(bool)


def variants(bits):
    """The 8 rotations and mirror images."""
    out = []
    b = bits
    for _ in range(4):
        out.append(b)
        out.append(b[:, ::-1])
        b = np.rot90(b)
    return out


def distance(a, b, shifts=False):
    """Smallest Hamming distance between hash a and the variants of hash b."""
    step = BITS // 8
    offsets = [(dy, dx) for dy in range(0, BITS, step) for dx in range(0, BITS, step)] if shifts else [(0, 0)]
    best = BITS * BITS
    for v in variants(b):
        if shifts:
            stack = np.stack([np.roll(np.roll(v, dy, axis=0), dx, axis=1) for dy, dx in offsets])
            d = int((stack != a[None]).sum(axis=(1, 2)).min())
        else:
            d = int((v != a).sum())
        best = min(best, d)
    return best


def min_bits():
    return int(np.ceil(THRESHOLD * BITS * BITS))
