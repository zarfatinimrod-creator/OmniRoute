"""The exchange-rate reader: the Bank of Israel rate, cached per day, with the last rate as a fallback."""
import json
import tempfile
import unittest
import urllib.error
from datetime import date
from pathlib import Path
from unittest import mock

from shopbot.sources import fx
from shopbot.sources.aliexpress import Unreadable
from shopbot.sources.fx import fetch_url, usd_ils

FIXTURE = (Path(__file__).resolve().parent / "fixtures" / "fx" / "usd.json").read_text(encoding="utf-8")
DAY = date(2026, 11, 29)
NEXT_DAY = date(2026, 11, 30)


def offline(url):
    raise Unreadable("the Bank of Israel did not answer")


class UsdIlsTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.cache = Path(folder.name) / ".cache" / "fx.json"
        patch = mock.patch.object(fx, "CACHE_PATH", self.cache)
        patch.start()
        self.addCleanup(patch.stop)

    def test_fx_reads_rate_and_caches(self):
        fetch = mock.Mock(return_value=FIXTURE)
        rate = usd_ils(DAY, fetch=fetch)
        self.assertEqual(rate, 3.293)
        self.assertFalse(rate.stale)
        self.assertEqual(rate.day, DAY.isoformat())
        fetch.assert_called_once_with(fx.RATE_URL)
        self.assertEqual(json.loads(self.cache.read_text(encoding="utf-8")), {"day": "2026-11-29", "rate": 3.293})
        again = usd_ils(DAY, fetch=offline)  # the same day is answered from the cache, nothing is asked for
        self.assertEqual((again, again.stale), (3.293, False))

    def test_a_new_day_asks_again(self):
        usd_ils(DAY, fetch=lambda url: FIXTURE)
        rate = usd_ils(NEXT_DAY, fetch=lambda url: json.dumps({"key": "USD", "currentExchangeRate": 3.31, "unit": 1}))
        self.assertEqual((rate, rate.stale, rate.day), (3.31, False, "2026-11-30"))

    def test_fx_falls_back_to_cache_when_offline(self):
        usd_ils(DAY, fetch=lambda url: FIXTURE)
        rate = usd_ils(NEXT_DAY, fetch=offline)
        self.assertEqual(rate, 3.293)
        self.assertTrue(rate.stale)
        self.assertEqual(rate.day, DAY.isoformat())  # the day the rate was read, not today
        self.assertEqual(json.loads(self.cache.read_text(encoding="utf-8"))["day"], "2026-11-29")

    def test_offline_without_a_cache_is_unreadable(self):
        with self.assertRaises(Unreadable):
            usd_ils(DAY, fetch=offline)
        self.cache.parent.mkdir(parents=True)
        self.cache.write_text("{broken", encoding="utf-8")
        with self.assertRaises(Unreadable):
            usd_ils(DAY, fetch=offline)

    def test_a_reply_that_is_not_a_dollar_rate_falls_back_like_offline(self):
        bad = (
            "<html>blocked</html>",
            "[3.293]",
            json.dumps({"key": "EUR", "currentExchangeRate": 3.8, "unit": 1}),
            json.dumps({"key": "USD", "currentExchangeRate": 0, "unit": 1}),
            json.dumps({"key": "USD", "currentExchangeRate": "3.293", "unit": 1}),
            json.dumps({"key": "USD", "currentExchangeRate": True, "unit": 1}),
            json.dumps({"key": "USD", "currentExchangeRate": 3.293, "unit": 0}),
            json.dumps({"key": "USD", "currentExchangeRate": 3.293}),
        )
        for body in bad:
            with self.subTest(body=body), self.assertRaises(Unreadable):
                usd_ils(DAY, fetch=lambda url: body)
        self.assertFalse(self.cache.exists())
        usd_ils(DAY, fetch=lambda url: FIXTURE)
        rate = usd_ils(NEXT_DAY, fetch=lambda url: bad[0])
        self.assertEqual((rate, rate.stale), (3.293, True))

    def test_a_rate_per_several_units_is_divided(self):
        rate = usd_ils(DAY, fetch=lambda url: json.dumps({"key": "USD", "currentExchangeRate": 329.3, "unit": 100}))
        self.assertAlmostEqual(rate, 3.293)


class FetchUrlTest(unittest.TestCase):
    def test_a_transport_error_is_unreadable(self):
        with mock.patch.object(fx, "_urlopen", side_effect=urllib.error.URLError("no route")):
            with self.assertRaises(Unreadable):
                fetch_url(fx.RATE_URL)

    def test_any_other_address_is_refused_before_anything_is_sent(self):
        with mock.patch.object(fx, "_urlopen") as opened:
            with self.assertRaises(ValueError):
                fetch_url("https://example.com/rate")
        opened.assert_not_called()


if __name__ == "__main__":
    unittest.main()
