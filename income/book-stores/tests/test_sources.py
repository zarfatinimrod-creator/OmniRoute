"""Which generator made an output folder, and whether its paperbacks have changed since:
the record in build-info.json and the verify checks that read it. Temporary folders only."""
import json
import os
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from bookstores import pkg, verify  # noqa: E402


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(text)


def fake_generator(folder):
    for name in ("__init__", "books", "kdp", "layout", "pdf_cover", "pdf_interior", "registry"):
        write(os.path.join(folder, "puzzlebooks", name + ".py"), "VALUE = %r\n" % name)
    write(os.path.join(folder, "books", "a.json"), "{}\n")
    return folder


FILES = ["books/a.json", "puzzlebooks/kdp.py", "puzzlebooks/pdf_interior.py"]


class FingerprintTest(unittest.TestCase):
    def test_edits_to_the_files_the_build_ran_on_move_it(self):
        with tempfile.TemporaryDirectory() as tmp:
            gen = fake_generator(os.path.join(tmp, "gen"))
            first = pkg.fingerprint(gen, FILES)
            write(os.path.join(gen, "puzzlebooks", "pdf_interior.py"), "VALUE = 'changed'\n")
            second = pkg.fingerprint(gen, FILES)
            self.assertNotEqual(second, first)
            write(os.path.join(gen, "books", "a.json"), '{"width": 1}\n')
            third = pkg.fingerprint(gen, FILES)
            self.assertNotEqual(third, second)
            os.remove(os.path.join(gen, "puzzlebooks", "kdp.py"))
            self.assertNotEqual(pkg.fingerprint(gen, FILES), third)

    def test_edits_elsewhere_do_not(self):
        with tempfile.TemporaryDirectory() as tmp:
            gen = fake_generator(os.path.join(tmp, "gen"))
            first = pkg.fingerprint(gen, FILES)
            write(os.path.join(gen, "puzzlebooks", "handover.py"), "VALUE = 'a KDP handover edit'\n")
            write(os.path.join(gen, "puzzlebooks", "__pycache__", "kdp.cpython-313.pyc"), "x")
            self.assertEqual(pkg.fingerprint(gen, FILES), first)

    def test_only_the_repository_generator_counts_as_kept(self):
        self.assertTrue(pkg.is_repository(pkg.DEFAULT_PKG))
        self.assertTrue(pkg.is_repository(pkg.DEFAULT_PKG + os.sep))
        with tempfile.TemporaryDirectory() as tmp:
            self.assertFalse(pkg.is_repository(fake_generator(os.path.join(tmp, "puzzle-books"))))


class LoadTest(unittest.TestCase):
    def test_loading_writes_nothing_into_the_generator(self):
        with tempfile.TemporaryDirectory() as tmp:
            gen = fake_generator(os.path.join(tmp, "gen"))
            before = sorted(os.path.relpath(os.path.join(r, f), gen)
                            for r, _, fs in os.walk(gen) for f in fs)
            saved = {k: v for k, v in sys.modules.items() if k.split(".")[0] == "puzzlebooks"}
            for k in saved:
                del sys.modules[k]
            write(os.path.join(gen, "puzzlebooks", "handover.py"), "VALUE = 'never loaded'\n")
            write(os.path.join(gen, "puzzlebooks", "blocklist.rot13.txt"), "ebg\n")
            before.append("puzzlebooks/blocklist.rot13.txt")
            before.append("puzzlebooks/handover.py")
            before.sort()
            try:
                mods = pkg.load(gen)
                self.assertEqual(mods["kdp"].VALUE, "kdp")
                files = pkg.code_files(mods)
            finally:
                for k in [k for k in sys.modules if k.split(".")[0] == "puzzlebooks"]:
                    del sys.modules[k]
                sys.modules.update(saved)
                sys.path.remove(os.path.abspath(gen))
                pkg._loaded.pop(os.path.abspath(gen), None)
            after = sorted(os.path.relpath(os.path.join(r, f), gen)
                           for r, _, fs in os.walk(gen) for f in fs)
            self.assertEqual(after, before)
            self.assertEqual(files, ["books/a.json", "puzzlebooks/__init__.py", "puzzlebooks/blocklist.rot13.txt",
                                     "puzzlebooks/books.py", "puzzlebooks/kdp.py", "puzzlebooks/layout.py",
                                     "puzzlebooks/pdf_cover.py", "puzzlebooks/pdf_interior.py",
                                     "puzzlebooks/registry.py"])


class SourcesCheckTest(unittest.TestCase):
    """verify.check_sources on a fake output folder with one book (an imposed printable)."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = self.tmp.name
        self.gen = fake_generator(os.path.join(root, "repo", "puzzle-books"))
        self.copy = fake_generator(os.path.join(root, "copy", "pkgmix"))
        self.pbs = os.path.join(root, "paperbacks")
        rec = {"folder": self.pbs}
        for name, key in verify.SOURCE_FILES:
            path = os.path.join(self.pbs, "birdwatcher", name)
            write(path, name)
            rec[key] = pkg.sha256(path)
        self.out = os.path.join(root, "out")
        write(os.path.join(self.out, "printables", "birdwatcher", "build-info.json"),
              json.dumps({"method": "impose", "editions": {}}))
        self.info = {"books": ["birdwatcher"], "inputs": {"birdwatcher": rec},
                     "generator": {"path": self.gen, "repository": True, "code_files": FILES,
                                   "sources_sha256": pkg.fingerprint(self.gen, FILES)}}
        self.patch = mock.patch.object(pkg, "DEFAULT_PKG", self.gen)
        self.patch.start()

    def tearDown(self):
        self.patch.stop()
        self.tmp.cleanup()

    def rows(self, info):
        rep = verify.Report()
        verify.check_sources(rep, self.out, info)
        return rep.rows

    def test_repository_generator_and_unchanged_paperbacks_pass(self):
        self.assertEqual([ok for _, ok, _ in self.rows(self.info)], [True, True])

    def test_the_pass_detail_ends_with_the_paperback_folder(self):
        _, (_, ok, detail) = self.rows(self.info)
        self.assertTrue(ok)
        self.assertTrue(detail.endswith("as built from %s/paperbacks" % os.path.basename(self.tmp.name)))
        self.assertNotIn(self.tmp.name, detail)

    def test_a_copy_of_the_generator_is_a_dry_run(self):
        info = dict(self.info, generator={"path": self.copy, "repository": False, "code_files": FILES,
                                          "sources_sha256": pkg.fingerprint(self.copy, FILES)})
        (_, ok, detail), _ = self.rows(info)
        self.assertFalse(ok)
        self.assertIn("a copy of the generator (pkgmix)", detail)

    def test_no_record_fails(self):
        info = {k: v for k, v in self.info.items() if k != "generator"}
        self.assertFalse(self.rows(info)[0][1])

    def test_changed_generator_code_fails(self):
        write(os.path.join(self.gen, "puzzlebooks", "pdf_interior.py"), "VALUE = 'new width'\n")
        (_, ok, detail), _ = self.rows(self.info)
        self.assertFalse(ok)
        self.assertIn("changed since the build", detail)

    def test_an_edit_to_a_module_the_build_never_loads_passes(self):
        write(os.path.join(self.gen, "puzzlebooks", "handover.py"), "VALUE = 'KDP handover text'\n")
        self.assertTrue(self.rows(self.info)[0][1])

    def test_a_paperback_changed_in_its_own_folder_fails(self):
        write(os.path.join(self.pbs, "birdwatcher", "interior.pdf"), "changed in place")
        _, (_, ok, detail) = self.rows(self.info)
        self.assertFalse(ok)
        self.assertIn("birdwatcher/interior.pdf", detail)


class AiImagesCheckTest(unittest.TestCase):
    def check(self, images_answer, settings):
        with tempfile.TemporaryDirectory() as tmp:
            pbs, out = os.path.join(tmp, "pb"), os.path.join(tmp, "out")
            write(os.path.join(pbs, "birdwatcher", "metadata.json"),
                  json.dumps({"ai_disclosure": {"images": images_answer}}))
            from bookstores import config
            page = {"store_key": "itch", "product": "birdwatcher-printable", "settings": settings,
                    "paste": [["Description", "Words.\n\n" + config.AI_LINES["birds"]]]}
            write(os.path.join(out, "stores", "itch", "birdwatcher-printable", "page.json"), json.dumps(page))
            rep = verify.Report()
            verify.check_ai_images(rep, out, {"books": ["birdwatcher"],
                                              "inputs": {"birdwatcher": {"folder": pbs}}})
            return rep.rows[0][1]

    def test_itch_must_declare_images_when_kdp_does(self):
        self.assertTrue(self.check("Yes. AI-generated: the cover's swallow design",
                                   ["AI disclosure: yes, AI-generated text and images"]))
        self.assertFalse(self.check("Yes. AI-generated: the cover's swallow design",
                                    ["AI disclosure: yes, AI-generated text"]))
        self.assertTrue(self.check("No. The cover and every drawing", ["AI disclosure: yes, AI-generated text"]))


if __name__ == "__main__":
    unittest.main()
