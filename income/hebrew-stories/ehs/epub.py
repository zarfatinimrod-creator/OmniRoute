"""EPUB 3 packaging with the standard library only (no EbookLib: it is AGPL-3.0).

The zip is deterministic: `mimetype` first and stored, then every other file in a fixed
order with a fixed timestamp, so the same inputs give the same bytes (and SHA-256).
"""
import uuid
import zipfile
from xml.sax.saxutils import escape

from . import SERIES, TITLE, VOLUME, fonts, xhtml

FIXED_DATE = (2026, 12, 6, 0, 0, 0)
MODIFIED = "2026-12-06T00:00:00Z"
CONTAINER = """<?xml version="1.0" encoding="utf-8"?>
<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">
<rootfiles>
<rootfile full-path="EPUB/package.opf" media-type="application/oebps-package+xml"/>
</rootfiles>
</container>
"""


def book_uuid(title=TITLE, volume=VOLUME):
    """uuid5 of title and volume: a rebuild keeps the same identifier."""
    return str(uuid.uuid5(uuid.NAMESPACE_URL, "easy-hebrew-stories:%s:%d" % (title, volume)))


def esc(text):
    return escape(text, {'"': "&quot;"})


def opf(ctx, page_list, extra_items, modified=MODIFIED, cover=False):
    """package.opf: metadata (English, uuid, series), manifest and spine."""
    ident = book_uuid()
    items = ['<item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" '
             'properties="nav"/>',
             '<item id="ncx" href="toc.ncx" media-type="application/x-dtbncx+xml"/>',
             '<item id="css" href="css/style.css" media-type="text/css"/>']
    for href, ident_item, _ in page_list:
        items.append('<item id="%s" href="text/%s" media-type="application/xhtml+xml"/>'
                     % (ident_item, href))
    for href, ident_item, media, props in extra_items:
        prop = ' properties="%s"' % props if props else ""
        items.append('<item id="%s" href="%s" media-type="%s"%s/>' % (ident_item, href, media,
                                                                    prop))
    spine = "\n".join('<itemref idref="%s"/>' % i for _, i, _ in page_list)
    cover_meta = '\n<meta name="cover" content="cover-image"/>' if cover else ""
    return """<?xml version="1.0" encoding="utf-8"?>
<package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="bookid" xml:lang="en">
<metadata xmlns:dc="http://purl.org/dc/elements/1.1/">
<dc:identifier id="bookid">urn:uuid:%s</dc:identifier>
<dc:title>%s</dc:title>
<dc:creator>%s</dc:creator>
<dc:language>en</dc:language>
<dc:subject>Hebrew language -- Readers</dc:subject>
<meta property="dcterms:modified">%s</meta>
<meta property="belongs-to-collection" id="series">%s</meta>
<meta refines="#series" property="collection-type">series</meta>
<meta refines="#series" property="group-position">%d</meta>%s
</metadata>
<manifest>
%s
</manifest>
<spine toc="ncx">
%s
</spine>
</package>
""" % (ident, esc(TITLE), esc(ctx.author), modified, esc(SERIES), VOLUME, cover_meta,
       "\n".join(items), spine)


def nav_doc(ctx):
    """nav.xhtml: the toc nav (two levels) and the landmarks."""
    lines = []
    for label, href, children in xhtml.nav_tree(ctx):
        if children:
            sub = "\n".join('<li><a href="text/%s">%s</a></li>' % (h, esc(l)) for l, h in children)
            lines.append('<li><a href="text/%s">%s</a>\n<ol>\n%s\n</ol></li>' % (href, esc(label),
                                                                                sub))
        else:
            lines.append('<li><a href="text/%s">%s</a></li>' % (href, esc(label)))
    body = """<nav epub:type="toc" id="toc">
<h1>Contents</h1>
<ol>
%s
</ol>
</nav>
<nav epub:type="landmarks" id="landmarks" hidden="">
<h2>Landmarks</h2>
<ol>
<li><a epub:type="toc" href="text/toc.xhtml">Contents</a></li>
<li><a epub:type="bodymatter" href="text/%s">%s</a></li>
</ol>
</nav>""" % ("\n".join(lines), xhtml.story_file(0),
              esc(xhtml.story_heading(0, ctx.book.stories[0])))
    return ('<?xml version="1.0" encoding="utf-8"?>\n<!DOCTYPE html>\n'
            '<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops" '
            'lang="en" xml:lang="en">\n<head>\n<meta charset="utf-8"/>\n<title>Contents</title>\n'
            '</head>\n<body>\n%s\n</body>\n</html>\n' % body)


def ncx_doc(ctx):
    """toc.ncx in the same order as the nav."""
    counter = [0]

    def point(label, href, children=()):
        counter[0] += 1
        n = counter[0]          # a parent takes its play order before its children
        inner = "".join(point(l, h) for l, h in children)
        return ('<navPoint id="np%d" playOrder="%d"><navLabel><text>%s</text></navLabel>'
                '<content src="text/%s"/>%s</navPoint>' % (n, n, esc(label), href, inner))

    points = [point(label, href, children) for label, href, children in xhtml.nav_tree(ctx)]
    return """<?xml version="1.0" encoding="utf-8"?>
<ncx xmlns="http://www.daisy.org/z3986/2005/ncx/" version="2005-1" xml:lang="en">
<head>
<meta name="dtb:uid" content="urn:uuid:%s"/>
<meta name="dtb:depth" content="2"/>
<meta name="dtb:totalPageCount" content="0"/>
<meta name="dtb:maxPageNumber" content="0"/>
</head>
<docTitle><text>%s</text></docTitle>
<navMap>
%s
</navMap>
</ncx>
""" % (book_uuid(), esc(TITLE), "\n".join(points))


def files(ctx, font_bytes=None, cover_jpeg=None, modified=MODIFIED):
    """[(path in the zip, bytes)] of the whole book, in zip order (mimetype first)."""
    page_list = xhtml.pages(ctx)
    extra = []
    out = [("mimetype", b"application/epub+zip"),
           ("META-INF/container.xml", CONTAINER.encode("utf-8"))]
    payload = [("EPUB/css/style.css", xhtml.stylesheet(ctx).encode("utf-8"))]
    if ctx.font:
        for weight in fonts.WEIGHTS:
            name = fonts.font_file_name(weight)
            extra.append(("fonts/" + name, "font%d" % weight, "font/ttf", ""))
            payload.append(("EPUB/fonts/" + name, font_bytes[weight]))
        extra.append(("fonts/OFL.txt", "ofl", "text/plain", ""))
        payload.append(("EPUB/fonts/OFL.txt", ctx.ofl.encode("utf-8")))
    if cover_jpeg:
        extra.append(("images/cover.jpg", "cover-image", "image/jpeg", "cover-image"))
        payload.append(("EPUB/images/cover.jpg", cover_jpeg))
    out.append(("EPUB/package.opf", opf(ctx, page_list, extra, modified,
                                        cover=bool(cover_jpeg)).encode("utf-8")))
    out.append(("EPUB/nav.xhtml", nav_doc(ctx).encode("utf-8")))
    out.append(("EPUB/toc.ncx", ncx_doc(ctx).encode("utf-8")))
    out += payload
    out += [("EPUB/text/" + href, doc.encode("utf-8")) for href, _, doc in page_list]
    return out


def write(path, entries):
    """Write a deterministic EPUB zip from [(name, bytes)]; mimetype must come first."""
    if not entries or entries[0][0] != "mimetype":
        raise ValueError("mimetype must be the first entry")
    with zipfile.ZipFile(path, "w") as zf:
        for n, (name, data) in enumerate(entries):
            info = zipfile.ZipInfo(name, date_time=FIXED_DATE)
            info.compress_type = zipfile.ZIP_STORED if n == 0 else zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            info.create_system = 3
            zf.writestr(info, data, compresslevel=None if n == 0 else 9)
