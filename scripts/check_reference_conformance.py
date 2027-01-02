#!/usr/bin/env python3
"""Cross-check reviewed work-aware TSV and RDF outputs from the same ledgers.

Generate TSV with export_reference_evidence.py --format tsv-work and RDF
with --format nt. RDFLib is optional in an isolated Python environment.
This checks projection fidelity, not claim truth or native wiki execution.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from pathlib import Path

from export_reference_evidence import DCT, KINDS, PROV, RDF, WORK_COLUMNS, uri

LOCAL_IRI = re.compile(r"urn:uuid:[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}")


def expected(rows):
    tables = {key: set() for key in ("edges", "roles", "assessment_notes", "parts", "identifiers", "titles", "descriptions")}
    for row in rows:
        s, p, o = (row[key] for key in ("subject_iri", "predicate_iri", "object_iri"))
        role = row["relation"]
        if not all(LOCAL_IRI.fullmatch(resource) for resource in (s, o)):
            raise ValueError("expected canonical local workbench URNs")
        if KINDS.get(role) != row["target_kind"] or p != DCT + ("subject" if role == "about" else "references"):
            raise ValueError("invalid relation or target kind in work TSV")
        tables["edges"].add((s, p, o))
        tables["roles"].add((s, p, o, role))
        leads = json.loads(row["discovered_via"])
        if not isinstance(leads, list) or not leads or any(not isinstance(x, str) or not x for x in leads):
            raise ValueError("invalid discovery notes in work TSV")
        for note in [row["verification"], *("Discovery lead: " + lead for lead in leads)]:
            tables["assessment_notes"].add((s, p, o, role, note))
        work, target = (s, o) if role == "about" else (o, s)
        for value in (row["reference_id"], row["source_url"], row["alternate_source_url"]):
            if value:
                tables["identifiers"].add((work, value))
        tables["titles"].update(((work, row["reference_title"]), (target, row["presentation"])))
        for value in (row["claim"], "Section: " + row["locator"] if row["locator"] else ""):
            if value:
                tables["descriptions"].add((target, value))
        if row["work_id"] != (row["part_of"] or row["reference_id"]):
            raise ValueError("work TSV disagrees with its declared parent-work identity")
        if row["part_of"]:
            parent = uri("work", row["work_id"])
            tables["parts"].add((work, parent))
            tables["identifiers"].add((parent, row["work_id"]))
    return tables


def observed(graph, planned):
    """Execute standard SPARQL joins, not a reconstruction with Python filters."""
    prefixes = f"PREFIX dct: <{DCT}>\nPREFIX rdf: <{RDF}>\nPREFIX prov: <{PROV}>\n"

    def select(query):
        return {tuple(map(str, row)) for row in graph.query(prefixes + query)}

    reified = """
        ?record a rdf:Statement ; rdf:subject ?s ; rdf:predicate ?p ;
                rdf:object ?o ; dct:type/dct:identifier ?role .
    """
    typed = select("SELECT ?record ?s ?p ?o ?role WHERE { " + reified + " }")
    out = {
        "edges": select("SELECT ?s ?p ?o WHERE { VALUES ?p { dct:references dct:subject } ?s ?p ?o . }"),
        "roles": {row[1:] for row in typed},
        "assessment_notes": select(
            "SELECT ?s ?p ?o ?role ?note WHERE { " + reified + " ?record dct:description ?note . }"
        ),
        "parts": select("SELECT ?passage ?work WHERE { ?passage dct:isPartOf ?work . }"),
    }
    all_statements = select("SELECT ?record WHERE { ?record a rdf:Statement . }")
    if all_statements != {(row[0],) for row in typed}:
        raise ValueError("incomplete typed RDF statement")
    sourced = select("""
        SELECT ?record WHERE {
          ?record a rdf:Statement ; prov:wasDerivedFrom/dct:identifier ?digest .
          FILTER REGEX(STR(?digest), "^sha256:[0-9a-f]{64}$")
        }
    """)
    if not all_statements or sourced != all_statements:
        raise ValueError("missing content-addressed provenance on an RDF statement")
    # Compare only linked resource metadata. Exclude the statement-level
    # verification text and separate ledger identifiers from resource checks.
    for label, prop in (("identifiers", "identifier"), ("titles", "title"), ("descriptions", "description")):
        nodes = {row[0] for row in planned[label]}
        # Build values from RDF URI terms, with no arbitrary TSV text in query syntax.
        from rdflib import URIRef
        if any(not LOCAL_IRI.fullmatch(node) for node in nodes):
            raise ValueError("expected local workbench URNs for linked resources")
        if nodes:
            values = " ".join(URIRef(node).n3() for node in sorted(nodes))
            out[label] = select(f"SELECT ?node ?value WHERE {{ VALUES ?node {{ {values} }} ?node dct:{prop} ?value . }}")
        else:
            out[label] = set()
    return out


def differences(planned, actual):
    report = {}
    for facet in planned:
        missing, extra = planned[facet] - actual[facet], actual[facet] - planned[facet]
        if missing or extra:
            report[facet] = {
                "missing": len(missing), "extra": len(extra),
                "sample_missing": sorted(missing)[:2], "sample_extra": sorted(extra)[:2],
            }
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tsv", type=Path, help="work-aware TSV from --format tsv-work")
    parser.add_argument("rdf", type=Path, help="RDF N-Triples from --format nt for the same input")
    args = parser.parse_args()
    try:
        import rdflib
    except ImportError:
        parser.exit(2, "RDFLib is required in a separate verification environment.\n")
    try:
        with args.tsv.open(encoding="utf-8", newline="") as src:
            reader = csv.DictReader(src, delimiter="\t")
            if reader.fieldnames != list(WORK_COLUMNS):
                raise ValueError("expected the exact work-aware TSV header")
            rows = list(reader)
        if not rows or any(None in row or None in row.values() for row in rows):
            raise ValueError("work-aware TSV must contain complete association rows")
        planned = expected(rows)
        graph = rdflib.Graph().parse(args.rdf, format="nt")
        report = differences(planned, observed(graph, planned))
    except (OSError, ValueError, KeyError, rdflib.exceptions.ParserError) as exc:
        parser.exit(2, f"Unable to compare projections: {exc}\n")
    print(json.dumps({
        "TSV_rows": len(rows), "RDF_triples": len(graph),
        "distinct_works": len({r["work_id"] for r in rows}),
        "checked": {label: len(values) for label, values in planned.items()},
        "differences": report,
    }, ensure_ascii=False))
    return int(bool(report))


if __name__ == "__main__":
    sys.exit(main())
