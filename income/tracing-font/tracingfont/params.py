"""Drawing defaults for all three styles (spec section 4.4). Sizes are font units."""

UPM = 1000
SB = 70                 # side bearing on both sides of the stroke points
DOT_R = 18              # small dot radius
DOT_STEP = 72           # target distance between dot centres along a stroke
DOT_MIN_GAP = 48        # a dot closer than this to a placed dot is dropped
CORNER_TURN = 35.0      # a vertex turning more than this (degrees) always gets a dot
PERIOD_R = 24           # the full stop is one dot of this radius
KAPPA = 0.5523          # cubic circle constant (4 segments)
CU2QU_MAX_ERR = 0.5     # TrueType conversion tolerance

START_R = 40            # Dotted Start: start circle radius
START_CLEAR = 12        # gap kept between a start circle and the small dots
START_MERGE = 2 * START_R + 12  # start circles closer than this are one circle

ARROW_SHAFT_LEN = 90
ARROW_SHAFT_W = 14
ARROW_HEAD_LEN = 36
ARROW_HEAD_W = 40
ARROW_OFFSET = 60       # perpendicular offset of the arrow axis from the stroke
ARROW_DIR_LEN = 60      # the arrow follows the direction of the first 60 units
LABEL_H = 100           # stroke number height
LABEL_W = 16            # stroke number line width (round caps)
CLEAR = 12              # arrows and labels keep this far from every other contour
LABEL_GAP = 45          # two stroke numbers keep this far apart
MIN_HOLE_AREA = 50      # snapping the arrow+label union to whole units can leave a sliver hole; drop it

LINE_PAD = 40           # vertical metrics = ink extremes +/- this
SPACE_ADVANCE = 300
X_HEIGHT = 545

STYLES = ["Dotted", "DottedStart", "Arrows"]
STYLE_NAMES = {"Dotted": "Dotted", "DottedStart": "Dotted Start", "Arrows": "Arrows"}
FAMILY = "Alef Bet Steps"
PS_FAMILY = "AlefBetSteps"
VERSION = "1.000"
# head.created / head.modified; SOURCE_DATE_EPOCH overrides (2026-12-06T00:00:00Z)
DEFAULT_EPOCH = 1796515200
