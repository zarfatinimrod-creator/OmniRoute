import datetime
import unittest

from tests import _util  # noqa: F401
from invite import hebdate


class HebrewDateTest(unittest.TestCase):
    def test_known_dates(self):
        cases = {
            "2027-03-16": "ז׳ באדר ב׳ תשפ״ז",  # leap year: Adar II
            "2027-02-03": "כ״ו בשבט תשפ״ז",
            "2027-04-23": "ט״ז בניסן תשפ״ז",
            "2026-12-06": "כ״ו בכסלו תשפ״ז",
        }
        for iso, want in cases.items():
            self.assertEqual(hebdate.hebrew_date_text(hebdate.parse_iso(iso)), want, iso)

    def test_matches_pyluach_every_day_for_two_years(self):
        from pyluach import dates  # installed or vendored, already imported by hebdate

        day = datetime.date(2026, 9, 1)
        for _ in range(730):
            h = dates.GregorianDate(day.year, day.month, day.day).to_heb()
            want = f"{h.hebrew_day()} ב{h.month_name(hebrew=True)} {h.hebrew_year()}"
            self.assertEqual(hebdate.hebrew_date_text(day), want)
            day += datetime.timedelta(days=1)

    def test_weekday_and_saturday_night(self):
        sat = datetime.date(2027, 2, 6)
        self.assertEqual(hebdate.weekday_text(sat, "10:00"), "שבת")
        self.assertEqual(hebdate.weekday_text(sat, "21:00"), "מוצאי שבת")
        self.assertEqual(hebdate.weekday_text(datetime.date(2027, 3, 16)), "יום שלישי")
        summer_sat = datetime.date(2027, 7, 3)
        self.assertEqual(hebdate.weekday_text(summer_sat, "18:00"), "שבת")  # still Shabbat in July
        self.assertEqual(hebdate.weekday_text(summer_sat, "21:00"), "מוצאי שבת")
        self.assertEqual(hebdate.weekday_text(datetime.date(2027, 12, 4), "18:00"), "מוצאי שבת")

    def test_saturday_label_follows_sunset_and_dst(self):
        # each of these starts before Shabbat ends (sunset + 40 min, central Israel), so it is not 'מוצאי שבת'
        for iso, t in (("2027-03-27", "19:00"), ("2027-07-03", "20:30"), ("2027-08-07", "20:10"),
                       ("2027-09-04", "19:35")):
            self.assertEqual(hebdate.weekday_text(hebdate.parse_iso(iso), t), "שבת", iso)
        for iso, t in (("2027-03-27", "19:45"), ("2027-07-03", "20:45"), ("2027-08-07", "20:30"),
                       ("2027-09-04", "20:00")):
            self.assertEqual(hebdate.weekday_text(hebdate.parse_iso(iso), t), "מוצאי שבת", iso)

    def test_sunset_and_dst(self):
        d = hebdate.parse_iso
        self.assertFalse(hebdate.israel_dst(d("2027-03-25")))
        self.assertTrue(hebdate.israel_dst(d("2027-03-26")))  # Friday before the last Sunday of March
        self.assertTrue(hebdate.israel_dst(d("2027-10-30")))
        self.assertFalse(hebdate.israel_dst(d("2027-10-31")))  # last Sunday of October
        # Tel Aviv sunsets, to within a few minutes of published tables
        for iso, want in (("2026-12-06", "16:37"), ("2027-06-21", "19:50"), ("2027-03-27", "18:57")):
            got = hebdate.sunset_minutes(d(iso))
            self.assertLessEqual(abs(got - hebdate.to_minutes(want)), 4, iso)

    def warns(self, iso, time=None, event=None):
        return hebdate.calendar_warnings(hebdate.parse_iso(iso), time, event)

    def test_calendar_rules(self):
        self.assertTrue(self.warns("2027-02-06", "12:00"))  # Shabbat daytime
        self.assertEqual(self.warns("2027-02-06", "21:00"), [])  # after Shabbat
        self.assertTrue(self.warns("2027-02-05", "17:30"))  # Friday, Shabbat starts about 16:57
        self.assertEqual(self.warns("2027-02-05", "11:00"), [])  # Friday morning
        self.assertTrue(self.warns("2027-06-10", "19:30"))  # erev Shavuot evening
        self.assertEqual(self.warns("2027-06-10", "08:00"), [])  # erev Shavuot morning
        self.assertTrue(self.warns("2027-06-11", "12:00"))  # Shavuot
        self.assertTrue(self.warns("2027-10-11", "12:00"))  # Yom Kippur
        self.assertTrue(self.warns("2027-08-12", "20:00"))  # Tisha B'Av
        self.assertTrue(self.warns("2027-08-11", "20:00"))  # the evening Tisha B'Av starts
        self.assertTrue(self.warns("2027-07-22", "12:00"))  # 17 Tammuz fast, daytime
        self.assertEqual(self.warns("2027-07-22", "21:00"), [])  # after the minor fast

    def test_memorial_days(self):
        self.assertTrue(self.warns("2027-05-03", "20:00"))  # Yom HaShoah eve (27 Nisan is Tue 4.5.2027)
        self.assertTrue(self.warns("2027-05-04", "12:00"))  # Yom HaShoah
        self.assertEqual(self.warns("2027-05-03", "10:00"), [])  # the morning before
        self.assertEqual(self.warns("2027-05-04", "21:00"), [])  # after nightfall
        self.assertTrue(self.warns("2027-05-10", "19:30"))  # Yom HaZikaron eve (Tue 11.5.2027)
        self.assertTrue(self.warns("2027-05-11", None, "kids_birthday"))  # Yom HaZikaron, no time given
        self.assertEqual(self.warns("2027-05-11", "21:00"), [])  # Independence Day evening
        # 2028: 27 Nisan is a Sunday -> Monday 28 Nisan; 5 Iyar is a Monday -> Independence Day Tuesday 6 Iyar
        self.assertTrue(self.warns("2028-04-23", "20:00"))  # eve of the moved Yom HaShoah
        self.assertEqual(self.warns("2028-04-22", "21:00"), [])  # 27 Nisan's eve is not the day this year
        self.assertTrue(self.warns("2028-04-30", "20:30"))  # eve of Yom HaZikaron, Mon 1.5.2028 (5 Iyar)
        self.assertEqual(self.warns("2028-05-01", "21:00"), [])  # eve of Independence Day
        g = lambda d: d.to_greg().to_pydate()  # noqa: E731
        self.assertEqual(g(hebdate.yom_hashoah(5784)), datetime.date(2024, 5, 6))  # moved from Sunday
        self.assertEqual(g(hebdate.yom_hazikaron(5784)), datetime.date(2024, 5, 13))  # Monday 5 Iyar
        self.assertEqual(g(hebdate.yom_haatzmaut(5785)), datetime.date(2025, 5, 1))  # 5 Iyar on Shabbat -> Thu 3 Iyar
        self.assertEqual(g(hebdate.yom_hazikaron(5785)), datetime.date(2025, 4, 30))
        self.assertEqual(g(hebdate.yom_haatzmaut(5789)), datetime.date(2029, 4, 19))  # 5 Iyar on Friday -> Thu 4 Iyar
        self.assertEqual(g(hebdate.yom_hashoah(5789)), datetime.date(2029, 4, 12))  # 27 Nisan on Thursday, no move

    def test_weddings_in_the_omer_three_weeks_and_chol_hamoed(self):
        self.assertTrue(self.warns("2027-05-20", "19:30", "wedding"))  # 13 Iyar
        self.assertTrue(self.warns("2027-04-29", "20:00", "henna"))  # 22 Nisan
        self.assertTrue(self.warns("2027-06-09", "20:00", "engagement"))  # 4 Sivan, day 48
        self.assertEqual(self.warns("2027-05-25", "19:30", "wedding"), [])  # Lag BaOmer
        self.assertEqual(self.warns("2027-06-17", "19:30", "wedding"), [])  # 12 Sivan
        self.assertTrue(self.warns("2027-07-29", "20:00", "wedding"))  # 24 Tammuz
        self.assertEqual(self.warns("2027-08-19", "20:00", "wedding"), [])  # 16 Av
        self.assertTrue(self.warns("2027-10-19", "19:00", "wedding"))  # Chol HaMoed Sukkot
        self.assertEqual(self.warns("2027-05-20", "19:30", "bar_mitzvah"), [])  # the Omer rules are for weddings
        self.assertEqual(hebdate.omer_day(hebdate.to_hebrew(hebdate.parse_iso("2027-04-23"))), 1)  # 16 Nisan
        self.assertEqual(hebdate.omer_day(hebdate.to_hebrew(hebdate.parse_iso("2027-04-22"))), 0)  # 15 Nisan

    def test_evening_style(self):
        # Tuesday evening 16.3.2027 belongs to the Hebrew day of Wednesday, ח׳ באדר ב׳
        self.assertEqual(hebdate.evening_text(datetime.date(2027, 3, 16)), "אור ליום רביעי, ח׳ באדר ב׳ תשפ״ז")
        # Friday evening -> 'אור לשבת קודש'
        self.assertTrue(hebdate.evening_text(datetime.date(2027, 2, 5)).startswith("אור לשבת קודש"))

    def test_gregorian_strings(self):
        d = datetime.date(2027, 1, 12)
        self.assertEqual(hebdate.greg_numeric(d), "12.01.2027")
        self.assertEqual(hebdate.greg_long(d), "12 בינואר 2027")

    def test_bad_iso(self):
        with self.assertRaises(ValueError):
            hebdate.parse_iso("16.3.2027")


if __name__ == "__main__":
    unittest.main()
