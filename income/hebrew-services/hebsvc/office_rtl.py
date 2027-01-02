"""Right-to-left repair for Word (.docx) and PowerPoint (.pptx) files.

What it does to every paragraph whose text is mostly Hebrew (see bidi.is_rtl_text):
  .docx  paragraph <w:bidi/>; alignment set to the right-hand edge for an RTL paragraph
         (in an RTL paragraph Word and LibreOffice read jc="left" as the start, which is
         the right-hand edge, so a jc of right/end is changed to left, and a right/end
         alignment inherited from the style gets a direct jc="left"); centred and
         justified paragraphs keep their alignment; Hebrew runs get <w:rtl/>, the
         complex-script twins of bold, italic and size (bCs, iCs, szCs) and
         lang bidi="he-IL"; a table whose text is mostly Hebrew gets <w:bidiVisual/>
         (columns run right to left), and its cells that hold only numbers or symbols
         (dates, prices) are made right-to-left too so they line up with the Hebrew
         cells; a document that is mostly Hebrew gets a right-to-left section.
  .pptx  paragraph rtl="1"; alignment set to right unless it is centred, justified or
         distributed (directly or by inheritance from the layout or master); Hebrew runs
         get lang="he-IL" and a complex-script font equal to their Latin font when that
         font is known to contain Hebrew; a table whose text is mostly Hebrew gets
         rtl="1", and its number-only cells are made right-to-left as in .docx.

Text is never changed. repair_* returns a report: a list of changes plus a check that
the text of the file is identical before and after.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field

from lxml import etree

from . import bidi

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
A = "http://schemas.openxmlformats.org/drawingml/2006/main"
P = "http://schemas.openxmlformats.org/presentationml/2006/main"


def w(tag: str) -> str:
    return f"{{{W}}}{tag}"


def a(tag: str) -> str:
    return f"{{{A}}}{tag}"


# Fonts known to contain Hebrew letters; only these are copied into the complex-script slot.
HEBREW_CAPABLE_FONTS = {
    "arial", "times new roman", "courier new", "tahoma", "segoe ui", "david", "miriam",
    "narkisim", "gisha", "levenim mt", "aharoni", "frankruehl", "frank ruhl libre", "heebo",
    "rubik", "assistant", "alef", "varela round", "noto sans hebrew", "noto serif hebrew",
    "open sans", "arimo", "liberation sans", "liberation serif", "dejavu sans", "secular one",
    "suez one", "david libre", "miriam libre",
}

# Canonical child order (ECMA-376) for the elements we insert, so Word does not reject the file.
PPR_ORDER = ["pStyle", "keepNext", "keepLines", "pageBreakBefore", "framePr", "widowControl", "numPr",
             "suppressLineNumbers", "pBdr", "shd", "tabs", "suppressAutoHyphens", "kinsoku", "wordWrap",
             "overflowPunct", "topLinePunct", "autoSpaceDE", "autoSpaceDN", "bidi", "adjustRightInd",
             "snapToGrid", "spacing", "ind", "contextualSpacing", "mirrorIndents", "suppressOverlap", "jc",
             "textDirection", "textAlignment", "textboxTightWrap", "outlineLvl", "divId", "cnfStyle", "rPr",
             "sectPr", "pPrChange"]
RPR_ORDER = ["rStyle", "rFonts", "b", "bCs", "i", "iCs", "caps", "smallCaps", "strike", "dstrike", "outline",
             "shadow", "emboss", "imprint", "noProof", "snapToGrid", "vanish", "webHidden", "color", "spacing",
             "w", "kern", "position", "sz", "szCs", "highlight", "u", "effect", "bdr", "shd", "fitText",
             "vertAlign", "rtl", "cs", "em", "lang", "eastAsianLayout", "specVanish", "oMath"]
TBLPR_ORDER = ["tblStyle", "tblpPr", "tblOverlap", "bidiVisual", "tblStyleRowBandSize", "tblStyleColBandSize",
               "tblW", "jc", "tblCellSpacing", "tblInd", "tblBorders", "shd", "tblLayout", "tblCellMar", "tblLook",
               "tblCaption", "tblDescription", "tblPrChange"]
SECTPR_ORDER = ["headerReference", "footerReference", "footnotePr", "endnotePr", "type", "pgSz", "pgMar",
                "paperSrc", "pgBorders", "lnNumType", "pgNumType", "cols", "formProt", "vAlign", "noEndnote",
                "titlePg", "textDirection", "bidi", "rtlGutter", "docGrid", "printerSettings", "sectPrChange"]
ARPR_ORDER = ["ln", "noFill", "solidFill", "gradFill", "blipFill", "pattFill", "grpFill", "effectLst", "effectDag",
              "highlight", "uLnTx", "uLn", "uFillTx", "uFill", "latin", "ea", "cs", "sym", "hlinkClick",
              "hlinkMouseOver", "rtl", "extLst"]


@dataclass
class Report:
    file: str = ""
    kind: str = ""
    changes: list[dict] = field(default_factory=list)
    paragraphs_rtl: int = 0
    paragraphs_total: int = 0
    text_unchanged: bool = False

    def add(self, where: str, what: str) -> None:
        self.changes.append({"where": where, "what": what})

    def to_dict(self) -> dict:
        return {"file": self.file, "kind": self.kind, "paragraphs_total": self.paragraphs_total,
                "paragraphs_made_rtl": self.paragraphs_rtl, "text_unchanged": self.text_unchanged,
                "change_count": len(self.changes), "changes": self.changes}

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), ensure_ascii=False, indent=2)

    def to_text(self) -> str:
        head = (f"{self.file} ({self.kind}): {self.paragraphs_rtl} of {self.paragraphs_total} paragraphs set "
                f"right-to-left, {len(self.changes)} changes, text unchanged: {'yes' if self.text_unchanged else 'NO'}")
        return "\n".join([head] + [f"  - {c['where']}: {c['what']}" for c in self.changes])


def _insert_ordered(parent, child, order: list[str], ns: str) -> None:
    local = etree.QName(child).localname
    pos = order.index(local) if local in order else len(order)
    for k, existing in enumerate(parent):
        q = etree.QName(existing)
        if q.namespace == ns and q.localname in order and order.index(q.localname) > pos:
            parent.insert(k, child)
            return
    parent.append(child)


def _get_or_add(parent, tag_local: str, order: list[str], ns: str):
    el = parent.find(f"{{{ns}}}{tag_local}")
    if el is None:
        el = etree.Element(f"{{{ns}}}{tag_local}")
        _insert_ordered(parent, el, order, ns)
    return el


def _get_or_add_first(parent, tag: str):
    el = parent.find(tag)
    if el is None:
        el = etree.Element(tag)
        parent.insert(0, el)
    return el


# ======================================================================== DOCX

def _w_text(el) -> str:
    return "".join(t.text or "" for t in el.iter(w("t")))


def _docx_all_text(doc) -> list[str]:
    out = []
    for part, root in _docx_xml_parts(doc):
        out.extend(_w_text(p) for p in root.iter(w("p")))
    return out


def _docx_xml_parts(doc):
    """(part, root element) for the body, headers, footers, footnotes and endnotes."""
    seen = []
    for part in doc.part.package.iter_parts():
        name = str(part.partname)
        if not name.startswith("/word/") or not name.endswith(".xml"):
            continue
        base = name.rsplit("/", 1)[-1]
        if base == "document.xml" or base.startswith(("header", "footer")) or base in ("footnotes.xml", "endnotes.xml"):
            root = getattr(part, "_element", None)
            if root is None:  # generic part held as bytes: parse it and write it back on save
                root = etree.fromstring(part.blob)
                part._hebsvc_root = root
            seen.append((part, root))
    return seen


def _style_alignment(doc, p) -> str | None:
    """jc value a paragraph inherits from its style chain (None if none set)."""
    ppr = p.find(w("pPr"))
    sid = None
    if ppr is not None and ppr.find(w("pStyle")) is not None:
        sid = ppr.find(w("pStyle")).get(w("val"))
    styles_el = doc.styles.element
    seen = set()
    while True:
        st = None
        if sid:
            st = styles_el.find(f"{w('style')}[@{w('styleId')}='{sid}']")
        else:
            for cand in styles_el.findall(w("style")):
                if cand.get(w("type")) == "paragraph" and cand.get(w("default")) in ("1", "true", "on"):
                    st = cand
                    break
        if st is None or id(st) in seen:
            return None
        seen.add(id(st))
        jc = st.find(f"{w('pPr')}/{w('jc')}")
        if jc is not None:
            return jc.get(w("val"))
        based = st.find(w("basedOn"))
        if based is None:
            return None
        sid = based.get(w("val"))


def _fix_docx_run(r, where: str, rep: Report) -> None:
    text = _w_text(r)
    if not bidi.has_hebrew(text):
        return
    rpr = r.find(w("rPr"))
    if rpr is None:
        rpr = etree.Element(w("rPr"))
        r.insert(0, rpr)
    done = []
    if rpr.find(w("rtl")) is None:
        _insert_ordered(rpr, etree.Element(w("rtl")), RPR_ORDER, W)
        done.append("rtl")
    for src, twin in (("b", "bCs"), ("i", "iCs"), ("sz", "szCs")):
        s = rpr.find(w(src))
        if s is not None and rpr.find(w(twin)) is None:
            t = etree.Element(w(twin))
            if s.get(w("val")) is not None:
                t.set(w("val"), s.get(w("val")))
            _insert_ordered(rpr, t, RPR_ORDER, W)
            done.append(f"{twin}={s.get(w('val'), 'on')}")
    fonts = rpr.find(w("rFonts"))
    if fonts is not None and not fonts.get(w("cs")):
        latin = fonts.get(w("ascii")) or fonts.get(w("hAnsi"))
        if latin and latin.lower() in HEBREW_CAPABLE_FONTS:
            fonts.set(w("cs"), latin)
            done.append(f"cs font={latin}")
    lang = rpr.find(w("lang"))
    if lang is None:
        lang = etree.Element(w("lang"))
        _insert_ordered(rpr, lang, RPR_ORDER, W)
    if lang.get(w("bidi")) != "he-IL":
        lang.set(w("bidi"), "he-IL")
        done.append("lang bidi=he-IL")
    if done:
        rep.add(where, "run '" + text[:24] + "': " + ", ".join(done))


def repair_docx(src: str, dst: str, section_rtl: bool | None = None) -> Report:
    from docx import Document

    doc = Document(src)
    rep = Report(file=src.rsplit("/", 1)[-1], kind="docx")
    before = _docx_all_text(doc)
    heb_chars = lat_chars = 0
    for part, root in _docx_xml_parts(doc):
        pname = str(part.partname).rsplit("/", 1)[-1]
        in_rtl_table = {p for tbl in root.iter(w("tbl")) if bidi.is_rtl_text(_w_text(tbl)) for p in tbl.iter(w("p"))}
        for n, p in enumerate(root.iter(w("p")), start=1):
            text = _w_text(p)
            if not text.strip():
                continue
            rep.paragraphs_total += 1
            heb_chars += bidi.hebrew_count(text)
            lat_chars += bidi.latin_count(text)
            if not (bidi.is_rtl_text(text) or (p in in_rtl_table and bidi.is_neutral_text(text))):
                continue
            where = f"{pname} paragraph {n} '{text[:30]}'"
            ppr = p.find(w("pPr"))
            if ppr is None:
                ppr = etree.Element(w("pPr"))
                p.insert(0, ppr)
            changed = []
            b = ppr.find(w("bidi"))
            if b is None or b.get(w("val")) in ("0", "false", "off"):
                if b is None:
                    _insert_ordered(ppr, etree.Element(w("bidi")), PPR_ORDER, W)
                else:
                    b.attrib.pop(w("val"), None)
                changed.append("paragraph direction right-to-left")
            jc = ppr.find(w("jc"))
            if jc is not None:
                val = jc.get(w("val"))
                if val in ("right", "end"):
                    jc.set(w("val"), "left")
                    changed.append(f"alignment {val} -> right-hand edge (jc=left, the start of an RTL paragraph)")
            else:
                inherited = _style_alignment(doc, p)
                if inherited in ("right", "end"):
                    j = etree.Element(w("jc"))
                    j.set(w("val"), "left")
                    _insert_ordered(ppr, j, PPR_ORDER, W)
                    changed.append(f"style alignment {inherited} overridden -> right-hand edge")
            if changed:
                rep.paragraphs_rtl += 1
                rep.add(where, "; ".join(changed))
            for k, r in enumerate(p.iter(w("r")), start=1):
                _fix_docx_run(r, f"{where} run {k}", rep)
        for t_no, tbl in enumerate(root.iter(w("tbl")), start=1):
            ttext = _w_text(tbl)
            if bidi.is_rtl_text(ttext):
                tblpr = tbl.find(w("tblPr"))
                if tblpr is None:
                    tblpr = etree.Element(w("tblPr"))
                    tbl.insert(0, tblpr)
                if tblpr.find(w("bidiVisual")) is None:
                    _insert_ordered(tblpr, etree.Element(w("bidiVisual")), TBLPR_ORDER, W)
                    rep.add(f"{pname} table {t_no}", "columns ordered right-to-left (bidiVisual)")
        if hasattr(part, "_hebsvc_root"):
            part._blob = etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)
    make_section_rtl = section_rtl if section_rtl is not None else heb_chars > lat_chars
    if make_section_rtl:
        body = doc.element.body
        for s_no, sect in enumerate(body.iter(w("sectPr")), start=1):
            if sect.find(w("bidi")) is None:
                _insert_ordered(sect, etree.Element(w("bidi")), SECTPR_ORDER, W)
                rep.add(f"section {s_no}", "section direction right-to-left")
    doc.save(dst)
    after = _docx_all_text(Document(dst))
    rep.text_unchanged = before == after
    return rep


# ======================================================================== PPTX

def _a_text(el) -> str:
    return "".join(t.text or "" for t in el.iter(a("t")))


def _iter_shapes(shapes):
    from pptx.shapes.group import GroupShape

    for sh in shapes:
        if isinstance(sh, GroupShape):
            yield from _iter_shapes(sh.shapes)
        else:
            yield sh


def _inherited_algn(slide, shape) -> str | None:
    """Alignment a placeholder paragraph inherits from its layout, then the master."""
    if not getattr(shape, "is_placeholder", False):
        return None
    try:
        idx = shape.placeholder_format.idx
        ptype = str(shape.placeholder_format.type or "")
    except Exception:  # noqa: BLE001 - malformed placeholder: no inheritance
        return None
    layout = slide.slide_layout
    for lph in layout.placeholders:
        if lph.placeholder_format.idx == idx:
            lvl = lph._element.find(f".//{a('lstStyle')}/{a('lvl1pPr')}")
            if lvl is not None and lvl.get("algn"):
                return lvl.get("algn")
            ppr = lph._element.find(f".//{a('p')}/{a('pPr')}")
            if ppr is not None and ppr.get("algn"):
                return ppr.get("algn")
    master = layout.slide_master._element
    style = "titleStyle" if "TITLE" in ptype.upper() else "bodyStyle"
    lvl = master.find(f".//{{{P}}}txStyles/{{{P}}}{style}/{a('lvl1pPr')}")
    if lvl is not None:
        return lvl.get("algn")
    return None


def _fix_pptx_paragraph(p, where: str, rep: Report, inherited: str | None, neutral_rtl: bool = False) -> bool:
    text = _a_text(p)
    if not text.strip():
        return False
    rep.paragraphs_total += 1
    if not (bidi.is_rtl_text(text) or (neutral_rtl and bidi.is_neutral_text(text))):
        return False
    ppr = _get_or_add_first(p, a("pPr"))
    changed = []
    if ppr.get("rtl") != "1":
        ppr.set("rtl", "1")
        changed.append("paragraph direction right-to-left")
    algn = ppr.get("algn")
    effective = algn or inherited or "l"
    if effective == "l":  # centred, justified and distributed text keeps its alignment
        ppr.set("algn", "r")
        changed.append(f"alignment {effective} -> r")
    for k, r in enumerate(p.findall(a("r")), start=1):
        rtext = _a_text(r)
        if not bidi.has_hebrew(rtext):
            continue
        rpr = r.find(a("rPr"))
        if rpr is None:
            rpr = etree.Element(a("rPr"))
            r.insert(0, rpr)
        done = []
        if rpr.get("lang") != "he-IL":
            if rpr.get("lang") and not rpr.get("altLang"):
                rpr.set("altLang", rpr.get("lang"))
            rpr.set("lang", "he-IL")
            done.append("lang=he-IL")
        latin = rpr.find(a("latin"))
        if latin is not None and rpr.find(a("cs")) is None:
            face = latin.get("typeface", "")
            if face.lower() in HEBREW_CAPABLE_FONTS:
                cs = etree.Element(a("cs"))
                cs.set("typeface", face)
                _insert_ordered(rpr, cs, ARPR_ORDER, A)
                done.append(f"cs font={face}")
        if done:
            rep.add(f"{where} run {k}", "'" + rtext[:24] + "': " + ", ".join(done))
    if changed:
        rep.add(where + f" '{text[:30]}'", "; ".join(changed))
        rep.paragraphs_rtl += 1
    return True


def _pptx_all_text(prs) -> list[str]:
    out = []
    for slide in prs.slides:
        for p in slide._element.iter(a("p")):
            out.append(_a_text(p))
        if slide.has_notes_slide:
            for p in slide.notes_slide._element.iter(a("p")):
                out.append(_a_text(p))
    return out


def repair_pptx(src: str, dst: str, notes: bool = True) -> Report:
    from pptx import Presentation

    prs = Presentation(src)
    rep = Report(file=src.rsplit("/", 1)[-1], kind="pptx")
    before = _pptx_all_text(prs)
    for s_no, slide in enumerate(prs.slides, start=1):
        for shape in _iter_shapes(slide.shapes):
            name = f"slide {s_no} shape '{shape.name}'"
            if getattr(shape, "has_text_frame", False) and shape.has_text_frame:
                inh = _inherited_algn(slide, shape)
                for n, p in enumerate(shape.text_frame._txBody.findall(a("p")), start=1):
                    _fix_pptx_paragraph(p, f"{name} paragraph {n}", rep, inh)
            if getattr(shape, "has_table", False) and shape.has_table:
                tbl = shape.table._tbl
                tbl_rtl = bidi.is_rtl_text(_a_text(tbl))
                for r_no, tr in enumerate(tbl.findall(a("tr")), start=1):
                    for c_no, tc in enumerate(tr.findall(a("tc")), start=1):
                        for n, p in enumerate(tc.iter(a("p")), start=1):
                            _fix_pptx_paragraph(p, f"{name} cell r{r_no}c{c_no} paragraph {n}", rep, None, tbl_rtl)
                if tbl_rtl:
                    tblpr = tbl.find(a("tblPr"))
                    if tblpr is None:
                        tblpr = etree.Element(a("tblPr"))
                        tbl.insert(0, tblpr)
                    if tblpr.get("rtl") != "1":
                        tblpr.set("rtl", "1")
                        rep.add(name, "table columns ordered right-to-left (rtl=1)")
        if notes and slide.has_notes_slide:
            for n, p in enumerate(slide.notes_slide._element.iter(a("p")), start=1):
                _fix_pptx_paragraph(p, f"slide {s_no} notes paragraph {n}", rep, None)
    prs.save(dst)
    rep.text_unchanged = before == _pptx_all_text(Presentation(dst))
    return rep


def repair(src: str, dst: str) -> Report:
    low = src.lower()
    if low.endswith(".docx"):
        return repair_docx(src, dst)
    if low.endswith(".pptx"):
        return repair_pptx(src, dst)
    raise ValueError("only .docx and .pptx are supported (save .doc / .ppt in the new format first)")


def direction_summary(path: str) -> dict:
    """Count Hebrew paragraphs and how many of them are marked right-to-left (for checks)."""
    out = {"hebrew_paragraphs": 0, "rtl_paragraphs": 0, "hebrew_runs": 0, "rtl_runs": 0}
    if path.lower().endswith(".docx"):
        from docx import Document
        doc = Document(path)
        for _part, root in _docx_xml_parts(doc):
            for p in root.iter(w("p")):
                t = _w_text(p)
                if bidi.is_rtl_text(t):
                    out["hebrew_paragraphs"] += 1
                    b = p.find(f"{w('pPr')}/{w('bidi')}")
                    if b is not None and b.get(w("val")) not in ("0", "false", "off"):
                        out["rtl_paragraphs"] += 1
                    for r in p.iter(w("r")):
                        if bidi.has_hebrew(_w_text(r)):
                            out["hebrew_runs"] += 1
                            if r.find(f"{w('rPr')}/{w('rtl')}") is not None:
                                out["rtl_runs"] += 1
    else:
        from pptx import Presentation
        prs = Presentation(path)
        for slide in prs.slides:
            for p in slide._element.iter(a("p")):
                if bidi.is_rtl_text(_a_text(p)):
                    out["hebrew_paragraphs"] += 1
                    ppr = p.find(a("pPr"))
                    if ppr is not None and ppr.get("rtl") == "1":
                        out["rtl_paragraphs"] += 1
    return out


__all__ = ["repair", "repair_docx", "repair_pptx", "direction_summary", "Report"]
