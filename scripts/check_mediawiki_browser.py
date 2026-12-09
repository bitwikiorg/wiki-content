#!/usr/bin/env python3
"""Read-only Chromium smoke test using a native MediaWiki index.php URL."""
import argparse
import json
from urllib.parse import urlencode, urlsplit

PORTALS = (
    "Main Page", "Portal:Materials science", "Portal:Community", "Portal:Internals",
    "Portal:General Reference", "Portal:Tools", "Portal:Open problems",
)
DEFAULT_TITLES = PORTALS + ("Semiconductor/Technical", "Portal:Physics")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--index", required=True, help="Rehearsal site's index.php URL")
    p.add_argument("--chromium", help="Existing Chromium executable, if not managed by Playwright")
    p.add_argument("--title", action="append", default=[])
    args = p.parse_args()
    endpoint = urlsplit(args.index)
    if (endpoint.scheme not in {"http", "https"} or not endpoint.hostname
            or endpoint.username or endpoint.password or endpoint.query or endpoint.fragment
            or not endpoint.path.endswith("/index.php")):
        p.error("--index must be an HTTP(S) index.php URL without credentials or query")
    try:
        from playwright.sync_api import sync_playwright, Error
    except ImportError:
        p.exit(2, "Browser checks require Python Playwright and Chromium.\n")
    rows = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=args.chromium, headless=True, chromium_sandbox=False)
        page = browser.new_page(viewport={"width": 1440, "height": 900})
        for title in args.title or DEFAULT_TITLES:
            issues = []
            measures = {}
            try:
                response = page.goto(args.index + "?" + urlencode(
                    {"title": title, "useskin": "vector-2022"}), wait_until="load", timeout=25000)
                measures = page.evaluate("""() => {
                    const body = document.querySelector('#mw-content-text .mw-parser-output');
                    return { body: Boolean(body && body.getBoundingClientRect().width),
                      styles: document.querySelectorAll('style[data-mw-deduplicate^="TemplateStyles:"]').length,
                      overflow: Math.max(0, document.documentElement.scrollWidth - innerWidth),
                      badImages: body ? Array.from(body.querySelectorAll('img'))
                        .filter(i => i.loading !== 'lazy' && (!i.complete || !i.naturalWidth)).length : 0 };
                }""")
                if response is None or response.status != 200 or not measures["body"]:
                    issues.append("native page failed to load")
                if title in PORTALS and not measures["styles"]:
                    issues.append("portal template stylesheet missing in the browser")
                if measures["overflow"] > 2:
                    issues.append("viewport overflow")
                if measures["badImages"]:
                    issues.append("one or more visible image requests failed")
            except Error as exc:
                issues.append(str(exc).splitlines()[0])
            rows.append({"title": title, "failures": issues, "browser": measures})
        browser.close()
    print(json.dumps(rows, indent=2))
    return int(any(row["failures"] for row in rows))


if __name__ == "__main__":
    raise SystemExit(main())
