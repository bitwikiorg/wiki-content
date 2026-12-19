#!/usr/bin/env python3
"""Optional native SPARQL smoke for the measurement-only evidence export.

Generate the graph with export_reference_evidence.py --format nt and just
data/reference-audit/measurement-accuracy.json. RDFLib is an isolated test
dependency; it is not required by the export or BITwiki.
"""
import argparse
from pathlib import Path

PREFIX = "PREFIX dct: <http://purl.org/dc/terms/>\n"
VIM_SECTIONS = {3, 9, 13, 14, 15, 18, 24, 26, 39, 41}
VIM_WORK = "standard:jcgm-200-2012"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("rdf_file", type=Path)
    args = parser.parse_args()
    try:
        import rdflib
    except ImportError:
        parser.exit(2, "RDFLib is required in a separate verification environment.\n")

    graph = rdflib.Graph().parse(args.rdf_file, format="nt")
    vim = graph.query(PREFIX + """
        SELECT DISTINCT ?passage ?id ?url ?work WHERE {
          ?local dct:references ?passage .
          ?passage dct:isPartOf ?work ; dct:identifier ?id, ?url .
          ?work dct:identifier "standard:jcgm-200-2012" .
          FILTER(STRSTARTS(STR(?id), "url:vim3-"))
          FILTER(STRSTARTS(STR(?url), "https://jcgm.bipm.org/vim/en/"))
        }
    """)
    rows = list(vim)
    actual = {(str(r.id), str(r.url)) for r in rows}
    expected = {(f"url:vim3-2-{i}", f"https://jcgm.bipm.org/vim/en/2.{i}.html") for i in VIM_SECTIONS}
    if actual != expected or len({r.passage for r in rows}) != 10 or len({r.work for r in rows}) != 1:
        raise SystemExit(f"Unexpected VIM passage/work grouping: {rows!r}")

    measured = list(graph.query(PREFIX + """
        SELECT (COUNT(DISTINCT ?passage) AS ?records) (COUNT(DISTINCT ?work) AS ?works) WHERE {
          ?local dct:references ?passage .
          OPTIONAL { ?passage dct:isPartOf ?parent . }
          BIND(COALESCE(?parent, ?passage) AS ?work)
        }
    """))
    if [tuple(map(int, r)) for r in measured] != [(16, 6)]:
        raise SystemExit(f"Unexpected exact reference/work counts: {measured!r}")

    for query in (
        'ASK { ?local dct:references ?work . ?work dct:identifier "standard:jcgm-200-2012" . }',
        'ASK { ?record dct:identifier "url:vim3-2-20" . }',
    ):
        if bool(graph.query(PREFIX + query)):
            raise SystemExit(f"An inferred parent citation or an unused locator leaked: {query}")

    aliases = list(graph.query(PREFIX + """
        SELECT ?url WHERE {
          ?work dct:identifier "doi:10.59161/jcgm101-2008", ?url .
          FILTER(STRSTARTS(STR(?url), "https://www.bipm.org/"))
        }
    """))
    if len(aliases) != 1 or not str(aliases[0].url).endswith("#page=36"):
        raise SystemExit("Missing the alternate page locator on the Monte Carlo report")
    print(f"RDFLib {rdflib.__version__}: 10 selected VIM passages → 1 work; "
          f"16 selected reference records → 6 works; no inferred parent citation; alternate locator retained")


if __name__ == "__main__":
    main()
