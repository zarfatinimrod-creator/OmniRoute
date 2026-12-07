"""A very small MP4 box reader: enough to prove fast start and the absence of edit lists."""

from __future__ import annotations

import struct

_CONTAINERS = {b"moov", b"trak", b"edts", b"mdia", b"minf", b"stbl", b"udta"}


def boxes(data: bytes, start: int = 0, end: int | None = None, depth: int = 0):
    """Yield (depth, type, offset, size) for every box, descending into containers."""
    end = len(data) if end is None else end
    pos = start
    while pos + 8 <= end:
        size, kind = struct.unpack(">I4s", data[pos:pos + 8])
        header = 8
        if size == 1:
            size = struct.unpack(">Q", data[pos + 8:pos + 16])[0]
            header = 16
        elif size == 0:
            size = end - pos
        if size < header or pos + size > end:
            break
        yield depth, kind.decode("latin-1"), pos, size
        if kind in _CONTAINERS:
            yield from boxes(data, pos + header, pos + size, depth + 1)
        pos += size


def summary(path) -> dict:
    with open(path, "rb") as f:
        data = f.read()
    found = list(boxes(data))
    top = [kind for depth, kind, _, _ in found if depth == 0]
    return {"top_level": top,
            "fast_start": "moov" in top and "mdat" in top and top.index("moov") < top.index("mdat"),
            "edit_lists": sum(kind == "elst" for _, kind, _, _ in found)}
