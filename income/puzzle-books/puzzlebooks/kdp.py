"""Amazon KDP arithmetic for print books: paperback and hardcover, black ink,
white paper, every Amazon marketplace KDP prints for.

Every number here comes from a KDP help page or KDP's public cover calculator,
as read on 2026-12-06, and can change. Recompute before each upload and compare
with the price page in the KDP account.

- trim, bleed, margins, hardcover trims: kdp.amazon.com/en_US/help/topic/GVBQ3CMEQW3W2VL6
- paperback cover size and spine:        kdp.amazon.com/en_US/help/topic/G201953020
- hardcover cover (wrap, hinge, safe):   kdp.amazon.com/en_US/help/topic/GDTKFJPNQCBTMRV6
- hardcover cover size:                  kdp.amazon.com/en_US/cover-calculator (the public
                                         calculator; the formula below reproduces it)
- paperback printing cost:               kdp.amazon.com/en_US/help/topic/G201834340
- hardcover printing cost:               kdp.amazon.com/en_US/help/topic/GHT976ZKSKUXBB6H
- paperback royalty:                     kdp.amazon.com/en_US/help/topic/G201834330
- hardcover royalty:                     kdp.amazon.com/en_US/help/topic/G77F3WPD3KQLJTFS
- list price limits:                     kdp.amazon.com/en_US/help/topic/GPGVYM9KWTYLD2GD
- marketplaces per format:               kdp.amazon.com/en_US/help/topic/G201834280

Printing cost tables give a flat cost for short books and a fixed cost plus a cost
per page for longer ones. The pages say "24-110" (paperback) or "75-108"
(hardcover) for the flat cost and "110-..." for the per-page cost; page counts are
even, so the flat cost is used up to 108 pages and the per-page cost from 110.
"""
import math
from decimal import ROUND_CEILING, ROUND_HALF_UP, Decimal

BLEED_IN = 0.125
SPINE_IN_PER_PAGE = 0.002252  # white paper, black ink
SPINE_TEXT_MIN_PAGES = 79
SPINE_TEXT_CLEARANCE_IN = 0.0625
COVER_TEXT_INSET_IN = 0.125
COVER_BORDER_INSET_IN = 0.25
BARCODE_BOX_IN = (2.0, 1.2)

MIN_PAGES = 24
FLAT_COST_MAX_PAGES = 108  # page counts are even; the per-page rate starts at 110
FLAT_COST = {"regular": 2.30, "large": 2.84}
FIXED_COST = 1.00
PER_PAGE_COST = {"regular": 0.012, "large": 0.017}

HIGH_RATE = 0.60
LOW_RATE = 0.50
HIGH_RATE_FROM = 9.99
EXPANDED_RATE = 0.40

MAX_PAGES = {(6.0, 9.0): 828, (8.5, 11.0): 590}

PAPERBACK = "paperback"
HARDCOVER = "hardcover"

# marketplace code: (Amazon site, currency, region of the printing-cost table)
MARKETPLACES = {
    "US": ("Amazon.com", "USD", "US"),
    "UK": ("Amazon.co.uk", "GBP", "UK"),
    "DE": ("Amazon.de", "EUR", "EU"),
    "FR": ("Amazon.fr", "EUR", "EU"),
    "ES": ("Amazon.es", "EUR", "EU"),
    "IT": ("Amazon.it", "EUR", "EU"),
    "NL": ("Amazon.nl", "EUR", "EU"),
    "IE": ("Amazon.ie", "EUR", "EU"),
    "BE": ("Amazon.com.be", "EUR", "EU"),
    "PL": ("Amazon.pl", "PLN", "PL"),
    "SE": ("Amazon.se", "SEK", "SE"),
    "JP": ("Amazon.co.jp", "JPY", "JP"),
    "CA": ("Amazon.ca", "CAD", "CA"),
    "AU": ("Amazon.com.au", "AUD", "AU"),
}
# where each format can be bought. Amazon.ca sells the hardcover only through
# Amazon.com ("isn't a primary marketplace for hardcover books"), so it has no row.
MARKETS = {
    PAPERBACK: ("US", "UK", "DE", "FR", "ES", "IT", "NL", "IE", "BE", "PL", "SE", "JP", "CA", "AU"),
    HARDCOVER: ("US", "UK", "DE", "FR", "ES", "IT", "NL", "IE", "BE", "PL", "SE"),
}

# region: (flat regular, flat large, fixed, per page regular, per page large), in the
# region's currency, black ink
COST = {
    PAPERBACK: {
        "US": ("2.30", "2.84", "1.00", "0.012", "0.017"),
        "CA": ("2.99", "3.53", "1.26", "0.016", "0.021"),
        "UK": ("1.93", "2.15", "0.85", "0.010", "0.012"),
        "EU": ("2.05", "2.48", "0.75", "0.012", "0.016"),
        "PL": ("9.58", "11.61", "3.51", "0.056", "0.075"),
        "SE": ("22.84", "27.67", "8.37", "0.134", "0.179"),
        "AU": ("4.74", "5.28", "2.42", "0.022", "0.027"),
        "JP": ("422", "530", "206", "2", "3"),
    },
    HARDCOVER: {
        "US": ("6.80", "7.49", "5.65", "0.012", "0.017"),
        "UK": ("5.23", "5.45", "4.15", "0.010", "0.012"),
        "EU": ("5.95", "6.35", "4.65", "0.012", "0.016"),
        "PL": ("27.85", "29.87", "20.34", "0.056", "0.075"),
        "SE": ("66.38", "71.21", "48.49", "0.134", "0.179"),
    },
}
# currency: (50% at or below, 60% at or above). Prices between the two have no
# stated rate (PLN 39-40, SEK 109-110, JPY 999-1000) and are refused.
THRESHOLDS = {
    "USD": (9.98, 9.99), "EUR": (9.98, 9.99), "GBP": (7.98, 7.99), "CAD": (13.98, 13.99),
    "AUD": (13.98, 13.99), "JPY": (999, 1000), "PLN": (39, 40), "SEK": (109, 110),
}
HARDCOVER_THRESHOLDS = {"SEK": (98, 99)}  # the only currency where the formats differ
MAX_LIST_PRICE = {"USD": 250, "CAD": 350, "EUR": 250, "GBP": 250, "AUD": 350, "JPY": 30000,
                  "PLN": 1200, "SEK": 2500}

# hardcover (KDP prints "case laminate"): trims, page range, cover parts in inches
HC_TRIMS = ((5.5, 8.5), (6.0, 9.0), (6.14, 9.21), (7.0, 10.0), (8.25, 11.0))
HC_MIN_PAGES = 76   # the help page says 75; page counts are even and the calculator starts at 76
HC_MAX_PAGES = 550
HC_WRAP_IN = 15 / 25.4               # 0.5906: board edge to the edge of the file
HC_BOARD_EXTRA_IN = (5 / 25.4, 6 / 25.4)  # board = trim + 5 mm wide, + 6 mm tall
HC_HINGE_IN = 10 / 25.4              # 0.3937 between the spine and the safe area
HC_SPINE_BOARD_IN = 4.8 / 25.4       # what the spine board adds to the paper
HC_SPINE_PER_PAGE = {"white": 0.002252, "cream": 0.0025}
HC_SPINE_MARGIN_IN = 0.0625          # calculator: spine safe = spine - 2 x 0.062
HC_TEXT_INSET_IN = 0.635             # "0.635 in (16 mm) from the edge of the book"
HC_FOLD_CLEAR_IN = 0.55              # hinge 0.394 + 0.125 margin + slack, from each spine fold
HC_SPINE_END_IN = 0.25               # spine text keeps this far from the board ends
HC_BARCODE_FROM_BOTTOM_IN = 0.76
HC_BARCODE_FROM_HINGE_IN = 0.25
HC_BARCODE_ZONE_W_IN = 2.5           # 0.25 + 2.0 box + 0.25


def is_large_trim(width_in, height_in):
    """KDP: large trim is wider than 6.12 in or taller than 9 in."""
    return width_in > 6.12 or height_in > 9.0


def trim_class(width_in, height_in):
    return "large" if is_large_trim(width_in, height_in) else "regular"


def market(code):
    """(site, currency, cost region) of a marketplace code such as "US" or "DE"."""
    if code not in MARKETPLACES:
        raise ValueError("unknown marketplace %r" % code)
    return MARKETPLACES[code]


def check_page_count(pages, width_in, height_in, binding=PAPERBACK):
    if pages % 2:
        raise ValueError("page count must be even, got %d" % pages)
    if binding == HARDCOVER:
        if (float(width_in), float(height_in)) not in HC_TRIMS:
            raise ValueError("%g x %g in is not a hardcover trim" % (width_in, height_in))
        if not HC_MIN_PAGES <= pages <= HC_MAX_PAGES:
            raise ValueError("page count %d outside KDP's hardcover range" % pages)
        return
    limit = MAX_PAGES.get((float(width_in), float(height_in)))
    if pages < MIN_PAGES or (limit and pages > limit):
        raise ValueError("page count %d outside KDP range for this trim" % pages)


def _cost_row(binding, marketplace):
    region = market(marketplace)[2]
    table = COST[binding]
    if region not in table:
        raise ValueError("KDP prints no %s for %s" % (binding, market(marketplace)[0]))
    return table[region]


def printing_cost(pages, width_in, height_in, binding=PAPERBACK, marketplace="US"):
    """Cost Amazon deducts per printed copy, in the marketplace's currency (not rounded)."""
    flat_regular, flat_large, fixed, page_regular, page_large = _cost_row(binding, marketplace)
    large = is_large_trim(width_in, height_in)
    if pages <= FLAT_COST_MAX_PAGES:
        return float(flat_large if large else flat_regular)
    return float(fixed) + float(page_large if large else page_regular) * pages


def _exact_cost(pages, width_in, height_in, binding, marketplace):
    flat_regular, flat_large, fixed, page_regular, page_large = _cost_row(binding, marketplace)
    large = is_large_trim(width_in, height_in)
    if pages <= FLAT_COST_MAX_PAGES:
        return Decimal(flat_large if large else flat_regular)
    return Decimal(fixed) + Decimal(page_large if large else page_regular) * pages


def thresholds(binding=PAPERBACK, marketplace="US"):
    currency = market(marketplace)[1]
    if binding == HARDCOVER and currency in HARDCOVER_THRESHOLDS:
        return HARDCOVER_THRESHOLDS[currency]
    return THRESHOLDS[currency]


def royalty_rate(list_price, binding=PAPERBACK, marketplace="US"):
    """60% at or above the marketplace's threshold, 50% at or below the price under it.
    A price between the two (KDP states no rate there) raises ValueError."""
    low, high = thresholds(binding, marketplace)
    if list_price >= high:
        return HIGH_RATE
    if list_price <= low:
        return LOW_RATE
    raise ValueError("%s %s lies between %s and %s, where KDP states no royalty rate" % (
        list_price, market(marketplace)[1], low, high))


def royalty(list_price, pages, width_in, height_in, binding=PAPERBACK, marketplace="US"):
    """(royalty rate x list price) - printing cost, for one sale in that marketplace."""
    return (royalty_rate(list_price, binding, marketplace) * list_price
            - printing_cost(pages, width_in, height_in, binding, marketplace))


def expanded_royalty(list_price, pages, width_in, height_in):
    return EXPANDED_RATE * list_price - printing_cost(pages, width_in, height_in)


def _ceil(value, currency):
    step = Decimal("1") if currency == "JPY" else Decimal("0.01")
    return (Decimal(str(round(value, 9))) / step).to_integral_value(ROUND_CEILING) * step


def _minimum(cost, currency, binding):
    """KDP's lowest list price for a printing cost: cost / 50% if that stays at or
    below the 50% ceiling, otherwise the larger of the 60% floor and cost / 60%."""
    if binding == HARDCOVER and currency in HARDCOVER_THRESHOLDS:
        low, high = HARDCOVER_THRESHOLDS[currency]
    else:
        low, high = THRESHOLDS[currency]
    half = _ceil(float(cost) / LOW_RATE, currency)
    if half <= Decimal(str(low)):
        return float(half)
    return float(max(Decimal(str(high)), _ceil(float(cost) / HIGH_RATE, currency)))


def min_list_price(pages, width_in, height_in, binding=PAPERBACK, marketplace="US"):
    """Lowest price KDP accepts in that marketplace, rounded up to the cent (yen)."""
    cost = printing_cost(pages, width_in, height_in, binding, marketplace)
    return _minimum(cost, market(marketplace)[1], binding)


def after_withholding(amount, rate=0.10):
    """US tax withheld on US sales: 10% with the Israel treaty claim, 30% without."""
    return amount * (1 - rate)


def spine_width(pages):
    return pages * SPINE_IN_PER_PAGE


def spine_text_allowed(pages):
    return pages >= SPINE_TEXT_MIN_PAGES


def cover_size(width_in, height_in, pages):
    """Full-wrap cover (back + spine + front) with bleed, in inches."""
    return (2 * BLEED_IN + 2 * width_in + spine_width(pages), 2 * BLEED_IN + height_in)


def min_gutter(pages):
    """Smallest inside margin KDP accepts for the page count, in inches."""
    if pages <= 150:
        return 0.375
    if pages <= 300:
        return 0.5
    if pages <= 500:
        return 0.625
    if pages <= 700:
        return 0.75
    return 0.875


# ------------------------------------------------------------------ hardcover cover


def hc_spine_width(pages, paper="white"):
    """Spine of a case-laminate hardcover, in inches: the paper plus the spine board.
    Reproduces every sample of KDP's calculator to its three decimals."""
    return pages * HC_SPINE_PER_PAGE[paper] + HC_SPINE_BOARD_IN


def hc_cover_geometry(width_in, height_in, pages, paper="white"):
    """Everything about a hardcover cover file, in inches from its bottom-left corner.

    The file is wrap + back board + spine + front board + wrap wide and wrap + board
    + wrap tall. Text and important art keep HC_TEXT_INSET_IN inside every board edge
    (the strictest reading of KDP's "0.635 in from the edge of the book") and
    HC_FOLD_CLEAR_IN from each spine fold, where the hinge is. The barcode zones are
    kept free of text and art: the lower right of the back board, where KDP prints
    its barcode, and its mirror at the lower outer corner."""
    wrap = HC_WRAP_IN
    board_w = width_in + HC_BOARD_EXTRA_IN[0]
    board_h = height_in + HC_BOARD_EXTRA_IN[1]
    spine = hc_spine_width(pages, paper)
    width = 2 * wrap + 2 * board_w + spine
    height = 2 * wrap + board_h
    back_x0, back_x1 = wrap, wrap + board_w
    spine_x0, spine_x1 = back_x1, back_x1 + spine
    front_x0, front_x1 = spine_x1, spine_x1 + board_w
    y0, y1 = wrap, wrap + board_h
    inset, clear = HC_TEXT_INSET_IN, HC_FOLD_CLEAR_IN
    zone_top = wrap + HC_BARCODE_FROM_BOTTOM_IN + BARCODE_BOX_IN[1] + 0.25
    hinge_line = spine_x0 - HC_HINGE_IN
    return {
        "trim": (width_in, height_in), "pages": pages, "paper": paper,
        "wrap": wrap, "board_w": board_w, "board_h": board_h, "hinge": HC_HINGE_IN,
        "spine": spine, "spine_margin": HC_SPINE_MARGIN_IN,
        "spine_safe": spine - 2 * HC_SPINE_MARGIN_IN,
        "width": width, "height": height,
        "back_x0": back_x0, "back_x1": back_x1, "spine_x0": spine_x0, "spine_x1": spine_x1,
        "front_x0": front_x0, "front_x1": front_x1, "board_y0": y0, "board_y1": y1,
        "back_safe": (back_x0 + inset, y0 + inset, spine_x0 - clear, y1 - inset),
        "front_safe": (spine_x1 + clear, y0 + inset, front_x1 - inset, y1 - inset),
        "spine_text_box": (spine_x0 + HC_SPINE_MARGIN_IN + 0.01, y0 + HC_SPINE_END_IN,
                           spine_x1 - HC_SPINE_MARGIN_IN - 0.01, y1 - HC_SPINE_END_IN),
        "barcode_zones": [
            (hinge_line - HC_BARCODE_ZONE_W_IN, 0.0, hinge_line, zone_top),
            (back_x0 + HC_HINGE_IN, 0.0, back_x0 + HC_HINGE_IN + HC_BARCODE_ZONE_W_IN, zone_top),
        ],
    }


# ------------------------------------------------------------------ price reports


def price_report(list_price, pages, width_in, height_in, binding=PAPERBACK):
    """All the money numbers for one book on Amazon.com, rounded for display."""
    cost = printing_cost(pages, width_in, height_in, binding)
    net = royalty(list_price, pages, width_in, height_in, binding)
    report = {
        "list_price_usd": list_price,
        "trim_class": trim_class(width_in, height_in),
        "printing_cost_usd": round(cost, 3),
        "royalty_rate": royalty_rate(list_price, binding),
        "royalty_per_copy_usd": round(net, 2),
        "royalty_after_10pct_withholding_usd": round(after_withholding(net, 0.10), 2),
        "royalty_after_30pct_withholding_usd": round(after_withholding(net, 0.30), 2),
        "min_list_price_usd": min_list_price(pages, width_in, height_in, binding),
        "expanded_distribution_royalty_usd": round(
            expanded_royalty(list_price, pages, width_in, height_in), 2
        ),
        "formula": "%.2f x %.2f - %.3f = %.2f"
        % (royalty_rate(list_price, binding), list_price, cost, net),
    }
    if binding == HARDCOVER:
        report["expanded_distribution_royalty_usd"] = None  # not offered for hardcover
    return report


def list_price_for(book, binding, marketplace):
    """The list price the book definition sets for a marketplace ("EU" covers the
    euro marketplaces)."""
    prices = book["list_prices"][binding]
    region = market(marketplace)[2]
    key = marketplace if marketplace in prices else ("EU" if region == "EU" else marketplace)
    if key not in prices:
        raise ValueError("%s: no %s list price for %s" % (book.get("title"), binding, marketplace))
    return prices[key]


def price_row(list_price, pages, width_in, height_in, binding, marketplace):
    """One marketplace: printing cost, minimum, list price, rate and royalty, exact to
    the cent (yen); the arithmetic is done in decimals so it rounds like a person."""
    site, currency, region = market(marketplace)
    cost = _exact_cost(pages, width_in, height_in, binding, marketplace)
    rate = royalty_rate(list_price, binding, marketplace)
    step = Decimal("1") if currency == "JPY" else Decimal("0.01")
    net = (Decimal(str(rate)) * Decimal(str(list_price)) - cost).quantize(step, ROUND_HALF_UP)
    low, high = thresholds(binding, marketplace)
    return {
        "marketplace": marketplace, "site": site, "currency": currency, "binding": binding,
        "pages": pages, "trim_in": [width_in, height_in],
        "trim_class": trim_class(width_in, height_in),
        "printing_cost": float(cost), "min_list_price": _minimum(cost, currency, binding),
        "list_price": list_price, "royalty_rate": rate, "royalty": float(net),
        "rate_60_from": high, "rate_50_up_to": low, "max_list_price": MAX_LIST_PRICE[currency],
        "formula": "%g x %s - %s = %s" % (rate, list_price, format(cost.normalize(), "f"), net),
    }


def price_table(book, pages, binding):
    """Every marketplace where KDP sells this format of the book, one row each."""
    width_in, height_in = book["hardcover"]["trim_in"] if binding == HARDCOVER else book["trim_in"]
    return [price_row(list_price_for(book, binding, code), pages, width_in, height_in, binding,
                      code) for code in MARKETS[binding]]


def price_problems(rows):
    """Reasons a price table breaks KDP's rules or our own; empty when it is sound."""
    faults = []
    for row in rows:
        name = "%s %s %s" % (row["binding"], row["marketplace"], row["list_price"])
        try:
            rate = royalty_rate(row["list_price"], row["binding"], row["marketplace"])
        except ValueError as error:
            faults.append(str(error))
            continue
        if row["list_price"] < row["min_list_price"]:
            faults.append("%s: below the minimum %s" % (name, row["min_list_price"]))
        if row["list_price"] > row["max_list_price"]:
            faults.append("%s: above the maximum %s" % (name, row["max_list_price"]))
        if rate != HIGH_RATE:
            faults.append("%s: below the 60%% threshold" % name)
        if row["royalty"] <= 0:
            faults.append("%s: royalty is not positive" % name)
        if math.isnan(row["royalty"]):
            faults.append("%s: royalty is not a number" % name)
    return faults
