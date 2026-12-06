"""Small helpers between shapely (2D), manifold3d (3D) and plain numpy meshes.

A "mesh" here is (V, F): V float32 (n, 3) vertex positions in mm, F int64 (m, 3) triangles
with outward (counter-clockwise seen from outside) winding. `canonical()` gives the same
arrays for the same geometry, so output files are byte-identical between builds.
"""
import math

import numpy as np
import manifold3d as m3
from shapely.geometry import MultiPolygon, Polygon
from shapely.geometry.polygon import orient
from shapely.ops import unary_union

from .strokes import as_polygons

SEG = 48  # circular segments for round parts
m3.set_circular_segments(SEG)


# ---------------------------------------------------------------- 2D -> 3D

def contours(geom):
    """Closed rings of a shapely area as (n, 2) float64 arrays, exteriors CCW, holes CW."""
    out = []
    for p in as_polygons(geom):
        p = orient(p, 1.0)
        out.append(np.asarray(p.exterior.coords, dtype=np.float64)[:-1])
        for r in p.interiors:
            out.append(np.asarray(r.coords, dtype=np.float64)[:-1])
    return out


def cross_section(geom):
    cs = contours(geom)
    if not cs:
        return m3.CrossSection()
    return m3.CrossSection(cs, m3.FillRule.Positive)


def extrude(geom, z0, z1):
    """Prism of a shapely area from z0 to z1."""
    if z1 <= z0:
        raise ValueError("empty extrusion")
    return cross_section(geom).extrude(z1 - z0).translate([0.0, 0.0, z0])


def prism_hull(layers):
    """Convex hull of horizontal outlines: layers = [(shapely area, z), ...]."""
    pts = []
    for geom, z in layers:
        for c in contours(geom):
            pts.append(np.column_stack([c, np.full(len(c), float(z))]))
    return m3.Manifold.hull_points(np.vstack(pts))


def revolve(profile):
    """Solid of revolution about Z of a shapely area in the (r, z) half plane (r >= 0)."""
    return cross_section(profile).revolve(SEG * 2)


def union(parts):
    parts = [p for p in parts if p is not None and not p.is_empty()]
    if not parts:
        return m3.Manifold()
    return m3.Manifold.batch_boolean(parts, m3.OpType.Add)


def rot_z(man, deg, cx=0.0, cy=0.0):
    return man.translate([-cx, -cy, 0]).rotate([0, 0, deg]).translate([cx, cy, 0])


def rounded_rect(w, h, r, cx=0.0, cy=0.0):
    """Rectangle w x h centred at (cx, cy) with corner radius r."""
    from shapely.geometry import box
    if r <= 0:
        return box(cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2)
    return box(cx - w / 2 + r, cy - h / 2 + r, cx + w / 2 - r, cy + h / 2 - r).buffer(r, quad_segs=8)


def circle(r, cx=0.0, cy=0.0, n=SEG):
    a = np.linspace(0, 2 * math.pi, n, endpoint=False)
    return Polygon(np.column_stack([cx + r * np.cos(a), cy + r * np.sin(a)]))


def regular_polygon_ok(geom):
    return geom.is_valid and not geom.is_empty


# ---------------------------------------------------------------- meshes

def clean(man, min_volume=0.5):
    """Drop numerical slivers: bodies smaller than min_volume mm3."""
    bodies = man.decompose()
    keep = [b for b in bodies if b.volume() >= min_volume]
    if len(keep) == len(bodies):
        return man
    return m3.Manifold.compose(keep)


class MeshError(ValueError):
    pass


def _raw(man):
    mesh = man.to_mesh()
    return (np.asarray(mesh.vert_properties, dtype=np.float32)[:, :3],
            np.asarray(mesh.tri_verts, dtype=np.int64))


def to_arrays(man):
    """Canonical (V, F) of a manifold: slivers removed, then a 1 micron simplify that collapses
    needle triangles left by booleans. Distinct vertices at one position (pinched contacts)
    would merge in an STL, so they are refused."""
    man = clean(man).simplify(1e-3)
    v, f = _raw(man)
    if len(np.unique(v, axis=0)) != len(v):
        raise MeshError("mesh has pinched vertices (distinct vertices at one position)")
    return canonical(v, f)


def canonical(v, f):
    """Merge equal float32 positions, drop index-degenerate triangles, sort vertices and faces."""
    v = np.ascontiguousarray(v, dtype=np.float32)
    uniq, inv = np.unique(v, axis=0, return_inverse=True)
    inv = inv.reshape(-1)
    f = inv[f]
    f = f[(f[:, 0] != f[:, 1]) & (f[:, 1] != f[:, 2]) & (f[:, 0] != f[:, 2])]
    used = np.unique(f.reshape(-1))
    remap = np.full(len(uniq), -1, dtype=np.int64)
    remap[used] = np.arange(len(used))
    uniq = uniq[used]
    f = remap[f]
    # rotate each triangle so its smallest index comes first (keeps the winding)
    k = np.argmin(f, axis=1)
    rows = np.arange(len(f))
    f = np.column_stack([f[rows, k], f[rows, (k + 1) % 3], f[rows, (k + 2) % 3]])
    order = np.lexsort((f[:, 2], f[:, 1], f[:, 0]))
    return uniq, f[order]


def from_arrays(v, f):
    mesh = m3.Mesh(vert_properties=np.ascontiguousarray(v, dtype=np.float32),
                   tri_verts=np.ascontiguousarray(f, dtype=np.uint32))
    return m3.Manifold(mesh)


def transform_arrays(v, mat):
    """Apply a 4x4 matrix to vertices (float64 math, float32 out)."""
    a = np.asarray(v, dtype=np.float64)
    h = np.column_stack([a, np.ones(len(a))]) @ np.asarray(mat, dtype=np.float64).T
    return h[:, :3].astype(np.float32)


def mesh_volume(v, f):
    a = np.asarray(v, dtype=np.float64)
    return float(np.einsum("ij,ij->i", a[f[:, 0]], np.cross(a[f[:, 1]], a[f[:, 2]])).sum() / 6.0)


def mesh_area(v, f):
    a = np.asarray(v, dtype=np.float64)
    return float(np.linalg.norm(np.cross(a[f[:, 1]] - a[f[:, 0]], a[f[:, 2]] - a[f[:, 0]]), axis=1).sum() / 2)


def bbox(v):
    a = np.asarray(v, dtype=np.float64)
    return a.min(axis=0), a.max(axis=0)


def drop_to_bed(man):
    """Move a manifold so its lowest point is z = 0."""
    lo = man.bounding_box()
    return man.translate([0.0, 0.0, -lo[2]])


# ---------------------------------------------------------------- slices

def slice_geom(man, z):
    """Shapely area of the section at height z."""
    polys = man.slice(z).to_polygons()
    rings = [Polygon(np.asarray(p, dtype=np.float64)) for p in polys if len(p) >= 3]
    if not rings:
        return Polygon()
    # even-odd: XOR of all ring areas
    geom = Polygon()
    for r in rings:
        r = r if r.is_valid else r.buffer(0)
        geom = geom.symmetric_difference(r)
    return geom


def mat_rot_x180():
    return np.array([[1, 0, 0, 0], [0, -1, 0, 0], [0, 0, -1, 0], [0, 0, 0, 1]], dtype=np.float64)


def mat_translate(x, y, z):
    m = np.eye(4)
    m[:3, 3] = [x, y, z]
    return m


def mat_rot(axis, deg):
    t = math.radians(deg)
    c, s = math.cos(t), math.sin(t)
    m = np.eye(4)
    if axis == "x":
        m[1:3, 1:3] = [[c, -s], [s, c]]
    elif axis == "y":
        m[0, 0], m[0, 2], m[2, 0], m[2, 2] = c, s, -s, c
    else:
        m[0:2, 0:2] = [[c, -s], [s, c]]
    return m


def apply_mat(man, mat):
    """Apply a 4x4 rigid matrix to a manifold."""
    return man.transform(np.asarray(mat, dtype=np.float64)[:3, :4])


def _h_shifts(length, step):
    n = max(1, int(round(length / 2 / step)))
    return [length / 2 * k / n for k in range(-n, n + 1)]


def h_dilate(g, length, step=0.05):
    """Minkowski sum with a horizontal segment of `length` (union of x translates)."""
    from shapely.affinity import translate
    return unary_union([translate(g, d, 0.0) for d in _h_shifts(length, step)])


def h_erode(g, length, step=0.05):
    from shapely.affinity import translate
    out = g
    for d in _h_shifts(length, step):
        out = out.intersection(translate(g, d, 0.0))
    return out


def h_close(g, length, step=0.05):
    """Fill every horizontal gap shorter than `length` (relief on a vertical face is sliced
    along horizontal lines, so a gap's horizontal chord is what a slice sees)."""
    return h_erode(h_dilate(g, length, step), length, step).simplify(0.005)


def h_open(g, length, step=0.05):
    """Remove every horizontal chord of `g` shorter than `length` (e.g. the tip of a round cap)."""
    return h_dilate(h_erode(g, length, step), length, step).simplify(0.005)


def union2d(geoms):
    return unary_union([g for g in geoms if g is not None and not g.is_empty])


def multipoly(geom):
    return MultiPolygon(as_polygons(geom))
