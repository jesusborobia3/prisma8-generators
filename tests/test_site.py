import json
import pathlib
import re
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import events  # noqa: E402
import importlib.util  # noqa: E402

spec = importlib.util.spec_from_file_location("p8site", ROOT / "scripts" / "site.py")
p8site = importlib.util.module_from_spec(spec)
spec.loader.exec_module(p8site)

IDX = json.loads((ROOT / "data" / "index.json").read_text())


class Anchor(unittest.TestCase):
    def test_same_rules_as_cli(self):
        self.assertEqual(p8site.anchor("@pothos/plugin-prisma"), "pothos-plugin-prisma")
        self.assertEqual(p8site.anchor("prisma-json-types-generator"), "prisma-json-types-generator")
        self.assertEqual(p8site.anchor("@quramy/prisma-fabbrica"), "quramy-prisma-fabbrica")

    def test_anchors_unique(self):
        a = [p8site.anchor(g["name"]) for g in IDX["generators"]]
        self.assertEqual(len(a), len(set(a)))


class Page(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        p8site.main(cls.tmp.name)
        cls.html = (pathlib.Path(cls.tmp.name) / "index.html").read_text()
        cls.feed = (pathlib.Path(cls.tmp.name) / "feed.xml").read_text()

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_one_row_per_generator(self):
        ids = re.findall(r'<tr id="([^"]+)"', self.html)
        self.assertEqual(len(ids), len(IDX["generators"]))

    def test_generator_release_date(self):
        for g in IDX["generators"]:
            with self.subTest(generator=g["name"]):
                row = p8site.row_html(g)
                self.assertIn(
                    f'</a> {p8site.e(g["version"])} · {p8site.e(g["published"])}'
                    if g["published"] else f'</a> {p8site.e(g["version"])}',
                    row,
                )
        g = {**IDX["generators"][0], "published": ""}
        self.assertNotIn(f'</a> {p8site.e(g["version"])} ·', p8site.row_html(g))
        del g["published"]
        self.assertNotIn(f'</a> {p8site.e(g["version"])} ·', p8site.row_html(g))
        g["published"] = "<b>date</b>"
        self.assertIn("· &lt;b&gt;date&lt;/b&gt;", p8site.row_html(g))

    def test_every_source_linked(self):
        for g in IDX["generators"]:
            for u in g["use"]:
                self.assertIn(p8site.e(u["source"]), self.html)

    def test_no_unescaped_markup_from_npm(self):
        self.assertNotIn("<script>alert", self.html)
        g = {**IDX["generators"][0], "description": "<script>alert(1)</script>", "note": "a & b"}
        r = p8site.row_html(g)
        self.assertNotIn("<script>", r)
        self.assertIn("a &amp; b", r)

    def test_rc_replacement_badge(self):
        use = {"package": "example-extension", "note": "example", "source": "https://example.com"}
        generator = {**IDX["generators"][0], "use": []}
        badge = '<span class="v rc">rc build</span>'
        for version in ("8.0.0-rc.5", "8.1.0", "", None):
            with self.subTest(version=version):
                replacement = {**use, "version": version}
                row = p8site.row_html({**generator, "use": [replacement]})
                if version == "8.0.0-rc.5":
                    self.assertIn(f'{version} {badge}:', row)
                else:
                    self.assertNotIn(badge, row)
        self.assertNotIn(badge, p8site.row_html({**generator, "use": [use]}))

    def test_mobile_viewport(self):
        self.assertIn('name="viewport"', self.html)
        self.assertIn("@media (max-width:700px)", self.html)

    def test_feed_is_xml(self):
        ET.fromstring(self.feed)

    def test_feed_items(self):
        evs = [{"date": "2027-01-06", "kind": "verdict", "name": "prisma-kysely", "from": "none", "to": "replacement"},
               {"date": "2027-01-06", "kind": "extension", "name": "prisma-orm-extension-kysely", "version": "8.0.0", "description": "Kysely <types>"}]
        root = ET.fromstring(p8site.feed(evs))
        items = root.findall("./channel/item")
        self.assertEqual(len(items), 2)
        self.assertTrue(items[1].find("link").text.endswith("#prisma-kysely"))
        self.assertIn("No path yet → Replacement", items[1].find("title").text)


class Events(unittest.TestCase):
    def test_diff(self):
        old = {"generators": [{"name": "a", "verdict": "none"}, {"name": "b", "verdict": "partial"}],
               "extensions": [{"name": "x"}]}
        new = {"date": "2027-01-06",
               "generators": [{"name": "a", "verdict": "replacement"}, {"name": "b", "verdict": "partial"},
                              {"name": "c", "verdict": "unchecked"}],
               "extensions": [{"name": "x"}, {"name": "y", "version": "1.0.0", "description": "d"}]}
        d = events.diff(old, new)
        self.assertEqual([(x["kind"], x["name"]) for x in d], [("verdict", "a"), ("extension", "y")])

    def test_merge_dedupes(self):
        ev = [{"date": "d", "kind": "verdict", "name": "a"}]
        merged, added = events.merge(ev, [{"date": "d", "kind": "verdict", "name": "a"},
                                          {"date": "d", "kind": "extension", "name": "y"}])
        self.assertEqual(len(merged), 2)
        self.assertEqual(len(added), 1)

    def test_same_index_no_events(self):
        self.assertEqual(events.diff(IDX, IDX), [])


class Workflows(unittest.TestCase):
    def test_workflows_parse(self):
        import yaml
        for f in (ROOT / ".github" / "workflows").glob("*.yml"):
            with self.subTest(f=f.name):
                w = yaml.safe_load(f.read_text())
                self.assertIn("jobs", w)


if __name__ == "__main__":
    unittest.main()
