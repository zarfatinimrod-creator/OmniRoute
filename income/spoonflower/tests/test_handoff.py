import os
import shutil
import sys
import tempfile
import unittest
import zipfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sfpatterns import collections as K  # noqa: E402
from sfpatterns import handoff as HO  # noqa: E402
from sfpatterns import plan as P  # noqa: E402


def read(path):
    with open(path, "rb") as fh:
        return fh.read()


def fixture():
    app = [c.filename(f) for c, f in K.application_designs()]
    others = [c.filename(f) for c, f in K.designs() if c.filename(f) not in app]
    rows = []
    for c, f in K.designs():
        rows.append(
            {
                "file": c.filename(f),
                "collection": c.motif,
                "title": "%s - <Ground> & Ink" % c.motif,
                "description": "%s in flat color." % c.motif,
                "tags": list(c.tags_for(f)),
            }
        )
    return rows, P.upload_plan(app, others)


class PasteCards(unittest.TestCase):
    def test_cards_follow_upload_order_with_one_block_per_field(self):
        rows, plan_rows = fixture()
        text = HO.paste_cards_md(rows, plan_rows)
        order = [f for _, _, files, _ in HO.uploads(plan_rows) for f in files]
        positions = [text.index("### %d. %s" % (i, f)) for i, f in enumerate(order, 1)]
        self.assertEqual(positions, sorted(positions))
        self.assertEqual(text.count("```text"), 3 * len(rows))
        self.assertIn(HO.TAGS_NOTE, text)
        first = rows[[r["file"] for r in rows].index(order[0])]
        self.assertIn("```text\n%s\n```" % ", ".join(first["tags"]), text)


class Zips(unittest.TestCase):
    def setUp(self):
        self.out = tempfile.mkdtemp()
        rows, self.plan = fixture()
        os.makedirs(os.path.join(self.out, "tiles"))
        os.makedirs(os.path.join(self.out, "previews"))
        for r in rows:
            for p in ("tiles/" + r["file"], "previews/%s-3x3.png" % r["file"][:-4]):
                with open(os.path.join(self.out, p), "wb") as fh:
                    fh.write(b"png " + p.encode())
        for d in HO.DOCS:
            with open(os.path.join(self.out, d), "w") as fh:
                fh.write(d)

    def tearDown(self):
        shutil.rmtree(self.out, ignore_errors=True)

    def test_zips_follow_the_parts_same_bytes_every_time(self):
        made = HO.write_zips(self.out, self.plan)
        self.assertEqual([m[0] for m in made], [n for n, _, _ in P.zip_parts(self.plan)])
        first = {m[0]: read(os.path.join(self.out, "handoff", m[0])) for m in made}
        HO.write_zips(self.out, self.plan)
        for name, data in first.items():
            self.assertEqual(read(os.path.join(self.out, "handoff", name)), data, name)
        name, _, files, _ = made[0]
        with zipfile.ZipFile(os.path.join(self.out, "handoff", name)) as zf:
            names = set(zf.namelist())
            self.assertEqual(zf.read("tiles/" + files[0]), b"png tiles/" + files[0].encode())
        self.assertEqual(
            names,
            {"tiles/" + f for f in files} | {"previews/%s-3x3.png" % f[:-4] for f in files} | set(HO.DOCS),
        )

    def test_a_part_over_the_limit_is_refused(self):
        with self.assertRaises(ValueError):
            HO.write_zips(self.out, self.plan, part_max=10)


class Page(unittest.TestCase):
    def test_page_escapes_text_and_names_every_file(self):
        rows, plan_rows = fixture()
        made = [(n, u, f, 1000) for n, u, f in P.zip_parts(plan_rows)]
        page = HO.page_html(rows, plan_rows, made)
        self.assertIn("&lt;Ground&gt; &amp; Ink", page)
        self.assertNotIn("<Ground>", page)
        for r in rows:
            self.assertIn('data-save="tiles/%s"' % r["file"], page)
        for name, _, _, _ in made:
            self.assertIn(name, page)
            self.assertNotIn('data-save="handoff/%s"' % name, page)  # an Artifact cannot serve a zip
        self.assertNotIn('class="btn"', page)  # no folder link without a URL
        self.assertEqual(page.count('class="copy"'), 3 * len(rows))

    def test_folder_link_is_https_only_and_escaped(self):
        rows, plan_rows = fixture()
        made = [(n, u, f, 1000) for n, u, f in P.zip_parts(plan_rows)]
        page = HO.page_html(rows, plan_rows, made, 'https://example.org/f?a=1&b="2"')
        self.assertIn('href="https://example.org/f?a=1&amp;b=&quot;2&quot;"', page)
        self.assertNotIn('class="btn"', HO.page_html(rows, plan_rows, made, "javascript:alert(1)"))


class Touching(unittest.TestCase):
    def test_pairs_count_across_the_tile_edge(self):
        from shapely.geometry import Point

        from sfpatterns.generators import touching_pairs

        a = Point(5, 50).buffer(10)  # pokes out of the left edge
        b = Point(95, 50).buffer(10)  # pokes out of the right edge: they meet on the torus
        c = Point(50, 50).buffer(10)
        self.assertEqual(touching_pairs([a, c], 100, 100), 0)
        self.assertEqual(touching_pairs([a, b, c], 100, 100), 1)
        self.assertEqual(touching_pairs([a, c], 100, 100, gap=30), 1)  # 25 apart


if __name__ == "__main__":
    unittest.main()
