"""Printability and acceptance checks on finished files (spec section 6, C2-C10).

Every function takes plain meshes (V, F) read back from the written STL, not the in-memory
geometry, so the checks test what a buyer downloads.
"""
import math

import numpy as np
from shapely.affinity import scale as sh_scale
from shapely.geometry import Polygon
from shapely.ops import unary_union

from . import solid, stl, threemf
from .strokes import as_polygons

MIN_TRI_AREA = 1e-6
WALL_R = 0.39  # opening radius: nothing thinner than ~0.8 mm survives
WALL_PIECE = 0.5  # mm2
OVERHANG_NZ = -0.71
OVERHANG_MAX = 0.02
BED = 180.0


# ------------------------------------------------------------------ C2

def topology(v, f):
    """Edge pairing, triangle areas and signed volume of a mesh."""
    e = np.concatenate([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]])
    n = int(v.shape[0]) + 1
    fwd = e[:, 0] * n + e[:, 1]
    rev = e[:, 1] * n + e[:, 0]
    uniq_fwd = len(np.unique(fwd)) == len(fwd)  # no directed edge used twice
    paired = np.isin(fwd, rev).all()  # every edge has its opposite
    a = np.asarray(v, dtype=np.float64)
    areas = np.linalg.norm(np.cross(a[f[:, 1]] - a[f[:, 0]], a[f[:, 2]] - a[f[:, 0]]), axis=1) / 2
    vol = solid.mesh_volume(v, f)
    return dict(edges_ok=bool(uniq_fwd and paired), min_area=float(areas.min()) if len(f) else 0.0,
                volume=vol)


def check_stl(path):
    v, f = stl.read(path)
    t = topology(v, f)
    man = solid.from_arrays(v, f)
    status = str(man.status())
    mvol = man.volume() if status.endswith("NoError") else 0.0
    ok = (t["edges_ok"] and t["min_area"] >= MIN_TRI_AREA and t["volume"] > 0
          and status.endswith("NoError") and abs(mvol - t["volume"]) <= 0.001 * t["volume"])
    return ok, dict(t, status=status, manifold_volume=mvol, triangles=len(f)), (v, f, man)


# ------------------------------------------------------------------ C3

def _tri_set(v, f):
    """Triangles as tuples of exact float32 vertex positions, rotated to a canonical start."""
    a = np.asarray(v, dtype=np.float32).view(np.int32).reshape(-1, 3).astype(np.int64)
    tris = a[f]  # (m, 3, 3)
    out = set()
    for t in tris:
        k = min(range(3), key=lambda i: tuple(t[i]))
        out.add(tuple(map(tuple, (t[k], t[(k + 1) % 3], t[(k + 2) % 3]))))
    return out


def _vset(v):
    """Vertex positions as exact float32 bit patterns (3MF stores 9 significant digits, which
    round-trips float32, so the twin must match the STL exactly; stricter than 1e-4 mm)."""
    return {tuple(p) for p in np.asarray(v, dtype=np.float32).view(np.int32).reshape(-1, 3)}


def check_3mf(mf_path, stl_mesh, mode="single"):
    """C3. mode "single": one object, same vertex and triangle sets as the STL. "bodies": one
    object per body; their union has the STL's vertex and triangle sets. "colour" (D2): the
    letter is a second object touching the tile, so the shared face is inside the union; the
    two objects' volumes add up to the STL volume and their bounding box equals the STL's."""
    objs, unit = threemf.read(mf_path)
    if unit != "millimeter":
        return False, dict(unit=unit)
    v, f = stl_mesh
    if mode in ("single", "bodies"):
        if mode == "single" and len(objs) != 1:
            return False, dict(objects=len(objs))
        vs, ts = set(), set()
        for _, mv, mf in objs:
            vs |= _vset(mv)
            ts |= _tri_set(mv, mf)
        same_v, same_t = vs == _vset(v), ts == _tri_set(v, f)
        return same_v and same_t, dict(objects=len(objs), vertices_equal=same_v,
                                       triangles_equal=same_t)
    vols = [solid.mesh_volume(mv, mf) for _, mv, mf in objs]
    total = solid.mesh_volume(v, f)
    lo = np.min([mv.min(axis=0) for _, mv, _ in objs], axis=0)
    hi = np.max([mv.max(axis=0) for _, mv, _ in objs], axis=0)
    slo, shi = solid.bbox(v)
    ok = (abs(sum(vols) - total) <= 0.001 * total and np.allclose(lo, slo, atol=1e-3)
          and np.allclose(hi, shi, atol=1e-3)
          and all(topology(mv, mf)["edges_ok"] for _, mv, mf in objs))
    return ok, dict(objects=len(objs), volume_sum=round(sum(vols), 3), stl_volume=round(total, 3))


# ------------------------------------------------------------------ C4 / C5

def bodies(man, min_volume=0.5):
    return [b for b in man.decompose() if b.volume() >= min_volume]


def check_bed(v, man, contact_min=30.0):
    lo, hi = solid.bbox(v)
    size = hi - lo
    contact = []
    for b in bodies(man):
        bz = b.bounding_box()[2]
        contact.append(solid.slice_geom(b, bz + 0.1).area if bz < 0.001 else 0.0)
    ok = abs(lo[2]) <= 0.001 and (size <= BED + 1e-6).all() and min(contact) >= contact_min
    return ok, dict(min_z=float(lo[2]), size=[round(float(s), 2) for s in size],
                    contact=[round(c, 1) for c in contact])


# ------------------------------------------------------------------ C6

def opening(p, r=WALL_R):
    return p.buffer(-r, join_style="mitre", mitre_limit=10).buffer(r, quad_segs=8)


def check_walls(man, step=0.2):
    top = man.bounding_box()[5]
    worst, at = 0.0, None
    z = 0.1
    while z < top:
        p = solid.slice_geom(man, z)
        if not p.is_empty:
            rest = p.difference(opening(p))
            for g in as_polygons(rest):
                if g.area > worst:
                    worst, at = g.area, (round(z, 2), [round(c, 1) for c in g.centroid.coords[0]])
        z += step
    return worst <= WALL_PIECE, dict(worst_piece_mm2=round(worst, 3), at=at)


# ------------------------------------------------------------------ C7

def check_overhang(v, f, bridges=()):
    a = np.asarray(v, dtype=np.float64)
    cr = np.cross(a[f[:, 1]] - a[f[:, 0]], a[f[:, 2]] - a[f[:, 0]])
    area = np.linalg.norm(cr, axis=1) / 2
    nz = np.divide(cr[:, 2], 2 * area, out=np.zeros(len(f)), where=area > 0)
    cz = a[f].mean(axis=1)[:, 2]
    down = (nz < OVERHANG_NZ) & (cz > 0.3)
    allowed = np.zeros(len(f), dtype=bool)
    spans = []
    for z, max_span in bridges:
        cand = down & (nz < -0.999) & (np.abs(cz - z) < 0.02)
        if not cand.any():
            continue
        tris = [Polygon(a[t][:, :2]) for t in f[cand]]
        region = unary_union([t.buffer(1e-4) for t in tris if t.area > 0])
        for g in as_polygons(region):
            mrr = g.minimum_rotated_rectangle
            xs, ys = mrr.exterior.coords.xy
            sides = [math.hypot(xs[i + 1] - xs[i], ys[i + 1] - ys[i]) for i in range(2)]
            span = min(sides)
            spans.append(round(span, 2))
        if spans and max(spans) <= max_span:
            allowed |= cand
    frac = float(area[down & ~allowed].sum() / area.sum())
    return frac <= OVERHANG_MAX, dict(overhang_fraction=round(frac, 4), bridge_spans=spans)


# ------------------------------------------------------------------ helpers

def com(v, f):
    a = np.asarray(v, dtype=np.float64)
    p0, p1, p2 = a[f[:, 0]], a[f[:, 1]], a[f[:, 2]]
    vol = np.einsum("ij,ij->i", p0, np.cross(p1, p2)) / 6.0
    c = (p0 + p1 + p2) / 4.0
    return (c * vol[:, None]).sum(axis=0) / vol.sum()


def iou(a, b):
    u = a.union(b).area
    return a.intersection(b).area / u if u > 0 else 0.0


def parity_region(geom):
    """Points enclosed by an odd number of material outlines and not material themselves
    (the cookie region inside a cutter's blade)."""
    filled = Polygon()
    for p in as_polygons(geom):
        filled = filled.symmetric_difference(Polygon(p.exterior))
    return filled.difference(geom)


def mirror_x(g):
    return sh_scale(g, xfact=-1.0, yfact=1.0, origin=(0, 0))


# ------------------------------------------------------------------ C8 gragger

def check_gragger(v, f):
    from .designs import gragger as g
    man = solid.from_arrays(v, f)
    bs = bodies(man)
    if len(bs) != 2:
        return False, dict(bodies=len(bs))
    rotor = max(bs, key=lambda b: b.bounding_box()[5])
    frame = min(bs, key=lambda b: b.bounding_box()[5])
    gap = rotor.min_gap(frame, 2.0)
    retained = all((frame.translate([0, 0, dz]) ^ rotor).volume() > 1e-3 for dz in (1.0, -1.0))
    zone = solid.extrude(g.tip_zone(), -1.0, g.TONGUE_H + 1.0)
    engaged, outside = 0, 0.0
    for a in range(0, 360, 15):
        inter = frame.rotate([0, 0, a]) ^ rotor
        vol = inter.volume()
        if vol > 1e-3:
            engaged += 1
            outside = max(outside, (inter - zone.rotate([0, 0, a])).volume())
    tip, u, n, length = g.tongue_geometry()
    mid = tip + u * length / 2
    from shapely.geometry import LineString
    cut = LineString([tuple(mid - n * 1.4), tuple(mid + n * 1.4)])
    sl = solid.slice_geom(frame, g.TONGUE_H / 2)
    thick = sl.intersection(cut).length
    ok = (gap >= 0.35 and retained and engaged >= 1 and outside <= 1e-3
          and abs(thick - g.TONGUE_T) <= 0.05)
    return ok, dict(min_gap=round(gap, 3), retained=retained, engaged_angles=engaged,
                    outside_tip_zone_mm3=round(outside, 4), tongue_thickness=round(thick, 3))


# ------------------------------------------------------------------ C9 cutter

def check_cutter(v, f, ch, size):
    from .designs import cutter
    p = cutter.SIZES[size]
    h = p["height"]
    use_v = solid.transform_arrays(v, solid.mat_translate(0, 0, h) @ solid.mat_rot_x180())
    man = solid.from_arrays(use_v, f)
    d, holes = cutter.footprint(ch, size)
    sl = solid.slice_geom(man, 0.5)
    # the cut pieces: areas enclosed by the blade. Where a letter's opening is narrower than
    # two blade walls (mem), the blade also closes off a scrap piece that does not touch the
    # letter; the cookie is the pieces that overlap D.
    pieces = as_polygons(parity_region(sl))
    region = unary_union([g for g in pieces if g.intersection(d).area > 0.01 * g.area])
    scrap = sum(g.area for g in pieces if g.intersection(d).area <= 0.01 * g.area)
    i_d = iou(region, d)
    i_m = iou(region, mirror_x(d))
    self_m = iou(d, mirror_x(d))
    mirror_ok = self_m >= 0.9 or (i_d - i_m) >= 0.1
    counters_ok = all(len(p_.interiors) >= 1 for p_ in as_polygons(region)) if holes else True
    if holes:
        counters_ok = sum(len(p_.interiors) for p_ in as_polygons(region)) >= len(holes)
    tip = solid.slice_geom(man, 1.0)
    upper = solid.slice_geom(man, 5.0)
    tip_ref = d.buffer(cutter.TIP_T, quad_segs=8).difference(d)
    up_ref = d.buffer(cutter.BLADE_T, quad_segs=8).difference(d)
    tip_ok = abs(tip.area - tip_ref.area) <= 0.03 * tip_ref.area
    up_ok = abs(upper.area - up_ref.area) <= 0.04 * up_ref.area
    lip = solid.slice_geom(man, h - 1.0)
    db, lb = d.bounds, lip.bounds
    lip_ok = all(abs((lb[i] - db[i]) - s * (cutter.BLADE_T + cutter.LIP_OUT)) <= 0.3
                 for i, s in ((0, -1), (1, -1), (2, 1), (3, 1)))
    one = len(bodies(man)) == 1
    height_ok = abs(solid.bbox(use_v)[1][2] - h) < 1e-3
    ok = i_d >= 0.98 and mirror_ok and counters_ok and tip_ok and up_ok and lip_ok and one and height_ok
    return ok, dict(iou=round(i_d, 4), iou_mirrored=round(i_m, 4), self_mirror=round(self_m, 4),
                    scrap_pieces_mm2=round(scrap, 1),
                    counters=counters_ok, tip_area_ok=tip_ok, blade_area_ok=up_ok, lip_ok=lip_ok,
                    one_body=one)


# ------------------------------------------------------------------ C10 dreidel

def check_dreidel(v, f, version):
    from .designs import dreidel as dr
    d = dr.dims()
    top = float(solid.bbox(v)[1][2])
    use_v = solid.transform_arrays(v, solid.mat_translate(0, 0, top) @ solid.mat_rot_x180())
    c = com(use_v, f)
    off = math.hypot(c[0], c[1])
    tip_z = float(np.asarray(use_v, dtype=np.float64)[:, 2].min())  # 0 by construction
    scores = []
    for ch, normal in zip(dr.VERSIONS[version], dr.FACES):
        m = dr.face_matrix(normal, d)
        right, up, inward = m[:3, 0], m[:3, 1], m[:3, 2]
        out = -inward
        zc = (d["z_body0"] + d["z_body1"]) / 2
        rows = np.eye(4)
        rows[0, :3], rows[1, :3], rows[2, :3] = right, up, out
        rows[1, 3] = -zc
        loc = solid.transform_arrays(use_v, rows)
        man = solid.from_arrays(loc, f)
        ref = dr.letter_raw(ch)  # the strokes footprint itself, not the engraved outline
        sl = solid.slice_geom(man, d["half"] - dr.DEPTH / 2)
        win = ref.envelope.buffer(1.0, join_style="mitre")
        engraved = win.difference(sl)
        scores.append(round(iou(engraved, ref), 4))
    ok = off <= 0.3 and all(s >= 0.95 for s in scores) and abs(tip_z) < 1e-3
    return ok, dict(com_offset=round(off, 4), letter_iou=scores, tip_z=round(tip_z, 4))
