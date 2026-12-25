"""Help.pdf: one page per pack with the contents, sizes, palette, how to use a seamless tile and
the software the files were checked in. Written with reportlab in the PDF base font Helvetica
(no font file is embedded)."""

from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas

from . import colour

CHECKED = [
    "Chromium 153 (web browser engine): every JPG, PNG and SVG opens, and each tile joins",
    "without a visible seam in a 2 x 2 repeat test.",
    "Inkscape 1.2.2: every SVG opens and matches its PNG tile.",
]
NOT_TESTED = ("Not tested by the maker: Adobe Photoshop, Adobe Illustrator, Affinity, Procreate, "
              "Canva and any other program.")
STEPS = [
    "Pick a format: SVG for vector work at any size, JPG for print, PNG for screens.",
    "Set the tile as a pattern or fill in your program, or place copies edge to edge in a grid.",
    "Keep every copy the same size and leave no gap or overlap: the edges join without a seam.",
    "To change the size of the pattern, scale the whole fill, not single copies.",
    "A JPG tile prints a 12 x 12 in repeat at 300 DPI. Scale it down for a smaller repeat.",
]
HONEST = ("Drawn by original code written with an AI coding assistant; no image-generation model.")


def help_lines(pack, designs, bases):
    """Every text line on the page (also used by the spelling check)."""
    lines = ["%s - seamless patterns" % pack.name, "12 seamless pattern tiles in three formats."]
    for rec, b in zip(designs, bases):
        lines.append("%02d  %s  (%s)" % (rec["index"], rec["name"], b))
    lines += [
        "JPG/  12 files, 3600 x 3600 px, 300 DPI (12 x 12 in), sRGB",
        "PNG/  12 files, 1200 x 1200 px, 300 DPI (4 x 4 in), sRGB",
        "SVG/  12 vector tiles, open at 1200 x 1200 px, scale to any size",
    ]
    lines += ["%s  %s" % (n, h) for n, h in pack.palette.items()]
    lines += STEPS + CHECKED + [NOT_TESTED, HONEST,
                                "Use of these files follows the licence chosen at purchase."]
    return lines


def write_help(pack, designs, path, bases):
    W, H = letter
    c = canvas.Canvas(path, pagesize=letter, invariant=1)
    c.setTitle("%s - Help" % pack.name)
    c.setAuthor("")
    c.setSubject("Seamless pattern pack help")
    ink = HexColor("#222222")
    soft = HexColor("#666666")
    m = 50
    y = H - 64
    c.setFillColor(ink)
    c.setFont("Helvetica-Bold", 22)
    c.drawString(m, y, "%s - seamless patterns" % pack.name)
    y -= 20
    c.setFont("Helvetica", 10.5)
    c.setFillColor(soft)
    c.drawString(m, y, "12 seamless pattern tiles in three formats.")
    y -= 30

    def head(text, yy):
        c.setFillColor(ink)
        c.setFont("Helvetica-Bold", 12)
        c.drawString(m, yy, text)
        return yy - 16

    y = head("Contents", y)
    c.setFont("Helvetica", 9)
    col_w = (W - 2 * m) / 2
    for k, (rec, b) in enumerate(zip(designs, bases)):
        x = m + (k // 6) * col_w
        yy = y - (k % 6) * 13
        c.setFillColor(ink)
        c.drawString(x, yy, "%02d  %s" % (rec["index"], rec["name"]))
        c.setFillColor(soft)
        c.drawString(x + 120, yy, b)
    y -= 6 * 13 + 14

    y = head("Files and sizes", y)
    c.setFont("Helvetica", 9.5)
    c.setFillColor(ink)
    for line in [
        "JPG/   12 files, 3600 x 3600 px, 300 DPI (12 x 12 in), sRGB",
        "PNG/   12 files, 1200 x 1200 px, 300 DPI (4 x 4 in), sRGB",
        "SVG/   12 vector tiles, open at 1200 x 1200 px, scale to any size",
    ]:
        c.drawString(m, y, line)
        y -= 13
    y -= 12

    y = head("Palette", y)
    sw = (W - 2 * m) / 4
    for k, (name, hexcode) in enumerate(pack.palette.items()):
        x = m + (k % 4) * sw
        yy = y - (k // 4) * 34 - 22
        c.setFillColor(HexColor(hexcode))
        c.setStrokeColor(HexColor("#999999") if colour.lightness(hexcode) > 90 else HexColor(hexcode))
        c.rect(x, yy, 24, 24, fill=1, stroke=1)
        c.setFillColor(ink)
        c.setFont("Helvetica", 9)
        c.drawString(x + 30, yy + 13, name)
        c.setFillColor(soft)
        c.drawString(x + 30, yy + 2, hexcode.upper())
    y -= 2 * 34 + 20

    y = head("How to use a seamless tile", y)
    c.setFont("Helvetica", 9.5)
    c.setFillColor(ink)
    for k, s in enumerate(STEPS, 1):
        c.drawString(m, y, "%d.  %s" % (k, s))
        y -= 14
    y -= 12

    y = head("Software the files were checked in", y)
    c.setFont("Helvetica", 9.5)
    for s in CHECKED:
        c.drawString(m, y, s)
        y -= 13
    c.setFillColor(soft)
    c.drawString(m, y, NOT_TESTED)
    y -= 26

    c.setFillColor(soft)
    c.setFont("Helvetica", 8.5)
    c.drawString(m, 52, HONEST)
    c.drawString(m, 40, "Use of these files follows the licence chosen at purchase.")
    c.showPage()
    c.save()
    return path
