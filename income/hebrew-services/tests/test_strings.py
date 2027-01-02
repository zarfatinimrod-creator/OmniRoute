import json
import os
import tempfile
import unittest

import _path  # noqa: F401
from lxml import etree

from hebsvc import sheet, strings

EN_JSON = {
    "app": {"title": "Pocket Garden", "greeting": "Hi {name}, welcome back"},
    "cart": {"items": "You have {{count}} plants in your cart"},
    "tips": ["Water in the morning", "Check the soil"],
    "version": 3,
}

ANDROID = """<?xml version="1.0" encoding="utf-8"?>
<resources xmlns:xliff="urn:oasis:names:tc:xliff:document:1.2">
    <!-- Main screen -->
    <string name="app_name" translatable="false">Pocket Garden</string>
    <string name="welcome">Welcome, %1$s! You have %2$d new tips.</string>
    <string name="bold_note">Tap <b>Save</b> to keep it</string>
    <string name="dont">Don\\'t forget to water</string>
    <plurals name="plants">
        <item quantity="one">%d plant</item>
        <item quantity="other">%d plants</item>
    </plurals>
    <string-array name="days">
        <item>Monday</item>
        <item>Tuesday</item>
    </string-array>
</resources>
"""

IOS = """/* Title of the main screen */
"main.title" = "Pocket Garden";
// Greeting
"main.greeting" = "Hello %@, you have %ld tips";
"quote" = "Press \\"Save\\" now";
"""


def read(path, mode="r"):
    if "b" in mode:
        with open(path, mode) as f:
            return f.read()
    with open(path, mode, encoding="utf-8") as f:
        return f.read()


class Placeholders(unittest.TestCase):
    def test_all_kept(self):
        r = strings.check_placeholders("Hi {name}, %1$s has %2$d <b>new</b> items\\n",
                                       "היי {name}, ל-%1$s יש %2$d פריטים <b>חדשים</b>\\n")
        self.assertTrue(r.ok, str(r))

    def test_dropped_placeholder_caught(self):
        r = strings.check_placeholders("Hi {name}, welcome back", "היי, ברוכים השבים")
        self.assertFalse(r.ok)
        self.assertEqual(r.missing, ["{name}"])

    def test_altered_placeholder_caught(self):
        r = strings.check_placeholders("You have %1$d tips", "יש לך %d טיפים")
        self.assertEqual((r.missing, r.extra), (["%1$d"], ["%d"]))
        r = strings.check_placeholders("Hi {name}", "היי {שם}")
        self.assertFalse(r.ok)
        r = strings.check_placeholders("Total {{count}}", "סך הכול {count}")
        self.assertEqual((r.missing, r.extra), (["{{count}}"], ["{count}"]))

    def test_tags_and_escapes(self):
        r = strings.check_placeholders("Tap <b>Save</b>", "הקישו על <b>שמירה")
        self.assertEqual(r.missing, ["</b>"])
        self.assertTrue(any("not closed" in x for x in r.warnings))
        r = strings.check_placeholders('Read <a href="https://example.com">terms</a>', 'קראו את <a href="https://example.org">התנאים</a>')
        self.assertFalse(r.ok)
        r = strings.check_placeholders("Line one\\nLine two", "שורה אחת שורה שתיים")
        self.assertEqual(r.missing, ["\\n"])

    def test_allow_column(self):
        r = strings.check_placeholders("%d days in a row", "יומיים ברצף", allow="%d")
        self.assertTrue(r.ok)
        self.assertTrue(any("on purpose" in x for x in r.warnings))
        self.assertFalse(strings.check_placeholders("%d of %d", "%d", allow="").ok)

    def test_percent_sign_is_not_a_placeholder(self):
        self.assertTrue(strings.check_placeholders("50% off today", "50% הנחה היום").ok)

    def test_warnings(self):
        r = strings.check_placeholders("%s sent %s", "%s שלח %s")
        self.assertTrue(r.ok)
        self.assertTrue(any("positions" in x for x in r.warnings))
        self.assertIn("no translation", strings.check_placeholders("Hello", "").warnings)


class Formats(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.d = self.tmp.name

    def tearDown(self):
        self.tmp.cleanup()

    def path(self, name, content):
        p = os.path.join(self.d, name)
        with open(p, "w", encoding="utf-8") as f:
            f.write(content)
        return p

    def test_json_extract_insert(self):
        src = self.path("en.json", json.dumps(EN_JSON))
        entries = strings.extract(src)
        self.assertEqual([e.key for e in entries], ["app.title", "app.greeting", "cart.items", "tips[0]", "tips[1]"])
        out = os.path.join(self.d, "he.json")
        n = strings.insert(src, {"app.greeting": "היי {name}, טוב שחזרת", "tips[1]": "בדקו את האדמה"}, out)
        self.assertEqual(n, 2)
        data = json.loads(read(out))
        self.assertEqual(data["app"]["greeting"], "היי {name}, טוב שחזרת")
        self.assertEqual(data["app"]["title"], "Pocket Garden")
        self.assertEqual(data["version"], 3)
        self.assertEqual(list(data.keys()), list(EN_JSON.keys()))

    def test_android_extract_insert(self):
        src = self.path("strings.xml", ANDROID)
        entries = {e.key: e.source for e in strings.extract(src)}
        self.assertNotIn("app_name", entries)
        self.assertEqual(entries["bold_note"], "Tap <b>Save</b> to keep it")
        self.assertEqual(entries["dont"], "Don't forget to water")
        self.assertIn("plants#other", entries)
        self.assertIn("days[1]", entries)
        out = os.path.join(self.d, "values-iw.xml")
        targets = {"bold_note": "הקישו על <b>שמירה</b> כדי לשמור", "dont": "אל תשכחו להשקות, זה 'חשוב'",
                   "plants#one": "צמח אחד", "plants#other": "%d צמחים", "days[0]": "יום שני"}
        self.assertEqual(strings.insert(src, targets, out), 5)
        root = etree.parse(out).getroot()
        bold = root.find("string[@name='bold_note']")
        self.assertEqual(bold.find("b").text, "שמירה")
        self.assertEqual(root.find("string[@name='dont']").text, "אל תשכחו להשקות, זה \\'חשוב\\'")
        self.assertEqual(root.find("string[@name='app_name']").text, "Pocket Garden")
        self.assertIn("Main screen", read(out))
        again = {e.key: e.source for e in strings.extract(out)}
        self.assertEqual(again["dont"], "אל תשכחו להשקות, זה 'חשוב'")

    def test_ios_extract_insert(self):
        src = self.path("Localizable.strings", IOS)
        entries = {e.key: e.source for e in strings.extract(src)}
        self.assertEqual(entries["quote"], 'Press "Save" now')
        out = os.path.join(self.d, "he.strings")
        strings.insert(src, {"quote": 'לחצו על "שמירה" עכשיו', "main.greeting": "שלום %@, יש לך %ld טיפים"}, out)
        text = read(out)
        self.assertIn('"quote" = "לחצו על \\"שמירה\\" עכשיו";', text)
        self.assertIn("/* Title of the main screen */", text)
        self.assertIn('"main.title" = "Pocket Garden";', text)

    def test_ios_utf16(self):
        p = os.path.join(self.d, "u16.strings")
        with open(p, "w", encoding="utf-16") as f:
            f.write('"a" = "Hello";\n')
        self.assertEqual(strings.extract(p)[0].source, "Hello")
        out = os.path.join(self.d, "u16-he.strings")
        strings.insert(p, {"a": "שלום"}, out)
        self.assertEqual(strings.extract(out)[0].source, "שלום")

    def test_sheet_round_trip_and_check_rows(self):
        src = self.path("en.json", json.dumps(EN_JSON))
        rows = strings.to_rows(strings.extract(src))
        rows[1]["target"] = "היי, טוב שחזרת"  # dropped {name}
        p = os.path.join(self.d, "s.csv")
        sheet.write_rows(p, rows)
        back = sheet.read_rows(p)
        self.assertEqual(back[1]["source"], "Hi {name}, welcome back")
        bad = [r for r in strings.check_rows(back) if not r.ok]
        self.assertEqual([r.key for r in bad], ["app.greeting"])
        self.assertTrue(read(p, "rb").startswith(b"\xef\xbb\xbf"))


if __name__ == "__main__":
    unittest.main()
