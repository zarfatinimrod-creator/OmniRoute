"""EPUB skeleton (mimetype first, nav, NCX order = nav order) and determinism."""
import io
import os
import sys
import unittest
import xml.etree.ElementTree as ET
import zipfile

from helpers import CODE, fixture_book

from ehs import epub, pipeline, xhtml

sys.path.insert(0, CODE)
import verify  # noqa: E402  (its nav/NCX readers are what the acceptance check uses)

FONTS = {400: b"regular-font-bytes", 700: b"bold-font-bytes"}
OFL = "Copyright 2022 The Noto Project Authors\n\nSIL OPEN FONT LICENSE"


def build(author="Test Author"):
    return pipeline.make_epubs(fixture_book(), author, FONTS, OFL)


class SkeletonTest(unittest.TestCase):
    def test_mimetype_first_and_stored(self):
        for name, data in build().items():
            zf = zipfile.ZipFile(io.BytesIO(data))
            first = zf.infolist()[0]
            self.assertEqual(first.filename, "mimetype", name)
            self.assertEqual(first.compress_type, zipfile.ZIP_STORED)
            self.assertEqual(zf.read("mimetype"), b"application/epub+zip")
            self.assertEqual(data[30:38], b"mimetype")

    def test_nav_and_ncx(self):
        zf = zipfile.ZipFile(io.BytesIO(build()[pipeline.EPUB_NOFONT]))
        opf = zf.read("EPUB/package.opf").decode("utf-8")
        self.assertIn('properties="nav"', opf)
        self.assertIn('<spine toc="ncx">', opf)
        self.assertNotIn("page-progression-direction", opf)
        self.assertIn("<dc:language>en</dc:language>", opf)
        self.assertIn('property="group-position">1<', opf)
        entries, depth = verify.nav_entries(ET.fromstring(zf.read("EPUB/nav.xhtml")))
        self.assertLessEqual(depth, 2)
        ncx = ET.fromstring(zf.read("EPUB/toc.ncx"))
        points = [("".join(p.find(verify.NCX + "navLabel").itertext()).strip(),
                   p.find(verify.NCX + "content").get("src"))
                  for p in ncx.iter(verify.NCX + "navPoint")]
        self.assertEqual(points, [(label, href) for label, href, _ in entries])
        self.assertIn(("Story 1: A Horse", "text/s01.xhtml", 1), entries)
        self.assertIn(("Glossary", "text/s01.xhtml#glossary", 2), entries)

    def test_font_files_only_in_the_font_build(self):
        books = build()
        font = zipfile.ZipFile(io.BytesIO(books[pipeline.EPUB_FONT])).namelist()
        nofont = zipfile.ZipFile(io.BytesIO(books[pipeline.EPUB_NOFONT])).namelist()
        self.assertIn("EPUB/fonts/OFL.txt", font)
        self.assertEqual(sum(n.endswith(".ttf") for n in font), 2)
        self.assertFalse(any("fonts/" in n for n in nofont))

    def test_write_refuses_mimetype_not_first(self):
        with self.assertRaises(ValueError):
            epub.write(io.BytesIO(), [("EPUB/package.opf", b"x"), ("mimetype", b"y")])

    def test_identifier_is_stable_uuid5(self):
        self.assertEqual(epub.book_uuid(), epub.book_uuid())
        self.assertNotEqual(epub.book_uuid(volume=1), epub.book_uuid(volume=2))


class DeterminismTest(unittest.TestCase):
    def test_two_builds_are_byte_identical(self):
        a, b = build(), build()
        for name in a:
            self.assertEqual(pipeline.sha256_bytes(a[name]), pipeline.sha256_bytes(b[name]))

    def test_inputs_change_the_bytes(self):
        self.assertNotEqual(build()[pipeline.EPUB_FONT], build("Other Author")[pipeline.EPUB_FONT])

    def test_fixed_zip_dates(self):
        zf = zipfile.ZipFile(io.BytesIO(build()[pipeline.EPUB_FONT]))
        self.assertEqual({i.date_time for i in zf.infolist()}, {epub.FIXED_DATE})

    def test_direction_inside_the_package(self):
        zf = zipfile.ZipFile(io.BytesIO(build()[pipeline.EPUB_FONT]))
        for n in zf.namelist():
            if n.endswith(".xhtml"):
                self.assertEqual(xhtml.direction_problems(zf.read(n).decode("utf-8")), [], n)


if __name__ == "__main__":
    unittest.main()
