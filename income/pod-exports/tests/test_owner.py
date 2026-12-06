import json
import os
import re
import tempfile
import unittest

from _kit import podexports  # noqa: F401
from podexports import displate as D
from podexports import owner
from podexports import spreadshirt as S

BANNED = ["military", "army", "idf", "reserve", "צבא", "צה\"ל", "מילואים", "שירות סדיר"]
DOMAIN = re.compile(r"\b[a-z0-9-]+(?:\.[a-z0-9-]+)*\.(?:com|net|org|il|io|co)\b", re.I)


def ss_entries():
    return [{"file": "spreadshirt-%s.png" % f.lower()} for f in sorted(S.DESIGNS)]


def dp_entries():
    out = []
    for pid, fn in D.PIECES:
        portrait = pid in ("02", "04", "05", "08", "09", "11", "12")
        w, h = D.PORTRAIT if portrait else D.LANDSCAPE
        out.append({"file": D.file_name(pid), "orientation": "portrait" if portrait else "landscape", "width": w, "height": h})
    return out


def weeks():
    return [[D.file_name(p) for p in w] for w in D.UPLOAD_WEEKS]


class Pages(unittest.TestCase):
    def pages(self, notes):
        return [owner.spreadshirt_steps(ss_entries(), notes), owner.displate_steps(dp_entries(), weeks(), notes)]

    def check_rules(self, text):
        self.assertNotIn("!", text)
        self.assertNotIn("http", text.lower())
        self.assertNotIn("www.", text.lower())
        for m in DOMAIN.finditer(text):
            self.assertIn(m.group(0).lower(), ("spreadshirt.com", "displate.com"), m.group(0))
        low = text.lower()
        for w in BANNED:
            self.assertNotIn(w, low)
        self.assertFalse(re.search("[\U0001F000-\U0001FFFF☀-➿]", text))
        nums = [int(m.group(1)) for m in re.finditer(r"^(\d+)\. ", text, re.M)]
        self.assertEqual(nums, list(range(1, len(nums) + 1)))
        self.assertGreater(len(nums), 8)
        self.assertIn("אתה מקליד בעצמך", text)
        self.assertIn("Claude לא פותח חשבונות", text)
        self.assertIn("contact-sheet.png", text)
        self.assertIn("זו לא הבטחה", text)

    def test_generic_pages(self):
        for text in self.pages(dict(owner.GENERIC)):
            self.check_rules(text)

    def test_displate_starts_with_the_business_gate(self):
        text = owner.displate_steps(dp_entries(), weeks(), dict(owner.GENERIC))
        first = re.search(r"^1\. (.*)$", text, re.M).group(1)
        self.assertIn("רק אחרי", first)
        for f in [D.file_name(p) for p, _ in D.PIECES]:
            self.assertIn(f, text)
        self.assertIn("Request Payment", text)
        self.assertIn("50 דולר", text)
        self.assertIn("Open your Displate Shop", text)
        self.assertIn("Upload Artwork", text)
        self.assertIn("72 שעות", text)

    def test_spreadshirt_steps_name_the_tax_choices_and_id_typed_by_him(self):
        text = owner.spreadshirt_steps(ss_entries(), dict(owner.GENERIC))
        self.assertIn("I am not a U.S. Person", text)
        self.assertIn("I am an Individual", text)
        self.assertIn("מספר הזהות", text)
        self.assertIn("אתה מקליד בעצמך", text)
        self.assertIn("Claude לא מקליד מספרי זהות", text)
        self.assertIn("spreadshirt.com", text)
        self.assertIn("Pilot", text)

    def test_notes_override_and_unknown_keys(self):
        tmp = tempfile.mkdtemp()
        p = os.path.join(tmp, "notes.json")
        with open(p, "w", encoding="utf-8") as fh:
            json.dump({"designer_name": "Sample Studio", "dp_gate": "GATE-LINE רק אחרי X.", "ss_tax": ["TAX-A"],
                       "money": ["MONEY-B"], "private_words": ["secret-w"]}, fh)
        notes = owner.load_notes(p)
        ss, dp = self.pages(notes)
        self.assertIn("`Sample Studio`", ss)
        self.assertIn("TAX-A", ss)
        self.assertIn("MONEY-B", dp)
        self.assertIn("1. GATE-LINE", dp)
        self.assertNotIn("secret-w", ss + dp)
        self.assertIn("secret-w", owner.private_words(p))
        with open(p, "w", encoding="utf-8") as fh:
            json.dump({"nonsense": 1}, fh)
        with self.assertRaises(ValueError):
            owner.load_notes(p)

    def test_real_notes_pages_follow_the_rules(self):
        path = os.environ.get(owner.NOTES_VAR)
        if not path:
            self.skipTest("no owner notes: set POD_EXPORTS_OWNER_NOTES")
        for text in self.pages(owner.load_notes(path)):
            self.check_rules(text)


if __name__ == "__main__":
    unittest.main()
