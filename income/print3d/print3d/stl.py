"""Binary STL writer and reader (our own code, numpy only)."""
import struct

import numpy as np

HEADER = b"print3d binary STL, units mm"

_DT = np.dtype([("n", "<f4", (3,)), ("v", "<f4", (3, 3)), ("a", "<u2")])


def normals(v, f):
    a = np.asarray(v, dtype=np.float64)
    n = np.cross(a[f[:, 1]] - a[f[:, 0]], a[f[:, 2]] - a[f[:, 0]])
    ln = np.linalg.norm(n, axis=1, keepdims=True)
    ln[ln == 0] = 1.0
    return n / ln


def encode(v, f):
    """Bytes of a binary STL for mesh (V, F)."""
    v = np.asarray(v, dtype=np.float32)
    rec = np.zeros(len(f), dtype=_DT)
    rec["n"] = normals(v, f).astype(np.float32)
    rec["v"] = v[f]
    head = HEADER.ljust(80, b" ")[:80]
    return head + struct.pack("<I", len(f)) + rec.tobytes()


def write(path, v, f):
    data = encode(v, f)
    with open(path, "wb") as fh:
        fh.write(data)
    return len(data)


def read_soup(path):
    """Triangles of a binary STL as a float32 array (m, 3, 3)."""
    with open(path, "rb") as fh:
        data = fh.read()
    if len(data) < 84:
        raise ValueError("not a binary STL")
    n = struct.unpack("<I", data[80:84])[0]
    if len(data) != 84 + 50 * n:
        raise ValueError("binary STL size does not match its triangle count")
    rec = np.frombuffer(data, dtype=_DT, count=n, offset=84)
    return np.array(rec["v"], dtype=np.float32)


def read(path):
    """(V, F) with exactly equal positions merged."""
    soup = read_soup(path)
    flat = soup.reshape(-1, 3)
    v, inv = np.unique(flat, axis=0, return_inverse=True)
    return v, inv.reshape(-1, 3).astype(np.int64)
