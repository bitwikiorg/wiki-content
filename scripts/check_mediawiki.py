#!/usr/bin/env python3
"""Read-only compatibility report for a rehearsal wiki, not an editorial score."""
import argparse
from html.parser import HTMLParser
import json
import re
import subprocess
import sys
from urllib.error import URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import urlopen

from deployment_plan import ROOT, build_plan

# Detect actual renderer failures. Never count a.new or missing article links.
ERROR_CLASSES = {
    "error", "scribunto-error", "mw-scribunto-error", "mw-ext-cite-error",
    "mw-ext-cite-error-msg", "mwe-math-error", "mw-parser-error",
}
class Render(HTMLParser):
    def __init__(self, html):
        super().__init__(convert_charrefs=True)
        self.errors, self.styles = set(), set()
        self.example_depth = 0
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag in {"pre", "code", "samp"}:
            self.example_depth += 1
        if self.example_depth:
            return
        self.errors.update(set(attrs.get("class", "").split()) & ERROR_CLASSES)
        if tag == "style" and attrs.get("data-mw-deduplicate", "").startswith("TemplateStyles:"):
            self.styles.add(attrs["data-mw-deduplicate"])

    def handle_endtag(self, tag):
        if tag in {"pre", "code", "samp"} and self.example_depth:
            self.example_depth -= 1

    def handle_data(self, data):
        if not self.example_depth:
            for hit in re.finditer(
                r"<\s*/?\s*(math|ref|references|templatestyles|inputbox|categorytree|"
                r"syntaxhighlight|templatedata)(?:\s|/|>)", data, re.I
            ):
                self.errors.add("unrendered tag: " + hit[1].lower())
        if "Errors processing stylesheet" in data:
            self.errors.add("TemplateStyles sanitizer error")


def api(endpoint, **params):
    with urlopen(endpoint + "?" + urlencode(
        dict(params, format="json", formatversion=2)
    ), timeout=30) as response:
        result = json.load(response)
    if "error" in result:
        raise ValueError(result["error"].get("code", "api-error") + ": " +
                         result["error"].get("info", ""))
    return result


def norm(title):
    return title.replace("_", " ").strip()


def batches(items, count=40):
    for start in range(0, len(items), count):
        yield items[start:start + count]


def states(endpoint, titles):
    resolved = {}
    for batch in batches(list(dict.fromkeys(titles))):
        result = api(endpoint, action="query", titles="|".join(batch),
                     prop="info")["query"]
        available = {norm(item["title"]): item for item in result["pages"]}
        aliases = {norm(row["from"]): norm(row["to"])
                   for row in result.get("normalized", [])}
        for title in batch:
            resolved[title] = available.get(aliases.get(norm(title), norm(title)), {})
    return resolved


def required_templates(parsed):
    return {
        item["title"] for item in parsed.get("templates", [])
        if item.get("ns") == 10 and "title" in item
    }


def inspect(parsed, target_templates):
    body = parsed.get("text", "")
    rendered = Render(body)
    issues = sorted(rendered.errors)
    if not body.strip():
        issues.append("empty parser output")
    for template in sorted(required_templates(parsed)):
        item = target_templates.get(template, {})
        if not item or item.get("missing") or item.get("invalid"):
            issues.append("missing transclusion: " + template)
    return issues


def check(endpoint, records):
    rows = []
    target = states(endpoint, [x["title"] for x in records])
    parsed, dependencies = {}, set()
    for entry in records:
        title, expected = entry["title"], entry["content_model"]
        item = target[title]
        row = {"title": title, "model": expected, "failures": [], "notes": []}
        rows.append(row)
        if not item or item.get("missing") or item.get("invalid"):
            row["failures"].append("expected page missing from the rehearsal")
            continue
        if item.get("contentmodel") != expected:
            row["failures"].append("content model is " + str(item.get("contentmodel")))
            continue
        if expected != "wikitext" or entry["surface"] in {"Template","MediaWiki","Property","Concept"}:
            continue  # Reusable templates are rendered in the context of their callers.
        try:
            body = api(endpoint, action="parse", page=title, redirects=1,
                       prop="text|templates|parsewarnings",
                       disablelimitreport=1, disableeditsection=1)["parse"]
            if item.get("redirect") and norm(body["title"]) == norm(title):
                row["failures"].append("redirect did not resolve")
            parsed[title] = body
            dependencies.update(required_templates(body))
        except (ValueError, URLError, TimeoutError) as exc:
            row["failures"].append("native parse failed: " + str(exc))
    target_templates = states(endpoint, sorted(dependencies))
    for row in rows:
        if row["title"] in parsed:
            page = parsed[row["title"]]
            row["failures"].extend(inspect(page, target_templates))
            row["notes"].extend(str(x) for x in page.get("parsewarnings", []))
    return rows, len(parsed)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--api", required=True, help="Rehearsal site's api.php URL")
    parser.add_argument("--title", action="append", default=[],
                        help="Check only this exact plan title; repeatable")
    args = parser.parse_args(argv)
    endpoint = urlsplit(args.api)
    if (endpoint.scheme not in {"http", "https"} or not endpoint.hostname
            or endpoint.username or endpoint.password or endpoint.query or
            endpoint.fragment or not endpoint.path.endswith("/api.php")):
        parser.error("--api must be an HTTP(S) api.php URL without credentials or query")
    plan = build_plan()
    if plan["summary"]["critical"]:
        parser.error("repository deployment plan has critical errors")
    chosen = set(args.title)
    records = [row for row in plan["pages"] if not chosen or row["title"] in chosen]
    if chosen - {r["title"] for r in records}:
        parser.error("titles not in plan: " + ", ".join(sorted(chosen - {r["title"] for r in records})))
    source = subprocess.run([sys.executable, str(ROOT / "scripts/validate_v2.py")],
                            capture_output=True, text=True)
    if source.returncode == 0:
        try:
            report = json.loads(source.stdout)
            source_ok = report.get("valid") is True
        except ValueError:
            source_ok = False
    else:
        source_ok = False
    try:
        rows, rendered = check(args.api, records)
    except (ValueError, URLError, TimeoutError) as exc:
        parser.exit(2, "Could not validate the rehearsal wiki: " + str(exc) + "\n")
    failures = [row for row in rows if row["failures"]]
    notices = [row for row in rows if row["notes"]]
    print(json.dumps({"source_contract_ok": source_ok,
                      "selected": len(records), "parsed": rendered,
                      "failed": len(failures), "failures": failures,
                      "parser_notices": notices}, indent=2, ensure_ascii=False))
    return int(not source_ok or bool(failures))


if __name__ == "__main__":
    sys.exit(main())
