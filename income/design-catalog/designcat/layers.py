"""Geometry collected per named layer and written as one group per layer: wrapped onto the
torus for seamless patterns, or cut at the artboard for everything else."""
from shapely import affinity
from shapely.ops import unary_union

from . import geom as G


class Layers:
    def __init__(self, palette, width, height, tiled=True):
        self.palette = palette
        self.w, self.h = width, height
        self.tiled = tiled
        self.order = []
        self.geo = {}

    def declare(self, *pairs):
        """Fix the drawing order of layers up front (first declared = bottom)."""
        for name, colour in pairs:
            self.add(name, colour, None)
        return self

    def add(self, name, colour, g):
        key = (name, colour)
        if key not in self.geo:
            self.geo[key] = []
            self.order.append(key)
        if g is not None and not g.is_empty:
            self.geo[key].append(g)

    def merged(self, name, colour):
        return unary_union(self.geo.get((name, colour), []))

    def write(self, doc):
        layers = [(n, c, unary_union(self.geo[(n, c)])) for n, c in self.order if self.geo[(n, c)]]
        dx = dy = 0.0
        if self.tiled:
            dx, dy = G.quiet_shift_torus([g for _, _, g in layers], self.w, self.h)
        for name, colour, g in layers:
            if self.tiled:
                g = G.wrap(affinity.translate(g, dx, dy) if (dx or dy) else g, self.w, self.h)
            else:
                g = G.clip(g, self.w, self.h)
            # collinear points only: designcat.curves turns the smooth runs into Beziers
            doc.group(name).fill(g.simplify(0.05), self.palette[colour])
