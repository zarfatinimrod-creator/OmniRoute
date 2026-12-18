"""The dollar rate for shekel prices: the Bank of Israel's representative USD/ILS rate.

Asked for once a day and kept in `.cache/fx.json`. When the bank cannot be read, the last rate kept
is used and says so (`stale`); with none kept, Unreadable.
"""
import http.client
import json
import os
import urllib.request
from datetime import date

from shopbot.config import ROOT, load_config
from shopbot.sources.aliexpress import Unreadable

RATE_URL = "https://boi.org.il/PublicApi/GetExchangeRate?key=USD"
CACHE_PATH = ROOT / ".cache" / "fx.json"  # {"day": the day the rate was read, "rate": shekels per dollar}

_urlopen = urllib.request.urlopen  # replaced in tests, so none reaches the network


class Rate(float):
    """Shekels per dollar. `day` is the day the rate was read from the bank (ISO); `stale` is True
    when that is not today, because the bank could not be read today."""

    stale: bool
    day: str

    def __new__(cls, value: float, day: str, stale: bool):
        rate = super().__new__(cls, value)
        rate.day, rate.stale = day, stale
        return rate


def fetch_url(url: str) -> str:
    """The text of the Bank of Israel's rate reply. Any other URL is refused with ValueError before
    anything is sent; raises Unreadable when the bank does not answer."""
    if url != RATE_URL:
        raise ValueError("refused: only the Bank of Israel's dollar rate is read")
    request = urllib.request.Request(url, headers={"Accept": "application/json", "User-Agent": "shop-bot"})
    try:
        with _urlopen(request, timeout=load_config()["fetch_timeout_seconds"]) as response:
            return response.read().decode("utf-8", errors="replace")
    except (OSError, http.client.HTTPException) as error:  # URLError, HTTPError, timeouts; a cut-off answer
        raise Unreadable(f"the Bank of Israel did not answer: {type(error).__name__}") from None


def _number(value) -> float | None:
    """The value as a positive number; None for anything else (a bool, a string, zero)."""
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not 0 < value < float("inf"):
        return None
    return float(value)


def _parse_rate(text: str) -> float:
    """Shekels per one dollar from the bank's reply; Unreadable when it is not a dollar rate."""
    try:
        reply = json.loads(text)
    except ValueError:
        raise Unreadable("the Bank of Israel's answer is not JSON") from None
    if not isinstance(reply, dict) or reply.get("key") != "USD":
        raise Unreadable("the Bank of Israel's answer is not the dollar rate")
    rate, unit = _number(reply.get("currentExchangeRate")), _number(reply.get("unit"))
    if rate is None or unit is None:
        raise Unreadable("the Bank of Israel's answer holds no rate")
    return rate / unit


def _cached() -> Rate | None:
    """The last rate kept, marked stale; None when none is kept or the file does not read."""
    try:
        kept = json.loads(CACHE_PATH.read_text(encoding="utf-8"))
        day, rate = kept["day"], _number(kept["rate"])
        date.fromisoformat(day)
    except (OSError, ValueError, KeyError, TypeError):
        return None
    return None if rate is None else Rate(rate, day, stale=True)


def usd_ils(today: date, fetch=fetch_url) -> float:
    """Shekels per dollar today, as a Rate. Asks the bank once a day; on a day it cannot be read,
    the last rate kept comes back with `stale` True. Raises Unreadable when there is none."""
    kept = _cached()
    if kept is not None and kept.day == today.isoformat():
        return Rate(kept, kept.day, stale=False)
    try:
        rate = Rate(_parse_rate(fetch(RATE_URL)), today.isoformat(), stale=False)
    except Unreadable:
        if kept is None:
            raise
        return kept
    CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
    tmp = CACHE_PATH.with_name(CACHE_PATH.name + ".tmp")
    tmp.write_text(json.dumps({"day": rate.day, "rate": float(rate)}) + "\n", encoding="utf-8")
    os.replace(tmp, CACHE_PATH)
    return rate
