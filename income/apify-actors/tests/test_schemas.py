"""The .actor files of both Actors: valid JSON, files that exist, Store text sizes,
prefills that pass their own schema and the core's checks, dataset rows that match
the dataset schema, and READMEs that agree with the schemas and prices."""
import json
import os
import re
import unittest

import helpers

TYPES = {"string": str, "integer": int, "number": (int, float), "boolean": bool,
         "array": list, "object": dict, "null": type(None)}
EDITORS = {"string": {"textfield", "textarea", "select", "hidden", "datepicker", "javascript",
                      "python", "json"},
           "integer": {"number", "hidden"}, "number": {"number", "hidden"},
           "boolean": {"checkbox", "hidden"},
           "array": {"json", "stringList", "requestListSources", "pseudoUrls", "globs",
                     "keyValue", "hidden", "select", "schemaBased"},
           "object": {"json", "proxy", "hidden", "schemaBased"}}
ACTORS = [("kdp-cover-template", helpers.cover_actor), ("puzzle-book-interior",
                                                        helpers.interior_actor)]


def load(actor, name):
    with open(os.path.join(helpers.ACTORS_DIR, actor, ".actor", name), encoding="utf-8") as h:
        return json.load(h)


def type_ok(value, kinds):
    kinds = kinds if isinstance(kinds, list) else [kinds]
    for kind in kinds:
        if kind in ("integer", "number") and isinstance(value, bool):
            continue
        if isinstance(value, TYPES[kind]):
            return True
    return False


def input_problems(prop, value):
    """Why `value` breaks the input-schema property `prop` (the rules Apify applies)."""
    out = []
    if not type_ok(value, prop["type"]):
        out.append("type")
    if "enum" in prop and value not in prop["enum"]:
        out.append("enum")
    if "minimum" in prop and value < prop["minimum"]:
        out.append("minimum")
    if "maximum" in prop and value > prop["maximum"]:
        out.append("maximum")
    if "maxLength" in prop and len(value) > prop["maxLength"]:
        out.append("maxLength")
    if "minItems" in prop and len(value) < prop["minItems"]:
        out.append("minItems")
    if "maxItems" in prop and len(value) > prop["maxItems"]:
        out.append("maxItems")
    return out


def prefill_input(actor):
    props = load(actor, "input_schema.json")["properties"]
    return {k: p["prefill"] for k, p in props.items() if "prefill" in p}


class ActorFiles(unittest.TestCase):
    def test_actor_json(self):
        for actor, _ in ACTORS:
            with self.subTest(actor=actor):
                spec = load(actor, "actor.json")
                self.assertEqual(spec["actorSpecification"], 1)
                self.assertRegex(spec["version"], r"^\d+\.\d+$")
                self.assertRegex(spec["name"], r"^[a-z0-9-]{3,63}$")
                self.assertTrue(40 <= len(spec["title"]) <= 50, len(spec["title"]))
                self.assertLessEqual(len(spec["description"]), 300)
                self.assertNotIn("!", spec["title"] + spec["description"])
                base = os.path.join(helpers.ACTORS_DIR, actor, ".actor")
                for path in (spec["input"], spec["output"], spec["storages"]["dataset"],
                             spec["dockerfile"], spec["readme"]):
                    self.assertTrue(os.path.isfile(os.path.join(base, path)), path)
                self.assertLessEqual(spec["minMemoryMbytes"], spec["defaultMemoryMbytes"])
                self.assertLessEqual(spec["defaultMemoryMbytes"], spec["maxMemoryMbytes"])

    def test_input_schema_shape_and_prefill(self):
        for actor, _ in ACTORS:
            schema = load(actor, "input_schema.json")
            self.assertEqual(schema["schemaVersion"], 1)
            for name, prop in schema["properties"].items():
                with self.subTest(actor=actor, field=name):
                    for key in ("title", "type", "description"):
                        self.assertIn(key, prop)
                    self.assertIn(prop.get("editor", "json"), EDITORS[prop["type"]])
                    for key in ("prefill", "default"):
                        if key in prop:
                            self.assertEqual(input_problems(prop, prop[key]), [], key)
                    if "enumTitles" in prop:
                        self.assertEqual(len(prop["enumTitles"]), len(prop["enum"]))
            for name in schema.get("required", []):
                self.assertIn(name, prefill_input(actor), name)

    def test_cover_prefill_passes_the_core(self):
        _, core, main = helpers.cover_actor()
        raw = prefill_input("kdp-cover-template")
        opts = core.options(raw)
        for index, book in enumerate(opts["books"], 1):
            self.assertIsNone(core.book_row(index, book, opts)["error"])
        actor = helpers.run(main, raw, {"cover-template": 0.02, "print-quote": 0.002}, 0.03)
        self.assertTrue(actor.dataset)
        self.assertIsNone(actor.failed)

    def test_interior_prefill_passes_the_core_within_the_minimum_charge(self):
        _, core, main = helpers.interior_actor()
        raw = prefill_input("puzzle-book-interior")
        spec, rejected = core.validate(raw)
        self.assertEqual(rejected, [])
        self.assertLessEqual(core.price(*core.requested(spec)), 0.10)
        actor = helpers.run(main, raw, core.PRICES_USD, 0.10)
        self.assertTrue(actor.dataset)
        self.assertIsNone(actor.failed)
        self.assertEqual(actor.charged("puzzle"), 6)


class DatasetSchemas(unittest.TestCase):
    def rows_match(self, actor, rows):
        schema = load(actor, "dataset_schema.json")
        self.assertEqual(schema["actorSpecification"], 1)
        fields = schema["fields"]["properties"]
        for view in schema["views"].values():
            for name in view["transformation"]["fields"]:
                self.assertIn(name, fields)
            self.assertEqual(set(view["display"]["properties"]),
                             set(view["transformation"]["fields"]))
        for row in rows:
            for key, value in row.items():
                self.assertIn(key, fields, key)
                if "type" in fields[key]:
                    self.assertTrue(type_ok(value, fields[key]["type"]), (key, value))
                if "enum" in fields[key]:
                    self.assertIn(value, fields[key]["enum"])

    def test_cover_rows(self):
        _, core, main = helpers.cover_actor()
        actor = helpers.run(main, {"books": [
            {"label": "A", "trim": "6x9", "pages": 120, "listPriceUsd": 9.99},
            {"trim": "8.25x11", "pages": 200, "binding": "hardcover", "paper": "cream"},
            {"trim": "6x9", "pages": 99, "paper": "premium-color"},
            {"trim": "nine", "pages": "x", "paper": 5, "binding": None}],
            "marketplaces": ["US", "JP"]})
        self.rows_match("kdp-cover-template", actor.dataset)

    def test_interior_rows(self):
        from tools import sample_data as sd
        _, core, main = helpers.interior_actor()
        actor = helpers.run(main, {"title": "T", "author": "A", "seed": "s",
                                   "sudoku": {"count": 2, "minLevel": 1, "maxLevel": 2},
                                   "wordSearches": sd.word_searches(1),
                                   "nonograms": sd.nonograms(sd.PICTURES[:1])})
        self.assertEqual({r["type"] for r in actor.dataset}, {"sudoku", "word-search", "nonogram"})
        self.rows_match("puzzle-book-interior", actor.dataset)

    def test_output_schemas_point_at_real_keys(self):
        for actor, _ in ACTORS:
            schema = load(actor, "output_schema.json")
            self.assertEqual(schema["actorOutputSchemaVersion"], 1)
            for prop in schema["properties"].values():
                self.assertRegex(prop["template"], r"^\{\{links\.apiDefault(Dataset|KeyValueStore)Url\}\}/")
        keys = [p["template"].split("/records/")[1]
                for p in load("puzzle-book-interior", "output_schema.json")["properties"].values()
                if "/records/" in p["template"]]
        self.assertEqual(sorted(keys), sorted(["interior.pdf", "OUTPUT", "puzzles.json",
                                               "cover-template.pdf", "cover-template.png"]))


class Readmes(unittest.TestCase):
    def readme(self, actor):
        with open(os.path.join(helpers.ACTORS_DIR, actor, "README.md"), encoding="utf-8") as h:
            return h.read()

    def test_every_input_field_is_documented_and_used(self):
        for actor, loader in ACTORS:
            text = self.readme(actor)
            _, core, _ = loader()
            with open(core.__file__, encoding="utf-8") as h:
                source = h.read()
            for name in load(actor, "input_schema.json")["properties"]:
                with self.subTest(actor=actor, field=name):
                    self.assertIn("`%s`" % name, text)
                    self.assertIn('"%s"' % name, source)

    def test_prices_agree_with_the_core(self):
        for actor, loader in ACTORS:
            text = self.readme(actor)
            _, core, _ = loader()
            for event, price in core.PRICES_USD.items():
                with self.subTest(actor=actor, event=event):
                    self.assertRegex(text, r"`%s`[^\n]*\$%s\b" % (re.escape(event),
                                                                 re.escape("%g" % price)))

    def test_store_rules(self):
        for actor, _ in ACTORS:
            text = self.readme(actor)
            with self.subTest(actor=actor):
                self.assertNotIn("!", re.sub(r"!\[|!=", "", text))
                self.assertNotRegex(text, r"https?://(?!docs\.apify\.com|apify\.com|kdp\.amazon\.com)")
                for heading in ("## FAQ", "## Pricing", "## Limits", "## Input", "## Output"):
                    self.assertIn(heading, text)
                self.assertIn("2026-12-06", text)
                self.assertIn("not affiliated with Amazon", text)


if __name__ == "__main__":
    unittest.main()
