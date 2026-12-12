#!/usr/bin/env python3
"""Optional isolated RDFLib smoke for the process/causality/learning batch.

Pass an N-Triples export containing the two reviewed baseline ledgers.
RDFLib is an optional local verification tool, not a BITwiki dependency.
"""
from __future__ import annotations

import argparse
import hashlib
from pathlib import Path

PREFIXES = """
PREFIX dcterms: <http://purl.org/dc/terms/>
PREFIX rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#>
PREFIX prov: <http://www.w3.org/ns/prov#>
"""
CLAIM = "Adding focused review of key information reduced the far-transfer retrieval-practice advantage."
DOI = "doi:10.3389/fpsyg.2016.01977"

ASSESSMENTS = PREFIXES + """
SELECT ?presentation ?role ?ledgerDigest
WHERE {
  ?claim dcterms:description ?exactClaim ;
         dcterms:title ?presentation ;
         dcterms:references ?work .
  ?work dcterms:identifier ?exactWork .
  ?statement a rdf:Statement ;
             rdf:subject ?claim ;
             rdf:predicate dcterms:references ;
             rdf:object ?work ;
             dcterms:type/dcterms:identifier ?role ;
             prov:wasDerivedFrom/dcterms:identifier ?ledgerDigest .
}
ORDER BY ?presentation ?role ?ledgerDigest
"""

GENERIC_EXACT = PREFIXES + """
SELECT (COUNT(DISTINCT ?claim) AS ?count) WHERE {
  ?claim dcterms:description ?exactClaim ; dcterms:references ?work .
  ?work dcterms:identifier ?exactWork .
}
"""

CANDIDATE = PREFIXES + """
ASK { ?resource dcterms:identifier "doi:10.1080/00224065.1991.11979279" }
"""

WRONG_ASSESSMENT = PREFIXES + """
ASK {
  ?claim dcterms:description ?exactClaim .
  ?work dcterms:identifier ?exactWork .
  ?statement rdf:subject ?claim ;
             rdf:object ?work ;
             dcterms:type/dcterms:identifier "supports_claim" .
}
"""


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("rdf_file", type=Path)
    parser.add_argument("--ledger", type=Path, default=(
        Path(__file__).resolve().parents[1] / "data/reference-audit/causality-learning.json"
    ))
    args = parser.parse_args()
    try:
        import rdflib
    except ImportError:
        parser.exit(2, "RDFLib is required in a separate verification environment.\n")

    graph = rdflib.Graph().parse(args.rdf_file, format="nt")
    bindings = {"exactClaim": rdflib.Literal(CLAIM), "exactWork": rdflib.Literal(DOI)}
    rows = [tuple(map(str, line)) for line in graph.query(ASSESSMENTS, initBindings=bindings)]
    if [(page, role) for page, role, _ in rows] != [
        ("Learning/Simple", "qualifies"), ("Learning/Technical", "qualifies"),
    ] or len({digest for _, _, digest in rows}) != 1:
        raise SystemExit(f"Unexpected source/claim assessments: {rows!r}")

    digest = rows[0][2]
    if digest != "sha256:" + hashlib.sha256(args.ledger.read_bytes()).hexdigest():
        raise SystemExit(f"Missing content-addressed ledger provenance: {digest}")
    generic = list(graph.query(GENERIC_EXACT, initBindings=bindings))
    if len(generic) != 1 or int(generic[0][0]) != 2:
        raise SystemExit(f"Expected two generic references: {generic!r}")

    if bool(graph.query(CANDIDATE)) or bool(graph.query(WRONG_ASSESSMENT, initBindings=bindings)):
        raise SystemExit("An unselected candidate or an unsupported assessment appeared in the graph")
    print(f"RDFLib {rdflib.__version__}: {len(graph)} RDF triples; 2 generic references; "
          f"2 qualifying associations with {digest}; no support promotion or unselected candidate")


if __name__ == "__main__":
    main()
