import json
import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import yaml  # noqa: E402

from build import build, validate_map  # noqa: E402
from classify import is_generator, is_prisma8, mentions_prisma8, provider_to_package  # noqa: E402


class Classify(unittest.TestCase):
    def test_generator_vs_runtime(self):
        self.assertTrue(is_generator({"name": "x-gen", "deps": ["@prisma/generator-helper"], "peers": {}}))
        self.assertFalse(is_generator({"name": "@prisma/client-generator-js", "deps": ["@prisma/generator-helper"]}))
        self.assertFalse(is_generator({"name": "dual", "deps": ["@prisma/generator-helper"],
                                       "peers": {"@prisma/orm-framework": "^8"}}))
        self.assertTrue(is_generator({"name": "zod-prisma", "deps": [], "peers": {}}, ["zod-prisma"]))

    def test_prisma8(self):
        self.assertTrue(is_prisma8({"name": "prisma-orm-extension-foo", "deps": []}))
        self.assertTrue(is_prisma8({"name": "x", "deps": [], "peers": {"@prisma/orm-postgres": "^8"}}))
        self.assertFalse(is_prisma8({"name": "@prisma/orm-framework", "deps": []}))

    def test_mentions(self):
        self.assertEqual(mentions_prisma8("Works with Prisma 8"), ["prisma 8"])
        self.assertEqual(mentions_prisma8("Prisma 7 only"), [])

    def test_provider_cases_shared_with_node(self):
        cases = json.loads((ROOT / "test" / "provider_cases.json").read_text())
        for inp, want in cases:
            if inp.startswith("env:"):
                continue
            self.assertEqual(provider_to_package(inp), want, inp)


class MapAndIndex(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.mp = yaml.safe_load((ROOT / "data" / "map.yaml").read_text())
        cls.ext = json.loads((ROOT / "data" / "extensions.json").read_text())
        cls.gens = json.loads((ROOT / "data" / "generators.json").read_text())

    def test_map_is_valid(self):
        self.assertEqual(validate_map(self.mp, {x["name"] for x in self.ext["packages"]}), [])

    def test_validator_catches_problems(self):
        bad = {"generators": {"a": {"verdict": "replacement"},
                              "b": {"verdict": "none", "use": [{"package": "x", "source": "https://x"}]},
                              "c": {"verdict": "maybe"},
                              "d": {"verdict": "partial", "use": [{"package": "x", "source": "http://x"}]}}}
        errs = validate_map(bad)
        self.assertEqual(len(errs), 4, errs)

    def test_map_entries_are_real_generators(self):
        names = {g["name"] for g in self.gens["packages"]}
        for n in self.mp["generators"]:
            self.assertIn(n, names)

    def test_top30_all_checked(self):
        idx = build(self.gens, self.ext, self.mp)
        top = idx["generators"][:30]
        self.assertEqual([g["name"] for g in top if g["verdict"] == "unchecked"], [])

    def test_index_on_disk_matches_build(self):
        idx = build(self.gens, self.ext, self.mp)
        disk = json.loads((ROOT / "data" / "index.json").read_text())
        self.assertEqual(idx["counts"], disk["counts"])


if __name__ == "__main__":
    unittest.main()
