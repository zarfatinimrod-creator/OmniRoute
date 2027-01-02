"""Store arithmetic: Lulu spine, cover size, print-cost estimate, price rule and
creator revenue; net per sale on itch.io, Gumroad and Payhip.

Every rule here was read on 2026-12-06 and can change; the sources are in the
README and in OUT/prices.md. Money is computed with Decimal and rounded half up
to the cent, the way a store shows it.
"""
from decimal import ROUND_CEILING, ROUND_HALF_UP, Decimal

CENT = Decimal("0.01")

# Lulu Book Creation Guide (paperback): spine = pages / 444 + 0.06 in, 0.125 in bleed
LULU_SPINE_PAGES_PER_IN = Decimal("444")
LULU_SPINE_BASE_IN = Decimal("0.06")
LULU_BLEED_IN = Decimal("0.125")
LULU_REVENUE_SHARE = Decimal("0.80")   # Bookstore: 80% of (list price - print cost)
LULU_PRICE_FACTOR = Decimal("2")       # list price must be at least twice the print cost

# print cost estimate (UNVERIFIED): fitted to Lulu's published examples
# 6 x 9: 100 pages 4.11, 200 pages 5.54 -> 2.68 + 0.0143 x pages (fits both)
# 8.5 x 11: 100 pages 5.48; per-page rate above 100 pages assumed 0.020
LULU_COST_6X9 = (Decimal("2.68"), Decimal("0.0143"))
LULU_COST_LETTER = (Decimal("5.48"), Decimal("0.020"))

# digital stores
ITCH_PROCESSOR = (Decimal("0.029"), Decimal("0.30"))      # card processing
GUMROAD_FEE = (Decimal("0.10"), Decimal("0.50"))          # 10% + 0.50 per sale
GUMROAD_PROCESSOR = (Decimal("0.029"), Decimal("0.30"))
GUMROAD_DISCOVER = Decimal("0.30")                        # flat 30% incl. processing
PAYHIP_FREE_FEE = Decimal("0.05")                         # before PayPal's own fee


def D(value):
    return value if isinstance(value, Decimal) else Decimal(str(value))


def cents(value):
    return D(value).quantize(CENT, rounding=ROUND_HALF_UP)


def lulu_spine_in(pages):
    """Paperback spine width in inches, unrounded."""
    return D(pages) / LULU_SPINE_PAGES_PER_IN + LULU_SPINE_BASE_IN


def lulu_cover_in(trim_w, trim_h, pages):
    """Full-wrap cover with bleed (back + spine + front), in inches."""
    w = 2 * D(trim_w) + lulu_spine_in(pages) + 2 * LULU_BLEED_IN
    h = D(trim_h) + 2 * LULU_BLEED_IN
    return w, h


def lulu_cost_estimate(trim_w, trim_h, pages):
    """Estimated black-and-white paperback print cost in USD, to the cent."""
    trim = (float(trim_w), float(trim_h))
    if trim == (6.0, 9.0):
        base, rate = LULU_COST_6X9
        return cents(base + rate * D(pages))
    if trim == (8.5, 11.0):
        base, rate = LULU_COST_LETTER
        return cents(base + rate * (D(pages) - 100))
    raise ValueError("no print-cost estimate for trim %r" % (trim,))


def next_99_at_least(value):
    """The smallest price ending in .99 that is >= value."""
    value = D(value)
    whole = value.to_integral_value(rounding=ROUND_CEILING)
    candidate = whole - Decimal("0.01")
    return candidate if candidate >= value else candidate + 1


def lulu_price_ok(list_price, cost):
    return D(list_price) >= LULU_PRICE_FACTOR * D(cost)


def lulu_revenue(list_price, cost):
    """Creator revenue per Bookstore copy: 80% of (list price - print cost)."""
    return cents(LULU_REVENUE_SHARE * (D(list_price) - D(cost)))


def lulu_row(title, trim, pages, list_price):
    cost = lulu_cost_estimate(trim[0], trim[1], pages)
    spine = lulu_spine_in(pages)
    w, h = lulu_cover_in(trim[0], trim[1], pages)
    if not lulu_price_ok(list_price, cost):
        raise ValueError("%s: list price %s is below 2 x the estimated cost %s" % (
            title, list_price, cost))
    return {
        "title": title,
        "trim_in": list(trim),
        "pages": pages,
        "spine_in": float(round(spine, 4)),
        "cover_in": [float(round(w, 4)), float(round(h, 4))],
        "cover_pt": [float(round(w * 72, 2)), float(round(h * 72, 2))],
        "est_print_cost_usd": float(cost),
        "twice_cost_usd": float(cents(2 * cost)),
        "list_price_usd": float(D(list_price)),
        "revenue_usd": float(lulu_revenue(list_price, cost)),
        "revenue_formula": "0.80 x (%s - %s) = %s" % (D(list_price), cost,
                                                       lulu_revenue(list_price, cost)),
    }


def itch_net(price, share=Decimal("0.10")):
    """itch.io, "collected by itch.io": price - itch.io's share - card processing."""
    p = D(price)
    if p == 0:
        return Decimal("0.00")
    return cents(p - D(share) * p - (ITCH_PROCESSOR[0] * p + ITCH_PROCESSOR[1]))


def gumroad_direct_net(price):
    p = D(price)
    if p == 0:
        return Decimal("0.00")
    return cents(p - (GUMROAD_FEE[0] * p + GUMROAD_FEE[1])
                 - (GUMROAD_PROCESSOR[0] * p + GUMROAD_PROCESSOR[1]))


def gumroad_discover_net(price):
    return cents(D(price) * (1 - GUMROAD_DISCOVER))


def payhip_net(price):
    """Payhip Free plan, before PayPal's own fee (not known for this account)."""
    return cents(D(price) * (1 - PAYHIP_FREE_FEE))


def digital_row(name, price):
    return {
        "product": name,
        "price_usd": float(D(price)),
        "itch_usd": float(itch_net(price)),
        "gumroad_direct_usd": float(gumroad_direct_net(price)),
        "gumroad_discover_usd": float(gumroad_discover_net(price)),
        "payhip_usd": float(payhip_net(price)),
    }
