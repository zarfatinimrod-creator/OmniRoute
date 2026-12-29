"""A second earnings calendar, log only (backlog 100): Yahoo Finance's per-day earnings calendar page.

Why. The stock book's only calendar is Nasdaq's public API (data.earnings_on). Since 2026-12-17 api.nasdaq.com takes
the connection from this container and never answers, so cycle._earnings_blackout fails closed ("*") and blocks every
new stock entry. This module reads a second calendar beside it and only writes down what that calendar would have
said, one line per decision date in state/earnings_alt.jsonl (shadow_log). Nothing here changes a decision, a size or
a stop: the blackout the cycle acts on is still Nasdaq's alone. Letting this calendar into the decision is a rule
change (rule 4) that waits for a forward record of this log (basic law 2, item 3: log only first).

Source, as verified from this container on 2026-12-29 17:35-17:55 UTC:
https://finance.yahoo.com/calendar/earnings?day=YYYY-MM-DD&offset=N&size=100 answers HTTP 200 (about 1.4 MB of HTML)
with no crumb and no cookie. The rows are in an embedded JSON block, <script type="application/json"
data-sveltekit-fetched data-url=".../v1/finance/visualization...">: json.loads(script text) -> json.loads(its "body")
-> finance.result[0].documents[0], with "columns" ({id, label, type}) and "rows" (lists aligned to the columns). The
columns read here are ticker, startdatetime (UTC ISO), startdatetimetype (BMO / AMC / TAS / TNS) and dateisestimate.
Rows are sorted by intraday market cap, largest first, at most 100 a page; offset=100 pages further (verified). A day
is a New York day: the page's own criteria run from 00:00 to 24:00 New York. The page carries a second visualization
block, the number of reports per New York day of the served day's Sunday-Saturday week (column spearningscount).

Limits, each seen on 2026-12-29:
- A day is never read from a page served for another day. The page asked for Sunday 2027-01-31 (0 reports in the
  count block of the 2027-02-04 page) came back with HTTP 200 and the rows of 2026-12-29, the day it was asked on, and
  its criteria named 2026-12-29. Such a day is {} only when a count block of the same read (any page Yahoo served for
  a window day) lists it with 0 reports, Yahoo's own count; otherwise it is None.
- The confirmed / estimate flag is not reliable: it marked CSCO's date confirmed with no Cisco notice, and gave DE
  Feb 11 where other sources had Feb 18. It is logged as Yahoo gives it, never trusted.
- A day counts as read only when it is read whole: the rows read reach Yahoo's count of the day (total), or, with no
  count given, a page at the asked size comes back short. A page asked with no size came back cut at 25 rows
  (criteriaMeta.size 25, total 161), so a page served at another size, a short page below the count and a day still
  full at the last of max_pages are each None (alt_why "size", "short", "max_pages"), never the part read.
- Paging a list sorted by live market cap can repeat or skip a row at a page edge (around the 100th largest reporter
  of the day, far below the universe's names). The first sighting is kept; alt_total (Yahoo's count) shows a gap.
- Terms: Yahoo's terms of service, section 2(d), restrict automated collection. This is the same posture as the bot's
  existing Yahoo price calls (data.py): a few page reads per decision date for a paper-trading log, a generic browser
  User-Agent, nothing personal in the request. Licence posture, cost (none), delay and error rate are what the log
  measures before this source may move money.
"""

from __future__ import annotations

import html
import json
import re
import time
from datetime import datetime
from zoneinfo import ZoneInfo

import requests

from . import journal

NY = ZoneInfo("America/New_York")
LOG = "earnings_alt.jsonl"
HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
                         "Chrome/131.0.0.0 Safari/537.36",
           "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
           "Accept-Language": "en-US,en;q=0.9"}
NEEDED = ("ticker", "startdatetime", "startdatetimetype", "dateisestimate")
_SCRIPT = re.compile(r"<script\b([^>]*)>(.*?)</script>", re.S)
_DATA_URL = re.compile(r'\bdata-url="([^"]*)"')
_PAGE_ERRORS = (requests.RequestException, ValueError, KeyError, TypeError, AttributeError, IndexError)


class _Unread(Exception):
    """This page is not the asked day's calendar; args[0] says why (it goes into the log)."""


def _http_get(url: str, params: dict, timeout: float):
    """The one network call of this module (tests replace it)."""
    return requests.get(url, params=params, headers=HEADERS, timeout=timeout)


def _blocks(text: str) -> list[dict]:
    """Every embedded visualization block of a page that parses: its fetch status, finance.error, result[0], the
    column ids and the rows of documents[0]. A block that does not parse is left out (it cannot be the calendar)."""
    out = []
    for m in _SCRIPT.finditer(text):
        attrs = m.group(1)
        url = _DATA_URL.search(attrs)
        if "data-sveltekit-fetched" not in attrs or not url or "/v1/finance/visualization" not in html.unescape(url.group(1)):
            continue
        try:
            outer = json.loads(m.group(2))
            fin = json.loads(outer["body"])["finance"]
            res = fin["result"][0]
            doc = res["documents"][0]
            out.append({"status": outer.get("status"), "error": fin.get("error"), "res": res,
                        "cols": [c["id"] for c in doc["columns"]], "rows": doc["rows"]})
        except (ValueError, KeyError, IndexError, TypeError):
            continue
    return out


def _counts(blocks: list[dict]) -> dict[str, int]:
    """{New York day: reports} from the page's per-day count block (the served day's week). {} when there is none."""
    out: dict[str, int] = {}
    for b in blocks:
        if b["status"] != 200 or b["error"] or "spearningscount" not in b["cols"] or "startdatetime" not in b["cols"]:
            continue
        i, j = b["cols"].index("startdatetime"), b["cols"].index("spearningscount")
        for r in b["rows"]:
            if isinstance(r, list) and len(r) > max(i, j) and isinstance(r[i], str) and type(r[j]) is int:
                out[r[i][:10]] = r[j]
    return out


def _served_day(res: dict) -> str | None:
    """The New York day the page's own criteria start at (startdatetime GTE), or None when it names none."""
    for c in (res.get("criteriaMeta") or {}).get("criteria") or []:
        if isinstance(c, dict) and c.get("field") == "startdatetime" and "GTE" in (c.get("operators") or []):
            v = (c.get("values") or [None])[0]
            return v[:10] if isinstance(v, str) else None
    return None


def _ny_day(stamp) -> str:
    t = datetime.fromisoformat(str(stamp).replace("Z", "+00:00"))
    if t.tzinfo is None:
        raise ValueError("a start time with no zone")
    return t.astimezone(NY).date().isoformat()


def _fetch_day(day: str, cfg: dict) -> tuple[dict | None, dict]:
    """(calendar or None, about) for one New York day. about: total (Yahoo's count of the day, or None), counts (the
    first page's per-day count block), why (None, or why the day was not read), from ("rows" when read).
    A day is read whole only when the rows read reach Yahoo's count, or (no count given) a page at the asked size
    comes back short. A short page below the count is "short", a page cut at another size "size", and full pages to
    the end of max_pages "max_pages": None each time, never the part that was read."""
    a = cfg["earnings_alt"]
    size, pages, timeout = int(a["page_size"]), int(a["max_pages"]), float(a["timeout_s"])
    about: dict = {"total": None, "counts": {}, "why": None, "from": None}
    out: dict[str, dict] = {}
    seen = 0
    try:
        for k in range(pages):
            r = _http_get(a["url"], {"day": day, "offset": k * size, "size": size}, timeout)
            if r.status_code != 200:
                raise _Unread(f"http_{r.status_code}")
            blocks = _blocks(r.text)
            if k == 0:
                about["counts"] = _counts(blocks)
            lists = [b for b in blocks if "ticker" in b["cols"]]
            if len(lists) != 1:
                raise _Unread("no_block" if not lists else "blocks")
            b = lists[0]
            if b["status"] != 200 or b["error"] or any(c not in b["cols"] for c in NEEDED):
                raise _Unread("block")
            meta = b["res"].get("criteriaMeta") or {}
            if "offset" in meta and meta["offset"] != k * size:
                raise _Unread("offset")
            served = _served_day(b["res"])
            if served != day:  # a page for another day (or one that names none) is never this day's calendar
                raise _Unread("other_day" if served else "no_day")
            total = b["res"].get("total")
            if k == 0:
                about["total"] = total if type(total) is int else None
            if meta.get("size") != size:  # a page cut at another size (Yahoo's default is 25) ends early: not the day
                raise _Unread("size")
            for raw in b["rows"]:
                if not isinstance(raw, list):
                    raise _Unread("shape")
                x = dict(zip(b["cols"], raw))
                sym = x.get("ticker")
                if not isinstance(sym, str) or not sym:
                    continue
                if _ny_day(x["startdatetime"]) != day:
                    raise _Unread("row_day")
                out.setdefault(sym.replace(".", "-"), {"time": x.get("startdatetimetype") or "",
                                                       "estimate": bool(x.get("dateisestimate")),
                                                       "start": x["startdatetime"]})
            seen += len(b["rows"])
            if about["total"] is not None and seen >= about["total"]:
                break  # every row of Yahoo's own count is read
            if len(b["rows"]) < size:
                if about["total"] is not None:
                    raise _Unread("short")  # the list ended before Yahoo's own count of the day
                break  # no count given: a short page at the asked size is the end of the list
        else:
            raise _Unread("max_pages")  # still full pages when the page budget ran out: part of the day only
    except _Unread as e:
        about["why"] = e.args[0]
        return None, about
    except _PAGE_ERRORS as e:
        about["why"] = type(e).__name__
        return None, about
    about["from"] = "rows"
    return out, about


def _read_days(days: list[str], cfg: dict) -> tuple[dict, dict]:
    """Every day's calendar and about. A day served as another day's page is {} only when a count block of this read
    lists it, and every one that lists it says 0."""
    cals, about = {}, {}
    for d in days:
        cals[d], about[d] = _fetch_day(d, cfg)
    said: dict[str, set] = {}
    for d in days:
        for k, n in about[d]["counts"].items():
            said.setdefault(k, set()).add(n)
    for d in days:
        if cals[d] is None and about[d]["why"] == "other_day" and said.get(d) == {0}:
            cals[d] = {}
            about[d].update(why=None)
            about[d]["from"] = "count"
    return cals, about


def yahoo_earnings_on(day: str, cfg: dict) -> dict[str, dict] | None:
    """{SYMBOL: {"time": BMO/AMC/TAS/TNS or "", "estimate": bool, "start": UTC ISO}} for one New York day, "." in a
    symbol read as "-" (as data.earnings_on). None when the day could not be read whole: a reply that is not 200 (429
    too), a timeout or other request error, a page without the block, a JSON or shape surprise, a page for another day,
    a later page that fails, fewer rows than Yahoo's own count of the day, a page cut at another size than the one
    asked, or a day still full at the last of max_pages. {} only for a page of that day with no rows and a count of 0
    (or none given), or a day Yahoo's own count gives 0."""
    return _read_days([day], cfg)[0][day]


def _first_hits(by_day: dict, days: list[str], universe: set, fmt) -> dict[str, dict]:
    """Universe symbols a source puts on these days, each with its first day (the blackout's setdefault), by symbol."""
    hits: dict[str, dict] = {}
    for d in days:
        for s, v in sorted((by_day.get(d) or {}).items()):
            if s in universe and s not in hits:
                hits[s] = {"day": d, **fmt(v)}
    return dict(sorted(hits.items()))


def _record(ds, window, nasdaq, alt, about, universe, seconds) -> dict:
    u = set(universe)
    as_nasdaq = lambda v: {"time": v}  # noqa: E731 - Nasdaq's own time words
    as_alt = lambda v: {"time": v["time"], "estimate": v["estimate"]}  # noqa: E731
    days = {d: {"nasdaq": None if nasdaq.get(d) is None else "ok",
                "nasdaq_rows": None if nasdaq.get(d) is None else len(nasdaq[d]),
                "alt": None if alt[d] is None else "ok", "alt_rows": None if alt[d] is None else len(alt[d]),
                "alt_total": about[d]["total"], "alt_from": about[d]["from"], "alt_why": about[d]["why"]} for d in window}
    both_days = [d for d in window if nasdaq.get(d) is not None and alt[d] is not None]
    n_both, a_both = _first_hits(nasdaq, both_days, u, as_nasdaq), _first_hits(alt, both_days, u, as_alt)
    unknown = [d for d in window if nasdaq.get(d) is None]
    return {
        "ds": ds, "logged_at": journal.now_utc(), "mode": "log", "source": "yahoo_calendar_page", "days": days,
        "nasdaq_hits": _first_hits(nasdaq, window, u, as_nasdaq), "alt_hits": _first_hits(alt, window, u, as_alt),
        "both_days": both_days, "both": sorted(set(n_both) & set(a_both)),
        "only_nasdaq": sorted(set(n_both) - set(a_both)), "only_alt": sorted(set(a_both) - set(n_both)),
        "day_differs": {s: {"nasdaq": n_both[s]["day"], "alt": a_both[s]["day"]}
                        for s in sorted(set(n_both) & set(a_both)) if n_both[s]["day"] != a_both[s]["day"]},
        "nasdaq_unknown": unknown,
        "alt_covers_unknown": all(alt[d] is not None for d in unknown) if unknown else None,
        "alt_would_blackout": {s: f"{h['day']} {h['time']}" for s, h in _first_hits(alt, unknown, u, as_alt).items()},
        "alt_seconds": seconds,
    }


def shadow_log(ds: str, window_days: list[str], nasdaq_by_day: dict[str, dict | None], universe: list[str],
               cfg: dict) -> dict | None:
    """Log mode: read the second calendar for every window day and append ONE line for decision date ds to
    state/earnings_alt.jsonl (none if the file has one for ds already: nothing is fetched then). Returns the record,
    or None when skipped or failed. Never raises, never changes its inputs, never changes a decision.

    Per day: nasdaq / alt "ok" or null, their row counts, Yahoo's count (alt_total), how the alt day was read
    (alt_from "rows" | "count") or why not (alt_why). Universe symbols each source puts in the window (nasdaq_hits,
    alt_hits with the estimate flag). On the days both answered: both, only_nasdaq, only_alt and day_differs. For the
    days Nasdaq could not read (nasdaq_unknown): alt_covers_unknown (alt read every one of them; null when there was
    none) and alt_would_blackout ({symbol: "day time"} for the universe symbols alt puts on them)."""
    try:
        if any(isinstance(r, dict) and r.get("ds") == ds for r in journal.read(LOG)):
            return None
        t0 = time.monotonic()
        alt, about = _read_days(list(window_days), cfg)
        rec = _record(ds, list(window_days), nasdaq_by_day, alt, about, universe, round(time.monotonic() - t0, 1))
        journal.append(LOG, rec)
        return rec
    except Exception as e:  # noqa: BLE001 - a measurement: no failure of it may reach the decision
        print(f"[earnings_alt] {type(e).__name__}")
        return None
