"""The build steps shared by build.py and verify.py (which rebuilds to test determinism)."""
import hashlib
import io

from . import epub, xhtml

EPUB_FONT = "easy-hebrew-stories-a1.epub"
EPUB_NOFONT = "easy-hebrew-stories-a1-nofont.epub"


def make_epubs(book, author, font_bytes, ofl, checked=False, he_line_height="",
               cover_jpeg=None):
    """{file name: EPUB bytes} for the embedded-font build and the no-font build."""
    out = {}
    for name, with_font in ((EPUB_FONT, True), (EPUB_NOFONT, False)):
        ctx = xhtml.Context(book, author, font=with_font, ofl=ofl if with_font else "",
                            checked=checked, he_line_height=he_line_height)
        buf = io.BytesIO()
        epub.write(buf, epub.files(ctx, font_bytes if with_font else None, cover_jpeg))
        out[name] = buf.getvalue()
    return out


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()
