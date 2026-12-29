"""Backlog 100: a second earnings calendar (Yahoo's per-day calendar page), log only.

Since 2026-12-17 api.nasdaq.com does not answer from the container, so cycle._earnings_blackout fails closed ("*") and
every new stock entry is blocked. earnings_alt reads a second calendar beside Nasdaq and only writes down what it would
have said (state/earnings_alt.jsonl). These tests pin the reader (no network: the HTTP layer is replaced) and that the
log never changes what the blackout returns or caches.
"""

import copy
import json
import shutil
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import requests

import test_cycle
from aitrader import cycle, data, earnings_alt, journal
from test_core import CFG

FIX = Path(__file__).resolve().parent / "fixtures" / "earnings_alt"
COLUMNS = [("ticker", "Symbol", "STRING"), ("companyshortname", "Company Name", "STRING"),
           ("eventname", "Event Name", "STRING"), ("startdatetime", "Event Start Date", "DATE"),
           ("startdatetimetype", "Event Start Date", "STRING"), ("dateisestimate", "Estimate Date", "BOOLEAN"),
           ("epsestimate", "EPS Estimate", "NUMBER"), ("epsactual", "Reported EPS", "NUMBER"),
           ("epssurprisepct", "Surprise (%)", "NUMBER"), ("timeZoneShortName", "Timezone short name", "STRING"),
           ("gmtOffsetMilliSeconds", "GMT Offset", "NUMBER"), ("intradaymarketcap", "Market Cap (Intraday)", "NUMBER")]
HOUR = {"BMO": "13:30", "AMC": "21:00", "TNS": "10:00", "TAS": "20:00"}  # UTC, New York on EST


def row(ticker, day, kind="BMO", est=True, cap=1e11):
    """One calendar row, aligned to COLUMNS (made-up company and numbers)."""
    return [ticker, f"{ticker} Corp", "Q4 2026 Earnings Announcement", f"{day}T{HOUR[kind]}:00.000Z", kind, est, 1.0,
            None, None, "EST", -18000000, cap]


def _script(body, status=200):
    """The text of one embedded fetch block: the fetch's status around its body, the body as a JSON string."""
    outer = {"status": status, "statusText": "OK", "headers": {"cache-control": "private, no-cache, no-store"},
             "body": json.dumps(body, separators=(",", ":"))}
    return json.dumps(outer, separators=(",", ":")).replace("<", "\\u003C")


def rows_body(served, rows, total=..., offset=0, size=100, columns=COLUMNS):
    """The rows block of a page served for `served`. total: Yahoo's count of the day (default: the rows given; None:
    the page gives none)."""
    nxt = (date.fromisoformat(served) + timedelta(days=1)).isoformat()
    crit = [{"field": "region", "subField": None, "operators": ["EQ"], "values": [], "labelsSelected": [53],
             "dependentValues": []},
            {"field": "startdatetime", "subField": None, "operators": ["GTE"], "values": [f"{served}T00:00:00.000-05:00"],
             "labelsSelected": [], "dependentValues": []},
            {"field": "startdatetime", "subField": None, "operators": ["LT"], "values": [f"{nxt}T00:00:00.000-05:00"],
             "labelsSelected": [], "dependentValues": []}]
    res = {"criteriaMeta": {"size": size, "offset": offset, "sortField": "intradaymarketcap", "sortType": "DESC",
                            "entityIdType": "SP_EARNINGS", "criteria": crit, "topOperator": "AND"},
           "rawCriteria": "{\"sortType\":\"DESC\"}", "total": len(rows) if total is ... else total,
           "documents": [{"entityIdType": "SP_EARNINGS",
                          "columns": [{"id": c, "label": lab, "type": t} for c, lab, t in columns], "rows": rows}]}
    if total is None:
        del res["total"]
    return {"finance": {"result": [res], "error": None}}


def counts_body(counts):
    """The per-day count block: {day: reports} for the served day's Sunday-Saturday week."""
    days = sorted(counts)
    res = {"criteriaMeta": {"size": 25, "offset": 0, "sortField": "startdatetime", "sortType": "DESC",
                            "entityIdType": "SP_EARNINGS", "criteria": [], "topOperator": "AND"},
           "rawCriteria": "{\"aggregation\":\"date_hist\"}",
           "documents": [{"entityIdType": "SP_EARNINGS",
                          "columns": [{"id": "startdatetime", "label": "Event Start Date", "type": "DATE"},
                                      {"id": "spearningscount", "label": "Sp Earnings Document Count", "type": "NUMBER"}],
                          "rows": [[f"{d}T00:00:00.000-05:00", counts[d]] for d in days]}]}
    return {"finance": {"result": [res], "error": None}}


def page(served, rows, counts=None, **kw):
    """A calendar page Yahoo served for `served`: the fixture's markup with this rows block and count block."""
    if counts is None:
        n = kw.get("total", ...)
        counts = {served: len(rows) if n is ... or n is None else n}
    tpl = (FIX / "page_template.html").read_text(encoding="utf-8")
    return tpl.replace("@@ROWS_JSON@@", _script(rows_body(served, rows, **kw))).replace("@@COUNT_JSON@@",
                                                                                      _script(counts_body(counts)))


def reply(text, status=200):
    return SimpleNamespace(status_code=status, text=text)


class Http:
    """Stands in for earnings_alt._http_get: answers from {(day, offset): reply or exception} and keeps every call."""

    def __init__(self, answers):
        self.answers, self.calls = answers, []

    def __call__(self, url, params, timeout):
        self.calls.append((url, dict(params), timeout))
        got = self.answers.get((params["day"], params["offset"]))
        if got is None:
            raise AssertionError(f"unexpected request {params}")
        if isinstance(got, BaseException):
            raise got
        return got


def alt_cfg(**over):
    cfg = copy.deepcopy(CFG)
    cfg["earnings_alt"].update(over)
    return cfg


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self._state = journal.STATE
        journal.STATE = self.tmp
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.addCleanup(setattr, journal, "STATE", self._state)

    def serve(self, answers):
        http = Http(answers)
        p = mock.patch.object(earnings_alt, "_http_get", http)
        p.start()
        self.addCleanup(p.stop)
        return http


class TheConfigBlock(unittest.TestCase):
    def test_a_new_top_level_block_in_log_mode(self):
        raw = json.loads((Path(__file__).resolve().parent.parent / "config.json").read_text())
        blk = raw["earnings_alt"]
        self.assertEqual({k: blk[k] for k in ("enabled", "mode", "url", "page_size", "max_pages", "timeout_s")},
                         {"enabled": True, "mode": "log", "url": "https://finance.yahoo.com/calendar/earnings",
                          "page_size": 100, "max_pages": 3, "timeout_s": 20})
        for inner in ("risk", "signals", "costs", "market"):  # never inside a block the time machine reads
            self.assertNotIn("earnings_alt", raw[inner])
        self.assertIn("earnings_alt", data.load_config("stocks"))  # the stock cycle's config carries it

    def test_the_request_carries_a_generic_browser_agent_and_nothing_personal(self):
        ua = earnings_alt.HEADERS["User-Agent"]
        self.assertTrue(ua.startswith("Mozilla/5.0 ("))
        for leak in ("@", "ai-trader", "aitrader", "nimrod", "http"):
            self.assertNotIn(leak, ua.lower())
        self.assertEqual(set(earnings_alt.HEADERS), {"User-Agent", "Accept", "Accept-Language"})  # no cookie, no referer


class Reader(Base):
    DAY = "2027-01-28"

    def test_the_stored_page_reads_as_the_days_calendar(self):
        http = self.serve({(self.DAY, 0): reply((FIX / "day_2027-01-28.html").read_text(encoding="utf-8"))})
        got = earnings_alt.yahoo_earnings_on(self.DAY, alt_cfg())
        self.assertEqual(got, {
            "AAPL": {"time": "AMC", "estimate": True, "start": "2027-01-28T21:00:00.000Z"},
            "TMO": {"time": "BMO", "estimate": True, "start": "2027-01-28T13:30:00.000Z"},
            "MA": {"time": "BMO", "estimate": False, "start": "2027-01-28T13:30:00.000Z"},
            "BRK-B": {"time": "TNS", "estimate": True, "start": "2027-01-28T10:00:00.000Z"},  # "." -> "-" as Nasdaq's
        })
        url, params, timeout = http.calls[0]
        self.assertEqual((url, params, timeout), ("https://finance.yahoo.com/calendar/earnings",
                                                 {"day": self.DAY, "offset": 0, "size": 100}, 20.0))

    def test_the_stored_page_is_what_the_builder_makes(self):  # the frozen page and the tests' pages agree
        rows = [row("AAPL", self.DAY, "AMC", True, 4.9e12), row("TMO", self.DAY, "BMO", True, 2.7e11),
                row("MA", self.DAY, "BMO", False, 5.9e11), row("BRK.B", self.DAY, "TNS", True, 1e12)]
        built = page(self.DAY, rows, counts={"2027-01-24": 0, "2027-01-25": 33, "2027-01-26": 67, "2027-01-27": 100,
                                             self.DAY: 4, "2027-01-29": 38, "2027-01-30": 0})
        self.assertEqual(built, (FIX / "day_2027-01-28.html").read_text(encoding="utf-8"))

    def test_pages_are_read_while_they_come_back_full(self):
        p1 = [row(f"A{i:03d}", self.DAY) for i in range(100)]
        p2 = [row(f"B{i:03d}", self.DAY, "AMC") for i in range(37)]
        http = self.serve({(self.DAY, 0): reply(page(self.DAY, p1, total=137)),
                           (self.DAY, 100): reply(page(self.DAY, p2, total=137, offset=100))})
        got = earnings_alt.yahoo_earnings_on(self.DAY, alt_cfg())
        self.assertEqual(len(got), 137)
        self.assertEqual(got["B036"]["time"], "AMC")
        self.assertEqual([c[1]["offset"] for c in http.calls], [0, 100])

    def test_no_more_than_max_pages_and_a_day_still_full_at_the_last_page_is_unknown(self):
        for total in (None, 450):  # no count given, or Yahoo's count says more than the page budget holds
            with self.subTest(total=total):
                full = {(self.DAY, 100 * k): reply(page(self.DAY, [row(f"P{k}{i:03d}", self.DAY) for i in range(100)],
                                                        total=total, offset=100 * k)) for k in range(5)}
                http = self.serve(full)
                self.assertIsNone(earnings_alt.yahoo_earnings_on(self.DAY, alt_cfg(max_pages=3)))
                self.assertEqual(len(http.calls), 3)
                self.assertEqual(earnings_alt._fetch_day(self.DAY, alt_cfg(max_pages=3))[1]["why"], "max_pages")

    def test_the_last_allowed_page_that_reaches_the_count_is_the_whole_day(self):
        full = {(self.DAY, 100 * k): reply(page(self.DAY, [row(f"P{k}{i:03d}", self.DAY) for i in range(100)],
                                                total=300, offset=100 * k)) for k in range(3)}
        self.serve(full)
        self.assertEqual(len(earnings_alt.yahoo_earnings_on(self.DAY, alt_cfg(max_pages=3))), 300)

    def test_with_no_count_a_short_page_ends_the_list(self):
        p1 = [row(f"A{i:03d}", self.DAY) for i in range(100)]
        p2 = [row(f"B{i:03d}", self.DAY) for i in range(37)]
        self.serve({(self.DAY, 0): reply(page(self.DAY, p1, total=None)),
                    (self.DAY, 100): reply(page(self.DAY, p2, total=None, offset=100))})
        self.assertEqual(len(earnings_alt.yahoo_earnings_on(self.DAY, alt_cfg())), 137)

    def test_a_short_page_below_yahoos_count_is_unknown(self):
        p1 = [row(f"A{i:03d}", self.DAY) for i in range(100)]
        cases = {  # (answers, why)
            "first page short": ({(self.DAY, 0): reply(page(self.DAY, p1[:25], total=137))}, "short"),
            "later page short": ({(self.DAY, 0): reply(page(self.DAY, p1, total=137)),
                                  (self.DAY, 100): reply(page(self.DAY, p1[:25], total=137, offset=100))}, "short"),
            "no rows while the count says 5": ({(self.DAY, 0): reply(page(self.DAY, [], total=5))}, "short"),
        }
        for name, (answers, why) in cases.items():
            with self.subTest(name):
                self.serve(answers)
                self.assertIsNone(earnings_alt.yahoo_earnings_on(self.DAY, alt_cfg()))
                self.assertEqual(earnings_alt._fetch_day(self.DAY, alt_cfg())[1]["why"], why)

    def test_a_page_served_at_another_page_size_is_unknown(self):
        # 2026-12-29: a page asked with no size came back with criteriaMeta.size 25, 25 rows and total 161
        p1 = [row(f"A{i:03d}", self.DAY) for i in range(25)]
        for total in (137, None):
            with self.subTest(total=total):
                self.serve({(self.DAY, 0): reply(page(self.DAY, p1, total=total, size=25))})
                self.assertIsNone(earnings_alt.yahoo_earnings_on(self.DAY, alt_cfg()))
                about = earnings_alt._fetch_day(self.DAY, alt_cfg())[1]
                self.assertEqual((about["why"], about["total"]), ("size", total))  # Yahoo's count is still logged
        good = page(self.DAY, p1, total=25)
        self.serve({(self.DAY, 0): reply(good.replace('\\"size\\":100,', "", 1))})  # a page that names no size
        self.assertNotIn('\\"size\\":100,', good.replace('\\"size\\":100,', "", 1))
        self.assertIsNone(earnings_alt.yahoo_earnings_on(self.DAY, alt_cfg()))

    def test_a_full_page_that_holds_the_whole_count_ends_the_read(self):
        http = self.serve({(self.DAY, 0): reply(page(self.DAY, [row(f"A{i:03d}", self.DAY) for i in range(100)]))})
        self.assertEqual(len(earnings_alt.yahoo_earnings_on(self.DAY, alt_cfg())), 100)  # total 100: no empty page asked
        self.assertEqual(len(http.calls), 1)

    def test_a_later_page_that_fails_loses_the_whole_day(self):
        p1 = reply(page(self.DAY, [row(f"A{i:03d}", self.DAY) for i in range(100)], total=150))
        for bad in (reply("", 500), reply("", 429), requests.Timeout("slow"), reply((FIX / "no_block.html").read_text())):
            with self.subTest(bad=bad):
                self.serve({(self.DAY, 0): p1, (self.DAY, 100): bad})
                self.assertIsNone(earnings_alt.yahoo_earnings_on(self.DAY, alt_cfg()))

    def test_a_refused_or_failed_request_is_unknown(self):
        for bad in (reply("Too Many Requests", 429), reply("", 404), reply("", 503), requests.Timeout("read"),
                    requests.ConnectionError("reset"), requests.exceptions.ProxyError("proxy")):
            with self.subTest(bad=bad):
                self.serve({(self.DAY, 0): bad})
                self.assertIsNone(earnings_alt.yahoo_earnings_on(self.DAY, alt_cfg()))

    def test_a_page_without_the_block_is_unknown(self):
        self.serve({(self.DAY, 0): reply((FIX / "no_block.html").read_text(encoding="utf-8"))})
        self.assertIsNone(earnings_alt.yahoo_earnings_on(self.DAY, alt_cfg()))

    def test_a_page_of_the_day_with_no_rows_is_an_empty_calendar(self):
        self.serve({(self.DAY, 0): reply(page(self.DAY, []))})
        self.assertEqual(earnings_alt.yahoo_earnings_on(self.DAY, alt_cfg()), {})

    def test_a_page_served_for_another_day_is_never_that_days_calendar(self):
        # 2026-12-29: the page asked for Sunday 2027-01-31 came back with that day's (12-29) rows
        other = page("2026-12-29", [row("DRVN", "2026-12-29", "AMC")],
                     counts={"2026-12-27": 0, "2026-12-28": 0, "2026-12-29": 22, "2026-12-30": 6, "2026-12-31": 2,
                             "2027-01-01": 1, "2027-01-02": 0})
        self.serve({("2027-01-31", 0): reply(other)})
        self.assertIsNone(earnings_alt.yahoo_earnings_on("2027-01-31", alt_cfg()))

    def test_a_day_the_served_weeks_count_lists_with_none_is_an_empty_calendar(self):
        other = page("2026-12-29", [row("DRVN", "2026-12-29", "AMC")],
                     counts={"2026-12-27": 0, "2026-12-28": 0, "2026-12-29": 22, "2026-12-30": 6})
        self.serve({("2026-12-27", 0): reply(other), ("2026-12-30", 0): reply(other)})
        self.assertEqual(earnings_alt.yahoo_earnings_on("2026-12-27", alt_cfg()), {})  # Yahoo's own count: 0
        self.assertIsNone(earnings_alt.yahoo_earnings_on("2026-12-30", alt_cfg()))  # 6 reports it did not show

    def test_a_row_on_another_new_york_day_is_a_surprise(self):
        late = row("LATE", self.DAY)
        late[3] = "2027-01-29T05:30:00.000Z"  # 00:30 New York on the 29th
        self.serve({(self.DAY, 0): reply(page(self.DAY, [row("AAPL", self.DAY), late]))})
        self.assertIsNone(earnings_alt.yahoo_earnings_on(self.DAY, alt_cfg()))
        early = row("EVE", self.DAY)
        early[3] = "2027-01-29T04:30:00.000Z"  # 23:30 New York on the 28th: still the 28th
        self.serve({(self.DAY, 0): reply(page(self.DAY, [early]))})
        self.assertEqual(list(earnings_alt.yahoo_earnings_on(self.DAY, alt_cfg())), ["EVE"])

    def test_shape_surprises_are_unknown_never_empty(self):
        good = page(self.DAY, [row("AAPL", self.DAY)])
        no_type = page(self.DAY, [row("AAPL", self.DAY)[:4] + row("AAPL", self.DAY)[5:]],
                       columns=[c for c in COLUMNS if c[0] != "startdatetimetype"])
        broken = {
            "not JSON inside the block": good.replace('u9vuuh">{"status":200', 'u9vuuh">{"status":200,,', 1),
            "the block's own fetch failed": good.replace('u9vuuh">{"status":200', 'u9vuuh">{"status":500', 1),
            "a needed column is gone": no_type,
            "two row blocks": good.replace("</body>", f'<script type="application/json" data-sveltekit-fetched '
                                                      f'data-url="https://query1.finance.yahoo.com/v1/finance/visualization">'
                                                      f'{_script(rows_body(self.DAY, []))}</script></body>'),
            "a row that is not a list": good.replace('\\"rows\\":[[\\"AAPL', '\\"rows\\":[{\\"x\\":1},[\\"AAPL', 1),
            "a start with no zone": good.replace("2027-01-28T13:30:00.000Z", "2027-01-28T13:30:00", 1),
            "the page answers another offset": page(self.DAY, [row("AAPL", self.DAY)], offset=100),
        }
        for name, text in broken.items():
            with self.subTest(name):
                self.assertNotEqual(text, good)
                self.serve({(self.DAY, 0): reply(text)})
                self.assertIsNone(earnings_alt.yahoo_earnings_on(self.DAY, alt_cfg()))

    def test_a_row_without_a_ticker_is_skipped(self):
        self.serve({(self.DAY, 0): reply(page(self.DAY, [row(None, self.DAY), row("AAPL", self.DAY)]))})
        self.assertEqual(list(earnings_alt.yahoo_earnings_on(self.DAY, alt_cfg())), ["AAPL"])


# The window of a Thursday decision (2027-01-28): Wednesday .. Monday. Nasdaq could not read 01-29 .. 01-31.
WINDOW = ["2027-01-27", "2027-01-28", "2027-01-29", "2027-01-30", "2027-01-31", "2027-02-01"]
NASDAQ = {"2027-01-27": {"MSFT": "time-after-hours", "ZZZZ": "time-not-supplied"},
          "2027-01-28": {"AAPL": "time-after-hours", "TMO": "time-pre-market", "CSCO": "time-after-hours"},
          "2027-01-29": None, "2027-01-30": None, "2027-01-31": None,
          "2027-02-01": {"XOM": "time-pre-market", "MA": "time-pre-market"}}
UNIVERSE = ["SPY", "XLK", "AAPL", "TMO", "MA", "BRK-B", "CSCO", "CVX", "XOM", "MSFT"]
WEEK_0124 = {"2027-01-24": 0, "2027-01-25": 33, "2027-01-26": 67, "2027-01-27": 1, "2027-01-28": 5, "2027-01-29": 1,
             "2027-01-30": 0}


def window_pages(sunday_count=True):
    """Yahoo's answers for WINDOW: rows on the weekdays; the weekend days come back as another day's page."""
    elsewhere = page("2026-12-29", [row("DRVN", "2026-12-29", "AMC")], counts={"2026-12-29": 22})
    week_0131 = {"2027-01-31": 0, "2027-02-01": 1, "2027-02-02": 40} if sunday_count else {"2027-02-01": 1}
    return {("2027-01-27", 0): reply(page("2027-01-27", [row("MSFT", "2027-01-27", "AMC")], counts=WEEK_0124)),
            ("2027-01-28", 0): reply(page("2027-01-28", [row("AAPL", "2027-01-28", "AMC"), row("TMO", "2027-01-28"),
                                                         row("MA", "2027-01-28", est=False),
                                                         row("BRK.B", "2027-01-28", "TNS"),
                                                         row("NOTINU", "2027-01-28")], counts=WEEK_0124)),
            ("2027-01-29", 0): reply(page("2027-01-29", [row("CVX", "2027-01-29")], counts=WEEK_0124)),
            ("2027-01-30", 0): reply(elsewhere), ("2027-01-31", 0): reply(elsewhere),
            ("2027-02-01", 0): reply(page("2027-02-01", [row("XOM", "2027-02-01")], counts=week_0131))}


class ShadowLog(Base):
    def test_the_record(self):
        self.serve(window_pages())
        rec = earnings_alt.shadow_log("2027-01-28", WINDOW, NASDAQ, UNIVERSE, alt_cfg())
        self.assertEqual(journal.read("earnings_alt.jsonl"), [rec])
        self.assertEqual((rec["ds"], rec["mode"]), ("2027-01-28", "log"))
        self.assertEqual(rec["logged_at"][10:11], "T")
        self.assertTrue(rec["logged_at"].endswith("+00:00"))
        self.assertEqual(list(rec["days"]), WINDOW)
        self.assertEqual({d: (v["nasdaq"], v["alt"], v["alt_rows"]) for d, v in rec["days"].items()}, {
            "2027-01-27": ("ok", "ok", 1), "2027-01-28": ("ok", "ok", 5), "2027-01-29": (None, "ok", 1),
            "2027-01-30": (None, "ok", 0), "2027-01-31": (None, "ok", 0), "2027-02-01": ("ok", "ok", 1)})
        self.assertEqual([rec["days"][d]["alt_from"] for d in WINDOW], ["rows", "rows", "rows", "count", "count", "rows"])
        self.assertEqual(rec["nasdaq_hits"], {
            "AAPL": {"day": "2027-01-28", "time": "time-after-hours"}, "CSCO": {"day": "2027-01-28", "time": "time-after-hours"},
            "MA": {"day": "2027-02-01", "time": "time-pre-market"}, "MSFT": {"day": "2027-01-27", "time": "time-after-hours"},
            "TMO": {"day": "2027-01-28", "time": "time-pre-market"}, "XOM": {"day": "2027-02-01", "time": "time-pre-market"}})
        self.assertEqual(rec["alt_hits"], {
            "AAPL": {"day": "2027-01-28", "time": "AMC", "estimate": True},
            "BRK-B": {"day": "2027-01-28", "time": "TNS", "estimate": True},
            "CVX": {"day": "2027-01-29", "time": "BMO", "estimate": True},
            "MA": {"day": "2027-01-28", "time": "BMO", "estimate": False},
            "MSFT": {"day": "2027-01-27", "time": "AMC", "estimate": True},
            "TMO": {"day": "2027-01-28", "time": "BMO", "estimate": True},
            "XOM": {"day": "2027-02-01", "time": "BMO", "estimate": True}})
        self.assertEqual(rec["both_days"], ["2027-01-27", "2027-01-28", "2027-02-01"])
        self.assertEqual((rec["both"], rec["only_nasdaq"], rec["only_alt"]),
                         (["AAPL", "MA", "MSFT", "TMO", "XOM"], ["CSCO"], ["BRK-B"]))
        self.assertEqual(rec["day_differs"], {"MA": {"nasdaq": "2027-02-01", "alt": "2027-01-28"}})
        self.assertEqual(rec["nasdaq_unknown"], ["2027-01-29", "2027-01-30", "2027-01-31"])
        self.assertIs(rec["alt_covers_unknown"], True)
        self.assertEqual(rec["alt_would_blackout"], {"CVX": "2027-01-29 BMO"})

    def test_a_day_neither_page_nor_count_answers_leaves_the_unknown_uncovered(self):
        self.serve(window_pages(sunday_count=False))
        rec = earnings_alt.shadow_log("2027-01-28", WINDOW, NASDAQ, UNIVERSE, alt_cfg())
        self.assertEqual((rec["days"]["2027-01-31"]["alt"], rec["days"]["2027-01-31"]["alt_rows"]), (None, None))
        self.assertTrue(rec["days"]["2027-01-31"]["alt_why"])
        self.assertIs(rec["alt_covers_unknown"], False)
        self.assertEqual(rec["alt_would_blackout"], {"CVX": "2027-01-29 BMO"})  # what it did read is still written

    def test_a_day_not_read_whole_never_covers_an_unknown_day(self):
        full = {("2027-01-29", 100 * k): reply(page("2027-01-29", [row(f"F{k}{i:03d}", "2027-01-29") for i in range(100)],
                                                    total=None, offset=100 * k, counts=WEEK_0124)) for k in range(3)}
        cut = [  # the unknown Friday 01-29 as pages that hold less than the whole day
            ("short", {("2027-01-29", 0): reply(page("2027-01-29", [row("CVX", "2027-01-29")], total=3,
                                                     counts=WEEK_0124))}),
            ("short", {("2027-01-29", 0): reply(page("2027-01-29", [], total=1, counts=WEEK_0124))}),
            ("max_pages", full),
        ]
        for why, answers in cut:
            with self.subTest(why, answers=len(answers)):
                self.setUp()
                self.serve({**window_pages(), **answers})
                rec = earnings_alt.shadow_log("2027-01-28", WINDOW, NASDAQ, UNIVERSE, alt_cfg())
                self.assertEqual({k: rec["days"]["2027-01-29"][k] for k in ("alt", "alt_rows", "alt_from", "alt_why")},
                                 {"alt": None, "alt_rows": None, "alt_from": None, "alt_why": why})
                self.assertIs(rec["alt_covers_unknown"], False)
                self.assertEqual(rec["alt_would_blackout"], {})  # CVX is never named from a day not read whole

    def test_nothing_to_cover_when_nasdaq_read_every_day(self):
        self.serve(window_pages())
        every = {d: (v if v is not None else {}) for d, v in NASDAQ.items()}
        rec = earnings_alt.shadow_log("2027-01-28", WINDOW, every, UNIVERSE, alt_cfg())
        self.assertEqual((rec["nasdaq_unknown"], rec["alt_covers_unknown"], rec["alt_would_blackout"]), ([], None, {}))
        self.assertEqual(rec["both_days"], WINDOW)
        self.assertEqual(rec["only_alt"], ["BRK-B", "CVX"])

    def test_one_line_per_decision_date(self):
        http = self.serve(window_pages())
        self.assertIsNotNone(earnings_alt.shadow_log("2027-01-28", WINDOW, NASDAQ, UNIVERSE, alt_cfg()))
        asked = len(http.calls)
        self.assertIsNone(earnings_alt.shadow_log("2027-01-28", WINDOW, NASDAQ, UNIVERSE, alt_cfg()))
        self.assertEqual(len(http.calls), asked)  # a second run of the same decision fetches nothing
        self.assertEqual(len(journal.read("earnings_alt.jsonl")), 1)

    def test_a_line_that_is_not_an_object_does_not_stop_the_log(self):
        (self.tmp / "earnings_alt.jsonl").write_text('[1, 2]\n"x"\n7\n', encoding="utf-8")
        self.serve(window_pages())
        rec = earnings_alt.shadow_log("2027-01-28", WINDOW, NASDAQ, UNIVERSE, alt_cfg())
        self.assertIsNotNone(rec)
        self.assertEqual(journal.read("earnings_alt.jsonl")[-1], rec)
        self.assertIsNone(earnings_alt.shadow_log("2027-01-28", WINDOW, NASDAQ, UNIVERSE, alt_cfg()))  # still one per ds

    def test_a_dead_source_is_still_written_down(self):
        self.serve({(d, 0): requests.Timeout("read") for d in WINDOW})
        rec = earnings_alt.shadow_log("2027-01-28", WINDOW, NASDAQ, UNIVERSE, alt_cfg())
        self.assertEqual([rec["days"][d]["alt"] for d in WINDOW], [None] * 6)
        self.assertEqual((rec["both_days"], rec["alt_hits"], rec["alt_covers_unknown"]), ([], {}, False))
        self.assertEqual(len(journal.read("earnings_alt.jsonl")), 1)

    def test_it_never_raises_and_never_touches_what_it_was_given(self):
        given = copy.deepcopy(NASDAQ)
        self.serve({(d, 0): RuntimeError("a bug") for d in WINDOW})
        with mock.patch("builtins.print") as said:
            self.assertIsNone(earnings_alt.shadow_log("2027-01-28", WINDOW, given, UNIVERSE, alt_cfg()))
        said.assert_called_once_with("[earnings_alt] RuntimeError")
        self.assertEqual(given, NASDAQ)
        self.assertEqual(journal.read("earnings_alt.jsonl"), [])
        self.serve(window_pages())
        earnings_alt.shadow_log("2027-01-28", WINDOW, given, UNIVERSE, alt_cfg())
        self.assertEqual(given, NASDAQ)


def fake_nasdaq(answers):
    return lambda day: copy.deepcopy(answers.get(day, {}))


class BlackoutUnchanged(Base):
    """cycle._earnings_blackout with the log on returns and caches exactly what it does with the log off."""
    DS = "2027-01-28"

    def _run(self, nasdaq, cfg, answers=None):
        """(returned blackout, earnings.json bytes or None, earnings_alt.jsonl lines) in a fresh state dir."""
        self.setUp()
        http = self.serve(window_pages() if answers is None else answers)
        fake = fake_nasdaq(nasdaq)
        with mock.patch.object(cycle, "earnings_on", fake), mock.patch.object(data, "earnings_on", fake):
            got = cycle._earnings_blackout(self.DS, 4, cfg)
        cache = self.tmp / "earnings.json"
        return got, (cache.read_bytes() if cache.exists() else None), journal.read("earnings_alt.jsonl"), http

    def _both_branches(self):
        every = {d: (v if v is not None else {}) for d, v in NASDAQ.items()}
        return {"all days read": every, "some days unknown": NASDAQ}

    def test_same_blackout_and_cache_with_the_log_on_and_off(self):
        for name, nasdaq in self._both_branches().items():
            with self.subTest(name):
                off = self._run(nasdaq, alt_cfg(enabled=False))
                on = self._run(nasdaq, alt_cfg())
                self.assertEqual(on[:2], off[:2])
                self.assertEqual(json.dumps(on[0]), json.dumps(off[0]))  # the same keys in the same order
                self.assertEqual((len(on[2]), len(off[2])), (1, 0))
                self.assertEqual(on[2][0]["ds"], self.DS)
                self.assertEqual(list(on[2][0]["days"]), WINDOW)  # the blackout's own window, day before included
                self.assertEqual(len(off[3].calls), 0)
                if name == "some days unknown":
                    self.assertIn("*", on[0])
                    self.assertIsNone(on[1])  # a partial calendar is still never cached
                    self.assertEqual(on[2][0]["nasdaq_unknown"], ["2027-01-29", "2027-01-30", "2027-01-31"])
                else:
                    self.assertNotIn("*", on[0])
                    self.assertIsNotNone(on[1])

    def test_a_failure_inside_the_log_changes_nothing(self):
        for name, nasdaq in self._both_branches().items():
            off = self._run(nasdaq, alt_cfg(enabled=False))
            with self.subTest(name, where="the reader"):
                on = self._run(nasdaq, alt_cfg(), answers={(d, 0): RuntimeError("bug") for d in WINDOW})
                self.assertEqual(on[:3], off[:3])
            with self.subTest(name, where="the log itself"), \
                    mock.patch.object(earnings_alt, "shadow_log", side_effect=ValueError("bug")) as sl, \
                    mock.patch("builtins.print") as said:
                on = self._run(nasdaq, alt_cfg())
                self.assertEqual(on[:3], off[:3])
                self.assertEqual(sl.call_count, 1)
                said.assert_any_call("[earnings_alt] ValueError")

    def test_a_malformed_config_block_changes_nothing(self):
        for name, nasdaq in self._both_branches().items():
            off = self._run(nasdaq, alt_cfg(enabled=False))
            for bad in (True, "log", ["enabled"], 1):
                with self.subTest(name, block=bad), mock.patch("builtins.print") as said:
                    cfg = alt_cfg()
                    cfg["earnings_alt"] = bad
                    on = self._run(nasdaq, cfg)
                    self.assertEqual(on[:3], off[:3])
                    self.assertEqual(len(on[3].calls), 0)
                    said.assert_any_call("[earnings_alt] AttributeError")

    def test_what_the_log_is_handed(self):
        with mock.patch.object(earnings_alt, "shadow_log", return_value=None) as sl:
            self._run(NASDAQ, alt_cfg())
        (ds, window, by_day, universe, cfg), _ = sl.call_args
        self.assertEqual((ds, window, by_day), (self.DS, WINDOW, {d: NASDAQ[d] for d in WINDOW}))
        self.assertEqual(universe, list(CFG["universe"]))
        self.assertEqual(cfg["earnings_alt"]["mode"], "log")

    def test_off_unless_enabled_in_log_mode(self):
        for cfg in (alt_cfg(enabled=False), alt_cfg(mode="off"), alt_cfg(mode="act"), None):
            with self.subTest(cfg=None if cfg is None else cfg["earnings_alt"]):
                got = self._run(NASDAQ, cfg)
                self.assertEqual((got[2], len(got[3].calls)), ([], 0))

    def test_a_stand_in_for_nasdaq_is_never_logged_as_nasdaq(self):
        http = self.serve(window_pages())
        with mock.patch.object(cycle, "earnings_on", fake_nasdaq(NASDAQ)):  # data.earnings_on is still Nasdaq's
            cycle._earnings_blackout(self.DS, 4, alt_cfg())
        self.assertEqual((journal.read("earnings_alt.jsonl"), http.calls), ([], []))

    def test_a_cached_calendar_is_not_read_again(self):
        every = {d: (v if v is not None else {}) for d, v in NASDAQ.items()}
        _, cache, lines, _ = self._run(every, alt_cfg())
        http = self.serve(window_pages())
        with mock.patch.object(cycle, "earnings_on", side_effect=AssertionError("cached")), \
                mock.patch.object(data, "earnings_on", side_effect=AssertionError("cached")):
            cycle._earnings_blackout(self.DS, 4, alt_cfg())
        self.assertEqual((len(journal.read("earnings_alt.jsonl")), http.calls), (1, []))


class TheCycleHandsItsConfig(unittest.TestCase):
    setUp = test_cycle.CycleFlow.setUp  # synthetic panel, temp state dir, offline patches (Nasdaq stubbed)
    tearDown = test_cycle.CycleFlow.tearDown
    _upto = test_cycle.CycleFlow._upto

    def test_the_decision_passes_the_book_config(self):
        seen, orig = [], cycle._earnings_blackout
        cycle._earnings_blackout = lambda ds, days, cfg=None: seen.append((ds, days, cfg)) or orig(ds, days, cfg)
        self.addCleanup(setattr, cycle, "_earnings_blackout", orig)
        self._upto(400)
        self.assertTrue(cycle.run_cycle()["decided_now"])
        self.assertTrue(seen)
        for ds, days, cfg in seen:
            self.assertIs(cfg, self.cfg)
            self.assertEqual(days, self.cfg["risk"]["earnings_blackout_days"])

    def test_a_stubbed_calendar_writes_no_log_and_asks_no_one(self):  # every other cycle test stubs Nasdaq like this
        self.assertTrue(self.cfg["earnings_alt"]["enabled"])
        with mock.patch.object(earnings_alt, "shadow_log") as sl:
            self._upto(400)
            self.assertTrue(cycle.run_cycle()["decided_now"])
        sl.assert_not_called()
        self.assertFalse((self.tmp / "earnings_alt.jsonl").exists())


if __name__ == "__main__":
    unittest.main()
