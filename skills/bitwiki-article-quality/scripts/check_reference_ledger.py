#!/usr/bin/env python3
"""Verify portability and internal consistency of a BITwiki evidence ledger, not truth."""

import argparse
import json
import re
from pathlib import Path
from urllib.parse import unquote, urlsplit

WORK_ID = re.compile(r"[a-z0-9][a-z0-9.:-]*")
PREDICATES = {"supports", "qualifies", "contradicts", "reports_on", "traces_origin"}
STATUSES = {"candidate", "metadata_only", "abstract_checked", "passage_checked", "derived_checked"}


def locator_key(locator):
    if locator.startswith("doi:"):
        candidate = locator[4:]
    else:
        url = urlsplit(locator)
        if url.scheme not in {"http", "https"} or not url.hostname or url.username or url.password:
            raise ValueError("locator must be a DOI, public URL, or explicit print locator")
        if url.hostname.casefold() not in {"doi.org", "dx.doi.org"}:
            return ("url", url.netloc.casefold(), url.path, url.query, url.fragment)
        candidate = unquote(url.path.lstrip("/"))
    if re.fullmatch(r"10\.\d{4,9}/\S+", candidate, re.I):
        return ("doi", candidate.casefold())
    raise ValueError("invalid DOI locator")


def verify(repo, ledger):
    if ledger["version"] != 1:
        raise ValueError("unknown ledger version")
    old = set()
    works = {}
    for work in ledger["works"]:
        ident, title, locator = (work[field].strip() for field in ("id", "title", "locator"))
        if not WORK_ID.fullmatch(ident) or not title or ident in works:
            raise ValueError(f"bad or duplicate work id: {ident}")
        if locator.startswith("print:"):
            location = locator.removeprefix("print:").strip()
            if not location:
                raise ValueError(f"missing print/archive locator: {ident}")
            key = ("print", location.casefold())
        else:
            key = locator_key(locator)
        if key in old:
            raise ValueError(f"duplicate locator; resolve work identity instead of counting twice: {ident}")
        if not work["discovered_via"]:
            raise ValueError(f"no discovery trail: {ident}")
        old.add(key)
        works[ident] = work
    claims = set()
    unique_edges = set()
    counts = {status: 0 for status in sorted(STATUSES)}
    for link in ledger["assertion_links"]:
        path, excerpt, ident, predicate, status = (
            link[field].strip() for field in ("path", "excerpt", "work_id", "predicate", "verification")
        )
        source = (repo / path).resolve()
        if not source.is_relative_to((repo / "Main").resolve()) or source.suffix != ".mediawiki":
            raise ValueError(f"expected Main-space article source: {path}")
        if not excerpt or excerpt not in source.read_text(encoding="utf-8"):
            raise ValueError(f"claim locator absent at this checkout: {path}")
        if ident not in works or predicate not in PREDICATES or status not in STATUSES:
            raise ValueError(f"unknown work, relationship or evidence status: {ident}")
        if status in {"passage_checked", "derived_checked"} and not link.get("location", "").strip():
            raise ValueError(f"checked claim missing source position or derivation: {ident}")
        if status == "derived_checked" and not link.get("derivation", "").strip():
            raise ValueError(f"derived claim lacks a computation or proof locator: {ident}")
        if status in {
            "candidate", "metadata_only", "abstract_checked"
        } and not link.get("caveat", "").strip():
            raise ValueError(f"limited evidence needs an explicit caveat: {ident}")
        edge = (source, excerpt, ident, predicate)
        if edge in unique_edges:
            raise ValueError(f"duplicate assertion link: {ident}")
        unique_edges.add(edge)
        claims.add((source, excerpt))
        counts[status] += 1
    return {"works": len(works), "claim_locators": len(claims), "typed_links": len(unique_edges),
            "evidence_status_counts": counts, "limit": "Ledger structure and source locators checked; not factual verification."}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ledger", type=Path)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    args = parser.parse_args()
    try:
        report = verify(args.root.resolve(), json.loads(args.ledger.read_text(encoding="utf-8")))
    except (ValueError, KeyError, TypeError, AttributeError, OSError) as error:
        parser.exit(1, f"ledger check failed: {error}\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
