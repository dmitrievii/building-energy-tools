"""SEO B: existing routes, direct application entry and unchanged publication boundary."""
import ast
import json
import unittest
from pathlib import Path
from html.parser import HTMLParser
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[2]
SITE = ROOT / "website/site"
APP = "https://building-climate-analyzer.streamlit.app/"
PAGES = ("index.html", "tools/index.html", "documentation/index.html")


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []
        self.current = None
    def handle_starttag(self, tag, attrs):
        if tag == "a":
            self.current = [dict(attrs).get("href"), ""]
        if tag == "meta":
            a = dict(attrs)
            if a.get("http-equiv", "").lower() == "refresh":
                raise AssertionError("Unexpected redirect")
    def handle_data(self, data):
        if self.current is not None:
            self.current[1] += data
    def handle_endtag(self, tag):
        if tag == "a" and self.current is not None:
            self.links.append(self.current)
            self.current = None


class DirectDiscoverabilityTests(unittest.TestCase):
    def test_existing_pages_link_directly_to_application(self):
        for path in PAGES:
            p = Links()
            p.feed((SITE / path).read_text(encoding="utf-8"))
            self.assertTrue(any(url == APP and "Climate Analyzer" in label for url, label in p.links), path)

    def test_scientific_content_is_visible_html(self):
        doc = (SITE / "documentation/index.html").read_text(encoding="utf-8")
        for heading in ("EPW weather file analysis", "Temperature and degree days",
                        "Psychrometric charts and humidity", "Solar radiation and sun paths",
                        "Wind roses and natural ventilation", "Passive design and climate comparison"):
            self.assertIn("<h3>" + heading + "</h3>", doc)
        for limit in ("do not predict a building", "not predicted airflows", "source provenance"):
            self.assertIn(limit, doc)

    def test_no_new_landing_page_or_redirect(self):
        self.assertEqual(len(list(SITE.rglob("*.html"))), 21)
        self.assertFalse((SITE / "tools/climate-analyzer").exists())
        root = ET.parse(SITE / "sitemap.xml").getroot()
        self.assertEqual(len(root), 21)
        plan = json.loads((ROOT / "website/content/seo-keyword-architecture.json").read_text(encoding="utf-8"))
        self.assertFalse(plan["entry_strategy"]["mandatory_landing"])
        self.assertEqual(plan["entry_strategy"]["application_url"], APP)
        self.assertTrue(all(x["planned_path"].startswith("documentation/climate/") for x in plan["clusters"]))

    def test_supported_application_browser_title_only(self):
        path = ROOT / "tools/climate_analyzer/epw_climate_analyzer/ui_contract.py"
        tree = ast.parse(path.read_text(encoding="utf-8"))
        node = next(n for n in tree.body if isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "APP_BROWSER_TITLE" for t in n.targets))
        self.assertIn("EPW Weather Data Analysis", ast.unparse(node.value))
        app = (ROOT / "tools/climate_analyzer/app.py").read_text(encoding="utf-8")
        self.assertIn("st.set_page_config(page_title=APP_BROWSER_TITLE", app)

    def test_publication_gate_unchanged(self):
        self.assertIn("PUBLIC PROMOTION NOT CLEARED", (ROOT / "website/PUBLICATION_CHECKLIST.md").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
