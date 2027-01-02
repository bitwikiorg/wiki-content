"""Two narrow workbench projections over resolved, authored source edges."""
from __future__ import annotations

import html
import re
from types import MappingProxyType

QUERY_SOURCE = MappingProxyType({
    "Markov chain": """{{#ask:
 [[Markov chain]]
 |?Depends on=Depends on
 |?Related to=Related to
 |format=table
 |mainlabel=Knowledge object
 |limit=1
}}""",
    "Poisson process": """{{#ask:
 [[Related to::Poisson process]]
 |?Domain
 |format=table
 |mainlabel=Related knowledge object
 |limit=12
 |default=''No incoming relationships have been asserted.''
}}""",
})


def query_key(source: str) -> str:
    return re.sub(r"\s+", " ", source.strip())


def relation_rows(title: str, graph: dict, domains: dict[str, str]) -> tuple[tuple[str, ...], list[tuple[str, ...]]]:
    """Return a table for a fixed source question, not a general SMW evaluator."""
    names = {node["id"]: node["title"] for node in graph["nodes"]}
    if title not in names.values():
        return (), []
    if title not in QUERY_SOURCE:
        return (), []
    edges = {
        (names[e["source"]], e["type"], names[e["target"]])
        for e in graph["edges"]
        if e["layer"] == "semantic" and e["resolved"]
        and e["source"] in names and e["target"] in names
        and (names[e["source"]] == title or names[e["target"]] == title)
    }
    if title == "Markov chain":
        headers = ("Knowledge object", "Depends on", "Related to")
        cells = [
            ", ".join(sorted({b for a, p, b in edges if a == title and p == prop}))
            for prop in headers[1:]
        ]
        return headers, [(title, *cells)]
    headers = ("Related knowledge object", "Domain")
    matches = sorted({a for a, p, b in edges if p == "Related to" and b == title})[:12]
    rows = [(a, ", ".join(dict.fromkeys(v.strip() for v in domains.get(a, "").split(",") if v.strip())))
            for a in matches]
    return headers, rows


def result_markup(title: str, graph: dict, domains: dict[str, str]) -> dict[str, str]:
    headers, rows = relation_rows(title, graph, domains)
    if not headers:
        return {}
    caption = "Source-graph preview; native Semantic MediaWiki query not executed."
    table = (
        f'<table class="wikitable"><caption>{caption}</caption><thead><tr>'
        + "".join(f'<th scope="col">{html.escape(cell)}</th>' for cell in headers)
        + "</tr></thead><tbody>"
        + "".join("<tr>" + "".join(f"<td>{html.escape(cell or 'Not asserted')}</td>" for cell in row)
                  + "</tr>" for row in rows)
        + "</tbody></table>"
    ) if rows else f"<p>{caption} No resolved matching assertions in this draft.</p>"
    return {query_key(QUERY_SOURCE[title]): table}
