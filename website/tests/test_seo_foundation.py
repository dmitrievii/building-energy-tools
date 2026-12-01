"""SEO A: source-level crawlability and metadata contract, not indexation."""
import json
import unittest
from pathlib import Path
from html.parser import HTMLParser
from xml.etree import ElementTree as ET
from urllib.parse import urljoin

ROOT = Path(__file__).resolve().parents[2]
SITE = ROOT / "website/site"
BASE = "https://dmitrievii.github.io/building-energy-tools/"
ROUTES = ("", "tools/", "teaching/", "research/", "documentation/",
          "about/", "privacy/", "accessibility/", "legal/")
CORE_ROUTES = ROUTES
PLAN = json.loads((ROOT / "website/content/seo-keyword-architecture.json").read_text(encoding="utf-8"))
ROUTES = CORE_ROUTES + tuple(c["planned_path"] for c in PLAN["clusters"])
NS = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}


class Head(HTMLParser):
    def __init__(self):
        super().__init__()
        self.canonicals = []
        self.descriptions = []
        self.robots = []
        self.titles = []
        self.in_title = False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "title":
            self.in_title = True
        if tag == "link" and "canonical" in a.get("rel", "").lower().split():
            self.canonicals.append(a.get("href"))
        if tag == "meta":
            if a.get("name", "").lower() == "description":
                self.descriptions.append(a.get("content", ""))
            if a.get("name", "").lower() in ("robots", "googlebot"):
                self.robots.append(a.get("content", ""))

    def handle_endtag(self, tag):
        if tag == "title":
            self.in_title = False

    def handle_data(self, data):
        if self.in_title:
            self.titles.append(data)


class SeoFoundationTests(unittest.TestCase):
    def test_metadata_for_each_existing_route(self):
        titles, descriptions = set(), set()
        for route in ROUTES:
            with self.subTest(route=route):
                p = Head()
                p.feed((SITE / route / "index.html").read_text(encoding="utf-8"))
                self.assertEqual(p.canonicals, [urljoin(BASE, route)])
                self.assertEqual(len(p.descriptions), 1)
                title = "".join(p.titles).strip()
                desc = p.descriptions[0].strip()
                self.assertTrue(title and desc)
                self.assertNotIn(title, titles)
                self.assertNotIn(desc, descriptions)
                titles.add(title)
                descriptions.add(desc)
                self.assertFalse(any("noindex" in x.lower() for x in p.robots))

    def test_sitemap_exact_existing_canonical_routes(self):
        root = ET.parse(SITE / "sitemap.xml").getroot()
        self.assertEqual(root.tag, "{"+NS["s"]+"}urlset")
        locs = [x.text for x in root.findall("s:url/s:loc", NS)]
        self.assertEqual(len(locs), len(ROUTES))
        self.assertEqual(set(locs), {urljoin(BASE, r) for r in ROUTES})
        self.assertFalse(root.findall(".//s:lastmod", NS))
        for route in ROUTES:
            self.assertTrue((SITE / route / "index.html").is_file())

    def test_project_subdirectory_is_not_robots_authority(self):
        self.assertFalse((SITE / "robots.txt").exists())

    def test_keyword_plan_has_unique_future_routes_and_four_languages(self):
        plan = json.loads((ROOT / "website/content/seo-keyword-architecture.json").read_text(encoding="utf-8"))
        self.assertEqual(plan["languages"], ["en", "de", "es", "ru"])
        self.assertEqual(plan["status"], "editorial_plan_not_search_volume_data")
        rows = plan["clusters"]
        self.assertEqual(len(rows), 12)
        for key in ("id", "planned_path", "primary_en"):
            self.assertEqual(len({r[key] for r in rows}), len(rows))
        for r in rows:
            self.assertTrue(r["primary_en"] and r["secondary_en"] and r["de"] and r["es"] and r["ru"] and r["scope"])
            self.assertEqual(r["publication"], "english_candidate_not_deployed")
            self.assertTrue((SITE / r["planned_path"] / "index.html").is_file())

    def test_publication_gate_and_no_tracking_change(self):
        manifest = json.loads((SITE / "site-manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["publication_status"], "BETA_CANDIDATE_NOT_YET_PUBLICATION_CLEARED")
        self.assertEqual(manifest["external_runtime_assets"], [])
        self.assertFalse(manifest["javascript_required"])
        self.assertIn("PUBLIC PROMOTION NOT CLEARED", (ROOT / "website/PUBLICATION_CHECKLIST.md").read_text(encoding="utf-8"))
        for route in ROUTES:
            s = (SITE / route / "index.html").read_text(encoding="utf-8").lower()
            self.assertNotIn("<script", s)
            self.assertNotIn("google-site-verification", s)


if __name__ == "__main__":
    unittest.main()
