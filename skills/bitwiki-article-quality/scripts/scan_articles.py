#!/usr/bin/env python3
"""Read-only source signals for named BITwiki article families, not an editorial verdict."""

import argparse
import json
import re
from pathlib import Path

SCHEMA_VERSION = 1
LEVEL = re.compile(r"(?m)^(={2,6})[ \t]*(.*?)[ \t]*\1[ \t]*$")
DOI = re.compile(r"(?i)\b10\.\d{4,9}/[^\s<>\[\]{}|\"']+")
REF = re.compile(r"<ref\b([^>]*)>", re.I)
VISUAL = re.compile(
    r"{{\s*#(?:tag\s*:\s*)?(mermaid|graphviz|knowledgegraph|network)\b"
    r"|<(mermaid|graphviz|knowledgegraph|network)\b", re.I
)
NO_PARSE = re.compile(r"<!--.*?-->|<(nowiki|pre|syntaxhighlight|source)\b[^>]*>.*?</\1\s*>", re.I | re.S)
PROVENANCE = re.compile(r"\|\s*provenance\s*=\s*([^|\r\n]+)", re.I)
EDIT_MARKER = re.compile(r"\b(?:commit|pull request|PR)\s*#?\s*(?:[0-9a-f]{7,40}\b|\d+\b)|\b(?:v2 public corpus|wave \d+ compiled context)\b", re.I)
EXTERNAL = re.compile(r"https?://", re.I)


def source_rows(text):
    """Source-only list entries; exclude internal directions and link locators separately."""
    sections = list(LEVEL.finditer(text))
    rows = []
    for i, heading in enumerate(sections):
        if heading[2].strip().casefold() not in {"references", "sources", "bibliography", "further reading"}:
            continue
        end = next((m.start() for m in sections[i+1:] if len(m[1]) <= len(heading[1])), len(text))
        for line in text[heading.end():end].splitlines():
            item = line.strip().lstrip("*#").strip()
            if line.lstrip().startswith(("*", "#")) and item and not item.startswith("[["):
                rows.append({"item": item, "has_explicit_external_locator": bool(EXTERNAL.search(item) or DOI.search(item))})
    return rows


def scan(path, root):
    if not path.is_file():
        return {"present": False}
    raw = path.read_text(encoding="utf-8")
    text = NO_PARSE.sub("", raw)
    ref_openers = REF.findall(text)
    rows = source_rows(text)
    return {
        "path": path.relative_to(root).as_posix(),
        "present": True,
        "redirect": bool(re.match(r"\s*#redirect\s*\[\[", text, flags=re.I)),
        "inline_ref_openers": sum(not value.rstrip().endswith("/") for value in ref_openers),
        "named_ref_reuse_signals": sum(value.rstrip().endswith("/") for value in ref_openers),
        "bibliography_entries": rows,
        "explicit_doi_candidates": sorted({m.group().rstrip(".,;").casefold() for m in DOI.finditer(text)}),
        "visual_syntax_candidates": sorted({(a or b).casefold() for a, b in VISUAL.findall(text)}),
        "possible_editorial_lineage_in_provenance": sorted({
            match.strip().removesuffix("}}").strip()
            for match in PROVENANCE.findall(text) if EDIT_MARKER.search(match)
        }),
    }


def family(title, root):
    title = title.replace("_", " ").strip()
    if not title or title.startswith(".") or any(c in title for c in "/\\:"):
        raise ValueError("use an unsuffixed Main-space subject title")
    main = root / "Main"
    candidates = {"canonical": main / (title + ".mediawiki")}
    candidates.update({level: main / title / (level + ".mediawiki") for level in ("Simple", "Technical")})
    for candidate in candidates.values():
        if not candidate.resolve().is_relative_to(main.resolve()):
            raise ValueError("article source resolves outside Main")
    presentations = {key: scan(path, root) for key, path in candidates.items()}
    return {"title": title, "source_presentations": presentations}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("titles", nargs="+")
    parser.add_argument("--root", type=Path, default=Path.cwd())
    args = parser.parse_args()
    root = args.root.resolve()
    if not (root / "manifest.json").is_file() or not (root / "Main").is_dir():
        parser.error("root must be a wiki-content checkout")
    try:
        data = [family(title, root) for title in dict.fromkeys(args.titles)]
    except ValueError as error:
        parser.error(str(error))
    print(json.dumps({
        "scan_schema": SCHEMA_VERSION,
        "limits": [
            "No network, source identity verification, renderer, query, or semantic inference.",
            "Counts syntax signals only; inline tags, DOI candidates and bibliography rows are not unique or validated works.",
            "No explicit URL does not mean an unlocatable print/archive source.",
            "No visual syntax in these sources does not rule out template, transclusion, file or runtime output.",
            "A missing presentation is a triage fact, not authorization to create an independent subject.",
            "Provenance cues require path/producer inspection; no automatic rewrites.",
        ],
        "families": data,
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
