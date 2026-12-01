"""SEO C: substantive documentation, direct access, crawl links and route parity."""
import json
import unittest
from pathlib import Path
from html.parser import HTMLParser
from urllib.parse import urljoin

ROOT = Path(__file__).resolve().parents[2]
SITE = ROOT / "website/site"
PLAN = json.loads((ROOT / "website/content/seo-keyword-architecture.json").read_text(encoding="utf-8"))
APP = PLAN["entry_strategy"]["application_url"]
BASE = "https://dmitrievii.github.io/building-energy-tools/"


class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []
        self.text = []
        self.headings = []
    def handle_starttag(self, tag, attrs):
        if tag == "a":
            self.links.append(dict(attrs).get("href", ""))
        if tag == "h2":
            self.headings.append(tag)
    def handle_data(self, data):
        self.text.append(data)


class GuideTests(unittest.TestCase):
    def test_all_articles_reachable_from_documentation(self):
        index = Page()
        index.feed((SITE / "documentation/index.html").read_text(encoding="utf-8"))
        links = {urljoin(BASE + "documentation/", x) for x in index.links}
        for c in PLAN["clusters"]:
            self.assertIn(BASE + c["planned_path"], links)

    def test_guide_content_and_application_access(self):
        seen = set()
        for c in PLAN["clusters"]:
            with self.subTest(topic=c["id"]):
                source = (SITE / c["planned_path"] / "index.html").read_text(encoding="utf-8")
                p = Page()
                p.feed(source)
                self.assertIn(APP, p.links)
                self.assertGreaterEqual(len(p.headings), 7)
                for heading in ("Physical meaning", "Calculation and interpretation", "Working with Climate Analyzer", "Illustrative engineering example", "Limitations", "Technical references", "Related scientific guides"):
                    self.assertIn("<h2>" + heading + "</h2>", source)
                self.assertGreater(len(" ".join(p.text).split()), 200)
                self.assertNotIn(source, seen)
                seen.add(source)
                references = [x for x in p.links if x.startswith("https://github.com/")]
                self.assertTrue(references)
                for link in references:
                    relative = link.split("/tools/climate_analyzer/", 1)[1]
                    self.assertTrue((ROOT / "tools/climate_analyzer" / relative).is_file())
                related = [urljoin(BASE + c["planned_path"], x) for x in p.links if x.startswith("../") and x.count("/") == 2 and x != "../../"]
                self.assertTrue(set(related) & {BASE + r["planned_path"] for r in PLAN["clusters"]})

    def test_browser_audit_includes_every_guide(self):
        script = (ROOT / "website/scripts/browser_audit.mjs").read_text(encoding="utf-8")
        for c in PLAN["clusters"]:
            self.assertIn(repr("/" + c["planned_path"]), script)

    def test_future_scope_conflict_is_explicit(self):
        c = next(c for c in PLAN["clusters"] if c["id"] == "future")
        s = (SITE / c["planned_path"] / "index.html").read_text(encoding="utf-8")
        self.assertIn("not a forecast", s)
        self.assertIn("older general methodology document", s)
        self.assertIn("future_selected_ui.py", s)


if __name__ == "__main__":
    unittest.main()
