import datetime
import re
import unittest

from tests import _util  # noqa: F401
from invite import page, samples, templates
from invite import order as om

TODAY = datetime.date(2026, 12, 6)


def view_for(tid, **kw):
    o = dict(samples.SAMPLES[tid])
    o.update(kw)
    return om.build_view(o, today=TODAY)[0]


class PageTest(unittest.TestCase):
    def test_rtl_hebrew_document(self):
        html, _ = page.build(view_for("classic-gold"), "status")
        self.assertTrue('<html lang="he" dir="rtl">' in html)
        self.assertTrue("נועה" in html)

    def test_text_is_escaped(self):
        html, _ = page.build(view_for("classic-gold", names=["<script>x</script>", "איתי"]), "chat")
        self.assertFalse("<script>x</script>" in html)
        self.assertTrue("&lt;script&gt;x&lt;/script&gt;" in html)

    def test_watermark_only_on_proofs(self):
        v = view_for("tallit")
        for fmt in page.FORMATS:
            proof, _ = page.build(v, fmt, proof=True)
            final, _ = page.build(v, fmt, proof=False)
            self.assertTrue(page.WATERMARK_TEXT in proof and 'class="wm"' in proof, fmt)
            self.assertFalse(page.WATERMARK_TEXT in final or 'class="wm"' in final, fmt)

    def test_sample_badge(self):
        v = view_for("confetti")
        badge = 'class="t r-label sample-badge"'
        self.assertTrue(badge in page.build(v, "status", sample=True)[0])
        self.assertFalse(badge in page.build(v, "status")[0])

    def test_print_page_size_and_bleed(self):
        html, cfg = page.build(view_for("sky-olive"), "print")
        self.assertTrue("@page{size:133.0mm 183.8mm;margin:0}" in html)
        g = page.geometry("print")
        self.assertAlmostEqual(g["bleed"], 3 * page.MM)
        self.assertAlmostEqual(g["W"], 133 * page.MM)
        self.assertGreater(cfg["formatSafe"]["left"], g["bleed"])

    def test_digits_kept_left_to_right(self):
        html, _ = page.build(view_for("classic-gold"), "status")
        self.assertTrue('<bdi dir="ltr">17.06.2027</bdi>' in html)

    def test_marks_a_font_lacks_switch_to_a_font_that_has_them(self):
        # midnight-botanical draws names in Bellefair, which has no meteg (U+05BD)
        tpl = templates.get("midnight-botanical")
        v = view_for("midnight-botanical", names=["שִׁירָ\u05bdה", "אֱלִיעֶזֶר"])
        plan, changes, _ = page.font_plan(v, tpl)
        self.assertEqual(plan["display"], "frankruhllibre")
        self.assertTrue(changes)
        # an upper dot (U+05C4) is missing in Frank Ruhl Libre too: next fallback
        v = view_for("midnight-botanical", names=["שירה\u05c4", "אליעזר"])
        self.assertEqual(page.font_plan(v, tpl)[0]["display"], "notoserifhebrew")

    def test_bellefair_lacks_gershayim_so_ascii_marks_are_used(self):
        v = view_for("noir-gold", names=['דנה ב"ה'])
        _plan, _changes, ascii_fix = page.font_plan(v, templates.get("noir-gold"))
        self.assertIn("display", ascii_fix)

    def test_title_label_sits_above_the_wording_and_the_invite_runs_into_the_names(self):
        blocks = page.build_blocks(view_for("henna-royal"), templates.get("henna-royal"), False)
        names = [b[0] for b in blocks]
        self.assertLess(names.index("title"), names.index("head"))
        self.assertEqual(names.index("names"), names.index("head") + 1)
        self.assertEqual(blocks[names.index("head")][2], 0)  # '...טקס החינה של' + names: no gap
        # a complete sentence keeps its gap before the names
        blocks = page.build_blocks(view_for("classic-gold"), templates.get("classic-gold"), False)
        self.assertEqual(dict((b[0], b[2]) for b in blocks)["head"], 1)
        # the age badge gets a gap below it, so the opening line does not touch it
        blocks = page.build_blocks(view_for("confetti"), templates.get("confetti"), False)
        self.assertEqual(dict((b[0], b[2]) for b in blocks)["age"], 1)

    def test_leads_in(self):
        self.assertTrue(page.leads_in("את יום ההולדת של"))
        self.assertTrue(page.leads_in("אנו שמחים להזמינכם לשמחת בר המצווה של בננו"))
        self.assertTrue(page.leads_in("מוזמנים לחגוג עם"))
        self.assertFalse(page.leads_in("אנו שמחים להזמינכם לחגוג עמנו את יום נישואינו"))
        self.assertFalse(page.leads_in(""))

    def test_every_template_builds_in_every_format(self):
        for tid in templates.T:
            v = view_for(tid)
            for fmt in page.FORMATS:
                html, cfg = page.build(v, fmt, proof=True, sample=True)
                self.assertTrue(re.search(r'class="col"', html), tid)
                self.assertGreater(cfg["kMax"], 0)


if __name__ == "__main__":
    unittest.main()
