"""D2: letter tiles (plain and magnet) and D3: the two alef-bet puzzle trays."""
from shapely.affinity import translate

from .. import solid, strokes
from . import Part

TILE = 40.0
TILE_R = 4.0
PLAIN_T = 4.0
MAGNET_T = 5.0
RAISE = 1.6
BAND = 22.0  # 545 units -> 22 mm
W = 4.0
POCKET_D = 10.4  # for a 10 x 3 mm disc magnet
POCKET_H = 3.2

TRAY = 172.0
SLOT = 40.6
TRAY_H = 8.0
FLOOR = 2.0
ENGRAVE = 0.6
SLOT_R = 4.3
TRAYS = [strokes.ORDER[:14], strokes.ORDER[14:]]  # alef..mem (final kaf after kaf), the rest


def tile_letter(ch):
    """Letter footprint placed on a tile centred at the origin: x centred on its own width,
    y on a fixed baseline so that -160..710 units fits every letter."""
    d = strokes.letter_shape(ch, BAND, W)
    s = BAND / strokes.BAND
    minx, _, maxx, _ = d.bounds
    mid_y = (strokes.TOP + strokes.BOTTOM) / 2 * s
    return translate(d, -(minx + maxx) / 2, -mid_y)


def tile(ch, magnet=False):
    t = MAGNET_T if magnet else PLAIN_T
    plate = solid.rounded_rect(TILE, TILE, TILE_R)
    base = solid.extrude(plate, 0.0, t)
    if magnet:
        base = base - solid.extrude(solid.circle(POCKET_D / 2, n=64), -1.0, POCKET_H)
    letter = solid.extrude(tile_letter(ch), t, t + RAISE)
    kind = "magnet" if magnet else "plain"
    name = strokes.slug(ch)
    return Part(stem="tile-%s-%s" % (kind, name), design="D2",
                title="Hebrew letter tile %s (%s), %s" % (name, ch, kind),
                man=base + letter, objects=[("tile", base), ("letter", letter)],
                bridges=[(POCKET_H, POCKET_D)] if magnet else [],
                meta=dict(letter=ch, magnet=magnet, colour_change=t))


def slot_centres():
    pitch = SLOT + (TRAY - 4 * SLOT) / 5
    first = TRAY / 2 - (TRAY - 4 * SLOT) / 5 - SLOT / 2
    # Hebrew order: right to left, top to bottom
    return [(first - c * pitch, first - r * pitch) for r in range(4) for c in range(4)]


def tray(n):
    letters = TRAYS[n]
    body = solid.extrude(solid.rounded_rect(TRAY, TRAY, 4.0), 0.0, TRAY_H)
    cuts = []
    for i, (x, y) in enumerate(slot_centres()):
        cuts.append(solid.extrude(solid.rounded_rect(SLOT, SLOT, SLOT_R, x, y), FLOOR, TRAY_H + 1))
        if i < len(letters):
            cuts.append(solid.extrude(translate(tile_letter(letters[i]), x, y),
                                      FLOOR - ENGRAVE, FLOOR + 0.5))
    body = body - solid.union(cuts)
    return Part(stem="tray-%d-%s-%s" % (n + 1, strokes.slug(letters[0]), strokes.slug(letters[-1])),
                design="D3", title="Alef-bet puzzle tray %d (%s to %s)" % (n + 1, letters[0], letters[-1]),
                man=body, meta=dict(letters="".join(letters)))


def make_tiles():
    return [tile(ch, m) for m in (False, True) for ch in strokes.ORDER]


def make_trays():
    return [tray(0), tray(1)]
