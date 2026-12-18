"""Margin arithmetic on an exempt dealer's basis: no VAT on sales, VAT on the gateway's fee."""
import math


def _fee_rate(cfg: dict) -> float:
    """The share of the price the Stage 2 fees take."""
    fees = cfg["fees"]
    return fees["shopify_gateway_fee"] + fees["gateway_rate"] * (1 + fees["gateway_fee_vat"])


def margin(price_ils: float, landed_usd: float, usd_ils: float, cfg: dict) -> float:
    """The fraction of the price left after the landed cost and the fees."""
    return (price_ils - landed_usd * usd_ils - price_ils * _fee_rate(cfg)) / price_ils


def max_price_ils(landed_usd: float, usd_ils: float, cfg: dict) -> float:
    """The highest price allowed: the configured multiple of the landed cost, in ILS."""
    return cfg["price_multiple_max"] * landed_usd * usd_ils


def planned_price_ils(landed_usd: float, usd_ils: float, cfg: dict) -> float | None:
    """The lowest whole-shekel price ending in 9 with at least the minimum margin, within the
    allowed maximum; None if there is none."""
    kept = 1 - _fee_rate(cfg) - cfg["margin_min"]  # the share of the price left to pay the landed cost
    if kept <= 0:
        return None
    exact = landed_usd * usd_ils / kept
    # Start one step under the rounded-up price and let margin() decide, so float error cannot
    # push the result a step too high or too low.
    price = max(9.0, math.ceil((exact - 9) / 10) * 10 + 9.0 - 10)
    while margin(price, landed_usd, usd_ils, cfg) < cfg["margin_min"]:
        price += 10
    return price if price <= max_price_ils(landed_usd, usd_ils, cfg) else None
