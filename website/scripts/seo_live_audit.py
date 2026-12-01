"""Read-only HTTP audit; not Googlebot or Search Console evidence."""
import argparse
import json
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError
from pathlib import Path

BASE = "https://dmitrievii.github.io/building-energy-tools/"
URLS = [BASE + route for route in ("", "tools/", "teaching/", "research/",
        "documentation/", "about/", "privacy/", "accessibility/", "legal/", "sitemap.xml")]
URLS += ["https://dmitrievii.github.io/robots.txt",
         "https://building-climate-analyzer.streamlit.app/",
         "https://building-climate-analyzer.streamlit.app/robots.txt"]


def probe(url):
    try:
        req = Request(url, headers={"User-Agent": "BuildingEnergyTools-SEO-Audit/1.0"})
        with urlopen(req, timeout=15) as response:
            data = response.read(500000).decode("utf-8", errors="replace")
            return {"url": url, "status": response.status, "final_url": response.url,
                    "content_type": response.headers.get("Content-Type"),
                    "x_robots_tag": response.headers.get("X-Robots-Tag"),
                    "body_length_sample": len(data),
                    "robots_body": data[:12000] if url.endswith("/robots.txt") else None}
    except HTTPError as exc:
        return {"url": url, "status": exc.code, "error": str(exc)}
    except (URLError, TimeoutError, OSError) as exc:
        return {"url": url, "status": None, "error": str(exc)}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--output", required=True, type=Path)
    args = p.parse_args()
    rows = [probe(url) for url in URLS]
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps({"scope": "anonymous HTTP; no indexing assertion; live pre-merge baseline", "rows": rows}, indent=2), encoding="utf-8")
    print(json.dumps(rows, indent=2))


if __name__ == "__main__":
    main()
