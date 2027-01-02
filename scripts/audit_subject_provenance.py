#!/usr/bin/env python3
"""Report candidate edit-history values in Main-space subject provenance.

This is a read-only, narrow source inventory, not a MediaWiki parser or a
judgment about provenance. It scans literal Knowledge object parameters and
direct Provenance annotations. It does not infer rendered values, Cargo
storage, or validity from a citation or a GitHub URL.
"""

from __future__ import annotations

import argparse
import json
import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LITERAL = re.compile(
    r"<!--.*?-->|<(?P<tag>nowiki|source|syntaxhighlight|pre)\b[^>]*>"
    r".*?</(?P=tag)\s*>", re.I | re.S,
)
OBJECT = re.compile(r"\{\{\s*Knowledge[ _]object\s*(?=\|)(?P<body>[^{}]*?)\}\}", re.I)
FIELD = re.compile(r"(?:^|\|)\s*provenance\s*=\s*(?P<value>[^|\n]*)", re.I)
ANNOTATION = re.compile(r"\[\[\s*Provenance\s*::\s*(?P<value>[^|\]\n]*)", re.I)
CORPUS = re.compile(r"^V2 public corpus(?:\s*;|\s*$)", re.I)
EDIT = re.compile(
    r"(?:\bBITwiki\b[^\n]{0,60}?\b(?:PR\s*#?|pull request\s*#?|commit\s+)[0-9a-f]+\b"
    r"|https://github\.com/bitwikiorg/wiki-content/(?:commit|pull)/[0-9a-f]+\b)",
    re.I,
)


def findings(source: str):
    # Preserve source line numbers when blanking documented examples.
    text = LITERAL.sub(lambda m: "".join("\n" if c == "\n" else " " for c in m[0]), source)
    matches = [("semantic_annotation", m.start("value"), m["value"]) for m in ANNOTATION.finditer(text)]
    for m in OBJECT.finditer(text):
        matches.extend(("knowledge_object_parameter", m.start("body") + p.start("value"),
                        p["value"]) for p in FIELD.finditer(m["body"]))
    for surface, offset, value in sorted(matches, key=lambda match: match[1]):
        reason = "legacy_corpus_ingestion" if CORPUS.search(value.strip()) else (
            "wiki_repository_edit_reference" if EDIT.search(value) else None)
        if reason:
            yield {"line": text.count("\n", 0, offset) + 1, "surface": surface,
                   "reason": reason, "value": value.strip()}


def audit(root: Path) -> dict:
    files = sorted((root / "Main").rglob("*.mediawiki"))
    rows = [{"path": p.relative_to(root).as_posix(), **row}
            for p in files for row in findings(p.read_text(encoding="utf-8"))]
    return {"scope": "Main/**/*.mediawiki; literal provenance only", "files_scanned": len(files),
            "candidate_pages": len({r["path"] for r in rows}),
            "reason_counts": dict(Counter(r["reason"] for r in rows)), "findings": rows}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=ROOT, type=Path)
    args = parser.parse_args()
    if not (args.root / "Main").is_dir():
        parser.error("root must contain a Main directory")
    print(json.dumps(audit(args.root), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
