"""Amazon KDP paperback arithmetic (black ink, white paper, Amazon.com, USD).

Every number here comes from a KDP help page and can change. Recompute before each
upload and compare with the price page in the KDP account.

- trim, bleed, margins: kdp.amazon.com/en_US/help/topic/GVBQ3CMEQW3W2VL6
- cover size and spine:  kdp.amazon.com/en_US/help/topic/G201953020
- printing cost:         kdp.amazon.com/en_US/help/topic/G201834340
- royalty:               kdp.amazon.com/en_US/help/topic/G201834330
"""
import math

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


def is_large_trim(width_in, height_in):
    """KDP: large trim is wider than 6.12 in or taller than 9 in."""
    return width_in > 6.12 or height_in > 9.0


def trim_class(width_in, height_in):
    return "large" if is_large_trim(width_in, height_in) else "regular"


def check_page_count(pages, width_in, height_in):
    if pages % 2:
        raise ValueError("page count must be even, got %d" % pages)
    limit = MAX_PAGES.get((float(width_in), float(height_in)))
    if pages < MIN_PAGES or (limit and pages > limit):
        raise ValueError("page count %d outside KDP range for this trim" % pages)


def printing_cost(pages, width_in, height_in):
    """Cost Amazon deducts per printed copy, in USD (not rounded)."""
    kind = trim_class(width_in, height_in)
    if pages <= FLAT_COST_MAX_PAGES:
        return FLAT_COST[kind]
    return FIXED_COST + PER_PAGE_COST[kind] * pages


def royalty_rate(list_price):
    return HIGH_RATE if list_price >= HIGH_RATE_FROM else LOW_RATE


def royalty(list_price, pages, width_in, height_in):
    """(royalty rate x list price) - printing cost, for a sale on Amazon.com."""
    return royalty_rate(list_price) * list_price - printing_cost(pages, width_in, height_in)


def expanded_royalty(list_price, pages, width_in, height_in):
    return EXPANDED_RATE * list_price - printing_cost(pages, width_in, height_in)


def min_list_price(pages, width_in, height_in):
    """Lowest price KDP accepts: printing cost / royalty rate, rounded up to a cent."""
    cost = printing_cost(pages, width_in, height_in)
    return math.ceil(round(cost / LOW_RATE * 100, 6)) / 100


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


def price_report(list_price, pages, width_in, height_in):
    """All the money numbers for one book, rounded for display."""
    cost = printing_cost(pages, width_in, height_in)
    net = royalty(list_price, pages, width_in, height_in)
    return {
        "list_price_usd": list_price,
        "trim_class": trim_class(width_in, height_in),
        "printing_cost_usd": round(cost, 3),
        "royalty_rate": royalty_rate(list_price),
        "royalty_per_copy_usd": round(net, 2),
        "royalty_after_10pct_withholding_usd": round(after_withholding(net, 0.10), 2),
        "royalty_after_30pct_withholding_usd": round(after_withholding(net, 0.30), 2),
        "min_list_price_usd": min_list_price(pages, width_in, height_in),
        "expanded_distribution_royalty_usd": round(
            expanded_royalty(list_price, pages, width_in, height_in), 2
        ),
        "formula": "%.2f x %.2f - %.3f = %.2f"
        % (royalty_rate(list_price), list_price, cost, net),
    }
