#!/usr/bin/env python3
"""Inventory static repository portal routes, not rendered links or live query results."""
import argparse
import importlib.util
import json
import re
from collections import defaultdict

from deployment_plan import ROOT, build_plan

INERT = re.compile(r"<!--.*?-->|<(nowiki|pre|source|syntaxhighlight)\b[^>]*>.*?</\1\s*>", re.I | re.S)
LINK = re.compile(r"\[\[([^\[\]|{}]+)(?:\|[^\[\]]*)?\]\]")
TEMPLATE = re.compile(r"(?<!\{)\{\{(?!\{)\s*([^{}|\n]+?)(?=\s*[|}])")
DYNAMIC = re.compile(r'\{\{\s*#(?:ask|show|cargo_query|invoke|if|ifeq|switch|ifexist)\s*:', re.I)
TREE = re.compile(r"<categorytree\b[^>]*>\s*([^{}<]+?)\s*</categorytree>", re.I)
REDIRECT = re.compile(r"^\s*#redirect\s*\[\[([^|\]#]+)", re.I)
QUERY_DOMAIN = re.compile(r"\[\[Domain::([^\[\]|{}]+)\]\]", re.I)
NAMESPACES = {name.casefold(): name for name in
              ("BITwiki", "Portal", "Template", "Property", "Category", "Concept",
               "Module", "MediaWiki", "Help", "Special", "File", "Talk")}
OBJECT = re.compile(r"\{\{\s*(?:Template\s*:\s*)?Knowledge[ _]object(?=\s*[|}])", re.I)
BRACES = re.compile(r"\{\{\{|\}\}\}|\{\{|\}\}")
PARAM_DOMAIN = re.compile(r"^\s*\|\s*domain\s*=\s*([^{}\n|]+)", re.I | re.M)


def normal(title):
    title = " ".join(title.replace("_", " ").split())
    if ":" in title:
        prefix, _, rest = title.partition(":")
        namespace = NAMESPACES.get(prefix.strip().casefold())
        if namespace:
            rest = rest.strip()
            return f"{namespace}:{rest[:1].upper()}{rest[1:]}"
    return title[:1].upper() + title[1:] if title else title


def literal_domains(text):
    """Read depth-one one-line Domain parameters from named Knowledge object calls."""
    for m in OBJECT.finditer(text):
        stack, start = [2], m.end()
        segments = []
        for token in BRACES.finditer(text, start):
            symbol = token[0]
            if symbol[0] == "{":
                if len(stack) == 1:
                    segments.append(text[start:token.start()].rsplit("\n", 1)[0] + "\n" if "\n" in text[start:token.start()] else "")
                stack.append(len(symbol))
            else:
                remaining = len(symbol)
                while stack and remaining >= stack[-1]:
                    size = stack.pop()
                    remaining -= size
                    if not stack:
                        segments.append(text[start:token.start() + len(symbol) - remaining - size])
                        break
                if len(stack) == 1:
                    start = token.end()
                if not stack:
                    for segment in segments:
                        # A value cut off by nested markup is not a complete literal.
                        for hit in PARAM_DOMAIN.finditer(segment):
                            yield from (normal(value) for value in hit[1].split(",") if value.strip())
                    break


def surface(text, template):
    text = INERT.sub("", text)
    if template:
        only = re.findall(r"<onlyinclude\b[^>]*>(.*?)</onlyinclude\s*>", text, re.I | re.S)
        if only:
            text = "".join(only)
        text = re.sub(r"<noinclude\b[^>]*>.*?</noinclude\s*>", "", text, flags=re.I | re.S)
    else:
        text = re.sub(r"<includeonly\b[^>]*>.*?</includeonly\s*>", "", text, flags=re.I | re.S)
    return text


def canonical_subjects(pages, read):
    classifier = ROOT / "skills/bitwiki-article-quality/scripts/compare_corpus_structure.py"
    spec = importlib.util.spec_from_file_location("corpus_roles", classifier)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    main = {row["source_path"]: read(row) for row in pages
            if row["surface"] == "Main" and row["content_model"] == "wikitext"}
    families = module.summarize(main)["signals_by_family"]
    return {normal(row["title"]) for row in pages
            if row["surface"] == "Main" and row["source_path"][5:-10] in families}


def report(pages, read, canonical):
    titles = defaultdict(list)
    for row in pages:
        if row["content_model"] == "wikitext":
            titles[normal(row["title"])].append(row)
    texts = {t: surface(read(v[0]), v[0]["surface"] == "Template")
             for t, v in titles.items() if len(v) == 1}
    redirects = {t: normal(m[1]) for t, s in texts.items() if (m := REDIRECT.match(s))}
    main = {t for t in texts if titles[t][0]["surface"] == "Main"}
    subjects = canonical & (main - redirects.keys())
    cat, dom = defaultdict(set), defaultdict(set)
    for t in subjects:
        for hit in LINK.finditer(texts[t]):
            key = normal(hit[1].split("#", 1)[0])
            if key.startswith("Category:") and "::" not in key:
                cat[normal(key.split(":", 1)[1])].add(t)
        for value in literal_domains(texts[t]):
            dom[value].add(t)

    result = {}
    for portal in sorted(t for t in texts if titles[t][0]["surface"] == "Portal"):
        seen, links, unknown, special, categories, domain, dynamic = set(), [], set(), set(), set(), set(), set()

        def route(target, owner, leading_colon):
            mode = "direct" if owner == portal else "template-source"
            if target.startswith("Special:"):
                special.add(target)
                return
            if target.startswith("Category:"):
                if leading_colon:
                    categories.add(normal(target.split(":", 1)[1]))
                return
            start, walked = target, set()
            while target in redirects and target not in walked:
                walked.add(target)
                target = redirects[target]
            if target in main and target not in walked:
                links.append({"target": start, "destination": target,
                              "canonical_subject_candidate": target in subjects,
                              "route": mode, "owner": owner})
            elif target in walked or len(titles.get(target, ())) > 1 or (":" not in target and target not in texts):
                unknown.add((start, mode, owner))

        def visit(owner):
            if owner in seen:
                return
            seen.add(owner)
            source = texts[owner]
            categories.update(normal(m[1]) for m in TREE.finditer(source))
            domain.update(normal(m[1]) for m in QUERY_DOMAIN.finditer(source))
            dynamic.update(m[0].strip() for m in DYNAMIC.finditer(source))
            for hit in LINK.finditer(source):
                raw = hit[1].strip()
                if "::" in raw:
                    continue
                target = normal(raw.lstrip(":").split("#", 1)[0])
                if target:
                    route(target, owner, raw.startswith(":"))
            for m in TEMPLATE.finditer(source):
                name = m[1].strip()
                if not name or name.startswith(("#", ":", "subst:", "safesubst:")):
                    continue
                title = normal(name if name.lower().startswith("template:") else "Template:" + name)
                if title in texts and title not in redirects and titles[title][0]["surface"] == "Template":
                    visit(title)
        if portal not in redirects:
            visit(portal)
        result[portal] = {
            "explicit_main_links": [dict(xs) for xs in sorted({tuple(x.items()) for x in links})],
            "unlocated_or_ambiguous_links": [dict(zip(("target","route","owner"), u)) for u in sorted(unknown)],
            "special_fallbacks": sorted(special),
            "category_candidates": {k: sorted(cat[k]) for k in sorted(categories)},
            "literal_domain_candidates": {k: sorted(dom[k]) for k in sorted(domain)},
            "dynamic_markers_not_evaluated": sorted(dynamic),
        }
    routes = [item for portal in result.values() for item in portal["explicit_main_links"]]
    return {"summary": {"portals": len(result), "canonical_subjects": len(subjects),
                        "unique_explicit_canonical_destinations": len({x["destination"] for x in routes
                           if x["canonical_subject_candidate"]}),
                        "explicit_routes_by_source": {m: sum(x["route"] == m for x in routes)
                           for m in ("direct", "template-source")}},
            "scope": "Mapped wikitext files in this working snapshot; use an immutable clean archive.",
            "limits": [
                "Explicit links and literal template source are candidates, including conditional branches and parameters not proven visible.",
                "No parser functions, template parameters, Lua, runtime extensions, recursive category expansion, query results, or rendered links evaluated.",
                "Only literal Category associations and one-line Domain hints matched. These are not ontology or necessarily emitted semantic assertions.",
                "Missing means not resolved by this source mapping, not a verified redlink. First-letter and underscore matching is not complete site namespace alias/title configuration.",
                "Canonical roles reuse the corpus-structure screen and its documented exceptions; newly introduced page roles still need editorial inspection."
            ],
            "mapped_title_collisions": {t: [r["source_path"] for r in rs] for t, rs in sorted(titles.items()) if len(rs)>1},
            "portals": result}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--portal", action="append", help="Restrict displayed entries to exact Portal titles")
    args = parser.parse_args()
    pages = build_plan()["pages"]
    def read(row):
        return (ROOT / row["source_path"]).read_text(encoding="utf-8")
    output = report(pages, read, canonical_subjects(pages, read))
    if args.portal:
        missing = set(args.portal) - output["portals"].keys()
        if missing:
            parser.error("unmapped portal(s): " + ", ".join(sorted(missing)))
        output["portals"] = {p: output["portals"][p] for p in sorted(set(args.portal))}
    print(json.dumps(output, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
