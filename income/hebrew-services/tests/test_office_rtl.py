import os
import tempfile
import unittest

import _path  # noqa: F401
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Pt
from lxml import etree
from pptx import Presentation
from pptx.enum.text import PP_ALIGN
from pptx.util import Inches
from pptx.util import Pt as PPt

from hebsvc import office_rtl
from hebsvc.office_rtl import a, w


def broken_docx(path):
    d = Document()
    d.sections[0].header.paragraphs[0].text = "מסמך פנימי"
    t = d.add_paragraph()
    r = t.add_run("כותרת המסמך")
    r.bold = True
    r.font.size = Pt(20)
    t.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p = d.add_paragraph()
    p.add_run("פסקה ראשונה עם ")
    b = p.add_run("מילה מודגשת")
    b.bold = True
    p.add_run(" ו-Excel באמצע.")
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    q = d.add_paragraph("פסקה שיושרה ידנית לימין.")
    q.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    d.add_paragraph("An English paragraph stays as it is.")
    d.add_paragraph("12.05.2026")
    tbl = d.add_table(rows=2, cols=2)
    for (i, j), txt in {(0, 0): "שם", (0, 1): "כמות", (1, 0): "מחברת", (1, 1): "3"}.items():
        tbl.cell(i, j).text = txt
    d.save(path)


def broken_pptx(path):
    prs = Presentation()
    s = prs.slides.add_slide(prs.slide_layouts[6])
    tb = s.shapes.add_textbox(Inches(1), Inches(1), Inches(8), Inches(2)).text_frame
    tb.text = "שקופית לדוגמה: מה למדנו השבוע?"
    tb.paragraphs[0].alignment = PP_ALIGN.LEFT
    p2 = tb.add_paragraph()
    p2.text = "כותרת ממורכזת"
    p2.alignment = PP_ALIGN.CENTER
    p3 = tb.add_paragraph()
    r = p3.add_run()
    r.text = "Plain English line"
    r.font.size = PPt(18)
    rows = s.shapes.add_table(3, 2, Inches(1), Inches(4), Inches(6), Inches(1.5)).table
    cells = {(0, 0): "נושא", (0, 1): "סטטוס", (1, 0): "תקציב", (1, 1): "אושר", (2, 0): "סכום", (2, 1): "1,200 ₪"}
    for (i, j), txt in cells.items():
        rows.cell(i, j).text = txt
    prs.save(path)


class Docx(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.src = os.path.join(self.tmp.name, "broken.docx")
        self.dst = os.path.join(self.tmp.name, "fixed.docx")
        broken_docx(self.src)
        self.rep = office_rtl.repair(self.src, self.dst)
        self.doc = Document(self.dst)

    def tearDown(self):
        self.tmp.cleanup()

    def ppr(self, p):
        return p._p.find(w("pPr"))

    def test_text_kept_and_report(self):
        self.assertTrue(self.rep.text_unchanged)
        self.assertGreater(len(self.rep.changes), 5)
        self.assertIn("text unchanged: yes", self.rep.to_text())
        before = [p.text for p in Document(self.src).paragraphs]
        self.assertEqual(before, [p.text for p in self.doc.paragraphs])

    def test_hebrew_paragraphs_rtl_english_untouched(self):
        title, first, manual, english = self.doc.paragraphs[:4]
        for p in (title, first, manual):
            self.assertIsNotNone(self.ppr(p).find(w("bidi")), p.text)
        self.assertTrue(english._p.find(w("pPr")) is None or english._p.find(f"{w('pPr')}/{w('bidi')}") is None)

    def test_alignment(self):
        title, first, manual, _ = self.doc.paragraphs[:4]
        self.assertEqual(self.ppr(title).find(w("jc")).get(w("val")), "center")
        self.assertEqual(self.ppr(first).find(w("jc")).get(w("val")), "left")    # start of RTL = right edge
        self.assertEqual(self.ppr(manual).find(w("jc")).get(w("val")), "left")   # was right: flipped to start

    def test_runs_and_complex_script_twins(self):
        first = self.doc.paragraphs[1]
        bold_run = first.runs[1]._r.find(w("rPr"))
        self.assertIsNotNone(bold_run.find(w("rtl")))
        self.assertIsNotNone(bold_run.find(w("bCs")))
        self.assertEqual(bold_run.find(w("lang")).get(w("bidi")), "he-IL")
        title_run = self.doc.paragraphs[0].runs[0]._r.find(w("rPr"))
        self.assertEqual(title_run.find(w("szCs")).get(w("val")), "40")

    def test_child_order_is_schema_order(self):
        for p in self.doc.element.body.iter(w("p")):
            ppr = p.find(w("pPr"))
            if ppr is None:
                continue
            names = [etree.QName(c).localname for c in ppr]
            idx = [office_rtl.PPR_ORDER.index(n) for n in names if n in office_rtl.PPR_ORDER]
            self.assertEqual(idx, sorted(idx), names)
        for rpr in self.doc.element.body.iter(w("rPr")):
            names = [etree.QName(c).localname for c in rpr]
            idx = [office_rtl.RPR_ORDER.index(n) for n in names if n in office_rtl.RPR_ORDER]
            self.assertEqual(idx, sorted(idx), names)

    def test_table_header_section(self):
        tblpr = self.doc.tables[0]._tbl.find(w("tblPr"))
        self.assertIsNotNone(tblpr.find(w("bidiVisual")))
        hp = self.doc.sections[0].header.paragraphs[0]._p
        self.assertIsNotNone(hp.find(f"{w('pPr')}/{w('bidi')}"))
        self.assertIsNotNone(self.doc.element.body.find(f"{w('sectPr')}/{w('bidi')}"))

    def test_number_cells_follow_rtl_table(self):
        num_cell = self.doc.tables[0].cell(1, 1).paragraphs[0]._p
        self.assertIsNotNone(num_cell.find(f"{w('pPr')}/{w('bidi')}"))
        date_para = [p for p in self.doc.paragraphs if p.text == "12.05.2026"][0]._p
        self.assertIsNone(date_para.find(f"{w('pPr')}/{w('bidi')}"))

    def test_idempotent(self):
        again = os.path.join(self.tmp.name, "again.docx")
        rep2 = office_rtl.repair(self.dst, again)
        self.assertEqual(rep2.changes, [])
        self.assertTrue(rep2.text_unchanged)

    def test_direction_summary(self):
        before = office_rtl.direction_summary(self.src)
        after = office_rtl.direction_summary(self.dst)
        self.assertEqual(before["rtl_paragraphs"], 0)
        self.assertEqual(after["rtl_paragraphs"], after["hebrew_paragraphs"])
        self.assertEqual(after["rtl_runs"], after["hebrew_runs"])


class Pptx(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.src = os.path.join(self.tmp.name, "broken.pptx")
        self.dst = os.path.join(self.tmp.name, "fixed.pptx")
        broken_pptx(self.src)
        self.rep = office_rtl.repair(self.src, self.dst)
        self.prs = Presentation(self.dst)

    def tearDown(self):
        self.tmp.cleanup()

    def test_paragraphs(self):
        shapes = list(self.prs.slides[0].shapes)
        paras = shapes[0].text_frame.paragraphs
        p0 = paras[0]._p.find(a("pPr"))
        self.assertEqual((p0.get("rtl"), p0.get("algn")), ("1", "r"))
        p1 = paras[1]._p.find(a("pPr"))
        self.assertEqual((p1.get("rtl"), p1.get("algn")), ("1", "ctr"))
        p2 = paras[2]._p.find(a("pPr"))
        self.assertTrue(p2 is None or p2.get("rtl") is None)
        r0 = paras[0].runs[0]._r.find(a("rPr"))
        self.assertEqual(r0.get("lang"), "he-IL")

    def test_table_and_text(self):
        tbl = list(self.prs.slides[0].shapes)[1].table._tbl
        self.assertEqual(tbl.find(a("tblPr")).get("rtl"), "1")
        self.assertTrue(self.rep.text_unchanged)
        self.assertEqual(office_rtl.direction_summary(self.dst)["rtl_paragraphs"], 7)
        num = list(self.prs.slides[0].shapes)[1].table.cell(2, 1).text_frame.paragraphs[0]._p.find(a("pPr"))
        self.assertEqual((num.get("rtl"), num.get("algn")), ("1", "r"))

    def test_bad_extension(self):
        with self.assertRaises(ValueError):
            office_rtl.repair("x.doc", "y.doc")


if __name__ == "__main__":
    unittest.main()
