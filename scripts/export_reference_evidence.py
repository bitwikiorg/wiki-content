#!/usr/bin/env python3
"""Validate BITwiki evidence ledgers and export a local, typed TSV.

This is a source-level evidence index. It does not adjudicate claims, execute
MediaWiki, export a live SMW store, or write to Cargo or MariaDB.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import html
import json
import re
import sys
import uuid
from functools import cache
from pathlib import Path
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]
CLAIM_PREDICATES = frozenset({
    "supports_claim", "defines", "explains_method", "formalizes", "reports_evidence", "qualifies",
})
KINDS = {"cited_by": "article", "about": "concept", **{p: "claim" for p in CLAIM_PREDICATES}}
DCT = "http://purl.org/dc/terms/"
RDF = "http://www.w3.org/1999/02/22-rdf-syntax-ns#"
PROV = "http://www.w3.org/ns/prov#"
COLUMNS = (
    "reference_id", "reference_title", "source_url", "verification", "discovered_via",
    "relation", "target_kind", "article", "presentation", "locator", "claim",
    "subject_iri", "predicate_iri", "object_iri",
)
WORK_COLUMNS = COLUMNS + ("work_id", "part_of", "alternate_source_url")
WORK_ID = re.compile(r"^[a-z][a-z0-9_-]*:[^\s<>]+$", re.I)
HEADINGS = re.compile(r"^\s*(={2,6})\s*(.*?)\s*\1\s*$", re.M)
REF = re.compile(r"<ref\b([^>]*?)(?:\s*/>|>(.*?)</ref\s*>)", re.I | re.S)
NAME = re.compile(r"""\bname\s*=\s*(?:"([^"]+)"|'([^']+)'|([^\s/]+))""", re.I)
LITERAL = re.compile(r"<!--.*?-->|<(nowiki|pre|source|syntaxhighlight)\b[^>]*>.*?</\1\s*>", re.I | re.S)
DOI = re.compile(r"^10\.\d{4,9}/[^\s|<>]+$", re.I)


def required(row: dict, key: str) -> str:
    value = row.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"missing {key}")
    return value.strip()


def uri(kind: str, key: str) -> str:
    # Portable local identifiers; no assumption about canonical live routes.
    return uuid.uuid5(uuid.NAMESPACE_URL, f"https://bitwiki.org/evidence/{kind}/{key}").urn


def reference(row: dict) -> dict:
    identifier = required(row, "id")
    verification = required(row, "verification")
    title = required(row, "title")
    discovery = row.get("discovered_via")
    if not isinstance(discovery, list) or not discovery or any(not isinstance(x, str) or not x.strip() for x in discovery):
        raise ValueError(f"{identifier}: invalid discovery trail")
    url = row.get("url", "")
    if not isinstance(url, str) or (url and (urlsplit(url).scheme != "https" or not urlsplit(url).hostname)):
        raise ValueError(f"{identifier}: invalid source URL")
    if identifier[:4].lower() == "doi:":
        doi = identifier[4:].casefold()
        if not DOI.fullmatch(doi) or urlsplit(url).hostname != "doi.org" or unquote(urlsplit(url).path[1:]).casefold() != doi:
            raise ValueError(f"{identifier}: DOI and resolver URL do not identify the same work")
        identifier = "doi:" + doi
        url = "https://doi.org/" + doi
    alternate_url = row.get("alternate_url", "")
    if (not isinstance(alternate_url, str)
            or (alternate_url and (urlsplit(alternate_url).scheme != "https" or not urlsplit(alternate_url).hostname))):
        raise ValueError(f"{identifier}: invalid alternate source URL")
    parent = row.get("part_of", "")
    if not isinstance(parent, str) or (parent and not WORK_ID.fullmatch(parent)):
        raise ValueError(f"{identifier}: invalid part_of work identifier")
    if parent[:4].lower() == "doi:":
        doi = parent[4:].casefold()
        if not DOI.fullmatch(doi):
            raise ValueError(f"{identifier}: invalid parent DOI")
        parent = "doi:" + doi
    if parent == identifier:
        raise ValueError(f"{identifier}: a reference cannot be part of itself")
    return {"id": identifier, "title": title, "url": url, "verification": verification,
            "discovered_via": sorted({x.strip() for x in discovery}),
            "part_of": parent, "alternate_url": alternate_url}


def evidence_status(verification: str) -> str:
    value = verification.casefold()
    if value.startswith(("page-checked", "full paper", "author article", "author abstract",
                         "publisher abstract via pubmed", "original paper abstract", "publisher-abstract-checked",
                         "experiment 1 full text;")):
        return "content"
    if value == "publisher-bibliography-checked":
        return "identity"
    return "candidate"


def wiki_text(root: Path, title: str) -> str:
    parts = title.split("/")
    if not title or ":" in title or "\\" in title or any(p in ("", ".", "..") for p in parts):
        raise ValueError(f"invalid Main-space title: {title!r}")
    path = root / "Main" / (title + ".mediawiki")
    if not path.is_file() or not path.resolve().is_relative_to((root / "Main").resolve()):
        raise ValueError(f"missing Main-space source: {title!r}")
    return LITERAL.sub("", path.read_text(encoding="utf-8"))


def section(text: str, locator: str) -> str:
    if not locator:
        return text
    headings = list(HEADINGS.finditer(text))
    matches = [i for i, h in enumerate(headings) if h[2] == locator]
    if len(matches) != 1:
        raise ValueError(f"expected one section for {locator!r}; found {len(matches)}")
    i = matches[0]
    h = headings[i]
    stop = next((x.start() for x in headings[i + 1:] if len(x[1]) <= len(h[1])), len(text))
    return text[h.end():stop]


def named(match: re.Match) -> str | None:
    hit = NAME.search(match[1])
    return next((x for x in hit.groups() if x is not None), None) if hit else None


def id_text(s: str) -> str:
    return " ".join(re.findall(r"\w+", html.unescape(unquote(s)).casefold()))


def named_references(page: str) -> dict[str, set[str]]:
    definitions: dict[str, set[str]] = {}
    for match in REF.finditer(page):
        key = named(match)
        if key and match[2]:
            definitions.setdefault(key, set()).add(match[2])
    return definitions


def citation_snippets(selection: str, definitions: dict[str, set[str]]) -> tuple[str, ...]:
    found = []
    for match in REF.finditer(selection):
        snippets = {match[2]} if match[2] else definitions.get(named(match), set())
        if len(snippets) == 1:  # Missing or ambiguous named citation is not evidence.
            found.append(next(iter(snippets)))
    return tuple(found)


def matches_reference(snippets: tuple[str, ...], work: dict) -> bool:
    for snippet in snippets:
        if work["id"].startswith("doi:"):
            if re.search(r"(?<!\w)" + re.escape(work["id"][4:])
                         + r"(?![\w/-]|\.[\w])", unquote(snippet), re.I):
                return True
        elif work["url"] and work["url"] in re.findall(r"https://[^\s\]<>]+", snippet):
            return True
        # A citation may point at an institutional copy under a different URL.
        # Use its exact published title, not an approximate textual match.
        if work["id"].startswith("doi:") and f" {id_text(work['title'])} " in f" {id_text(snippet)} ":
            return True
    return False


def has_ref(page: str, selection: str, work: dict) -> bool:
    return matches_reference(citation_snippets(selection, named_references(page)), work)


def normalize_link(link: dict, shape: str) -> tuple[str, str, str, str, str, str]:
    if shape == "claim_reference_links":
        article = required(link, "article")
        presentation = required(link, "presentation")
        if presentation not in (article, article + "/Simple", article + "/Technical"):
            raise ValueError("claim presentation does not belong to its article")
        return (required(link, "predicate"), "claim", article, presentation,
                required(link, "locator"), required(link, "claim"))
    kind = required(link, "target_kind")
    presentation, _, locator = required(link, "target").partition("#")
    claim = required(link, "claim") if kind == "claim" else ""
    if kind != "claim" and locator:
        raise ValueError("article and concept associations do not identify claim sections")
    base, _, suffix = presentation.rpartition("/")
    article = base if suffix in ("Simple", "Technical") else presentation
    return required(link, "relation"), kind, article, presentation, locator, claim


def collect(root: Path, ledgers: list[Path]) -> tuple[list[dict], list[dict]]:
    # Reuse successful source extractions for this export only. Keys include
    # the exact presentation and heading; named references cannot cross pages.
    @cache
    def source(title: str) -> str:
        return wiki_text(root, title)

    @cache
    def definitions(title: str) -> dict[str, set[str]]:
        return named_references(source(title))

    @cache
    def scoped_snippets(title: str, locator: str) -> tuple[str, ...]:
        selection = section(source(title), locator)
        return citation_snippets(selection, definitions(title))

    output: list[dict] = []
    diagnostics: list[dict] = []
    identities: dict[str, dict] = {}
    batches = []
    for path in ledgers:
        source_bytes = path.read_bytes()
        ledger = json.loads(source_bytes.decode("utf-8"))
        provenance = (hashlib.sha256(source_bytes).hexdigest(), path.name)
        local_ids = set()
        for record in ledger["references"]:
            work = reference(record)
            key = work["id"]
            if key in local_ids:
                raise ValueError(f"{path.name}: duplicate reference {key}")
            local_ids.add(key)
            existing = identities.setdefault(key, work)
            if ((id_text(existing["title"]), existing["url"], existing["part_of"])
                    != (id_text(work["title"]), work["url"], work["part_of"])):
                raise ValueError(f"reference identity or parent-work conflict for {key}")
        keys = [k for k in ("links", "claim_reference_links") if k in ledger]
        if len(keys) != 1:
            raise ValueError(f"{path.name}: expected exactly one known association collection")
        batches.append((path, ledger, keys[0], local_ids, provenance))
    for item in identities.values():
        parent = identities.get(item["part_of"])
        if parent and parent["part_of"]:
            raise ValueError(f"{item['id']}: part_of must directly name a parent work, not a passage")
    for path, ledger, shape, local_ids, provenance in batches:
        # Verification is scoped to this ledger, not copied from another discovery.
        works = {w["id"]: w for w in map(reference, ledger["references"])}
        for link in ledger[shape]:
            try:
                key = required(link, "reference_id")
                if key[:4].lower() == "doi:":
                    key = key.casefold()
                if key not in local_ids:
                    raise ValueError("association refers to an undeclared reference")
                work = works[key]
                pred, kind, article, presentation, locator, claim = normalize_link(link, shape)
                if KINDS.get(pred) != kind:
                    raise ValueError(f"unsupported relation and target-kind pair: {pred}/{kind}")
                if evidence_status(work["verification"]) not in (("content", "identity") if pred == "about" else ("content",)):
                    raise ValueError("verification does not qualify for this relation")
                source(article)
                source(presentation)
                if pred == "about":
                    if presentation != article:
                        raise ValueError("concept relation points to a reader presentation")
                    subject_iri, predicate_iri = uri("work", key), DCT + "subject"
                    object_iri = uri("concept", article)
                else:
                    if not matches_reference(scoped_snippets(presentation, locator), work):
                        raise ValueError("reference not found in the scoped source citations")
                    subject_iri = (uri("claim", "/".join((presentation, locator, claim))) if kind == "claim"
                                   else uri("article", presentation))
                    predicate_iri, object_iri = DCT + "references", uri("work", key)
                row = dict(zip(COLUMNS, (
                    key, work["title"], work["url"], work["verification"],
                    json.dumps(work["discovered_via"], ensure_ascii=False), pred, kind, article,
                    presentation, locator, claim, subject_iri, predicate_iri, object_iri,
                )))
                row["alternate_source_url"] = work["alternate_url"]
                row["part_of"] = work["part_of"]
                row["work_id"] = work["part_of"] or key
                row["_ledgers"] = [provenance]
                output.append(row)
            except ValueError as err:
                diagnostics.append({"ledger": path.name, "association": link, "reason": str(err)})
    # Sort by every projected column, so reversing inputs cannot change the export.
    unique = {}
    for row in output:
        key = tuple(row[column] for column in WORK_COLUMNS)
        if key in unique:
            unique[key]["_ledgers"] = sorted(set(unique[key]["_ledgers"] + row["_ledgers"]))
        else:
            unique[key] = row
    return [unique[key] for key in sorted(unique)], diagnostics



def ntriples(rows: list[dict]) -> str:
    """Serialize real RDF 1.1 N-Triples without a runtime dependency.

    Reifying the generic triple preserves the ledger's typed assessment;
    neither the generic RDF predicate nor reification asserts truth.
    """
    triples: set[tuple[str, str, str]] = set()

    def term(iri: str) -> str:
        return f"<{iri}>"

    def node(subject: str, predicate: str, obj: str) -> None:
        triples.add((term(subject), term(predicate), term(obj)))

    def literal(subject: str, predicate: str, value: str) -> None:
        if value:
            triples.add((term(subject), term(predicate), json.dumps(value, ensure_ascii=False)))

    for row in rows:
        s, p, o = (row[key] for key in ("subject_iri", "predicate_iri", "object_iri"))
        node(s, p, o)
        typed_relation = uri("relation", row["relation"])
        statement = uri("evidence-statement", json.dumps(
            [s, p, o, row["relation"], row["verification"], row["discovered_via"]], ensure_ascii=False,
        ))
        node(statement, RDF + "type", RDF + "Statement")
        node(statement, RDF + "subject", s)
        node(statement, RDF + "predicate", p)
        node(statement, RDF + "object", o)
        node(statement, DCT + "type", typed_relation)
        literal(typed_relation, DCT + "identifier", row["relation"])
        literal(statement, DCT + "description", row["verification"])
        for lead in json.loads(row["discovered_via"]):
            literal(statement, DCT + "description", "Discovery lead: " + lead)
        for digest, filename in row["_ledgers"]:
            ledger = uri("audit-ledger", digest)
            node(statement, PROV + "wasDerivedFrom", ledger)
            literal(ledger, DCT + "identifier", "sha256:" + digest)
            literal(ledger, DCT + "title", filename)

        work = s if row["relation"] == "about" else o
        target = o if work == s else s
        literal(work, DCT + "identifier", row["reference_id"])
        literal(work, DCT + "title", row["reference_title"])
        literal(work, DCT + "identifier", row["source_url"])
        literal(work, DCT + "identifier", row["alternate_source_url"])
        if row["part_of"]:
            parent = uri("work", row["work_id"])
            node(work, DCT + "isPartOf", parent)
            literal(parent, DCT + "identifier", row["work_id"])
        literal(target, DCT + "title", row["presentation"])
        literal(target, DCT + "description", row["claim"])
        if row["locator"]:
            literal(target, DCT + "description", "Section: " + row["locator"])

    return "".join(f"{subject} {predicate} {obj} .\n" for subject, predicate, obj in sorted(triples))


def counts(rows: list[dict], rejected: list[dict]) -> dict:
    return {
        "exported_rows": len(rows),
        "selected_reference_records": len({row["reference_id"] for row in rows}),
        "selected_works": len({row["work_id"] for row in rows}),
        "rejected": rejected,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ledgers", nargs="+", type=Path)
    parser.add_argument("--root", default=ROOT, type=Path)
    parser.add_argument("--format", default="tsv", choices=("tsv", "tsv-work", "nt"))
    args = parser.parse_args()
    try:
        rows, rejected = collect(args.root, args.ledgers)
    except (KeyError, TypeError, ValueError, OSError) as err:
        print(f"Invalid input: {err}", file=sys.stderr)
        return 2
    if args.format == "nt":
        sys.stdout.write(ntriples(rows))
    else:
        writer = csv.DictWriter(sys.stdout, fieldnames=WORK_COLUMNS if args.format == "tsv-work" else COLUMNS, delimiter="\t",
                                lineterminator="\n", extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)
    print(json.dumps(counts(rows, rejected), ensure_ascii=False), file=sys.stderr)
    return int(bool(rejected))


if __name__ == "__main__":
    sys.exit(main())
