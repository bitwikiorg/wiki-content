#!/usr/bin/env python3
"""Project reviewed evidence and authored semantic edges to a bounded DOT graph."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import textwrap
from pathlib import Path

ROLE_STYLE = {
    "concept": ("box", "#dbeafe"),
    "article": ("box", "#f3f4f6"),
    "claim": ("note", "#fef3c7"),
    "work": ("folder", "#e0f2fe"),
    "passage": ("note", "#e0f2fe"),
}


def graphviz_neighborhood(subject: str, graph: dict, evidence: list[dict], limit: int) -> str:
    titles = {row["id"]: row["title"] for row in graph["nodes"]}
    if subject not in titles.values():
        raise ValueError(f"unknown projected subject: {subject}")
    if not 1 <= limit <= 50:
        raise ValueError("limit must be between 1 and 50")
    nodes = {}
    edges = set()

    def node(kind: str, key: str, label: str):
        digest = hashlib.sha256((kind + "\x00" + key).encode()).hexdigest()
        name = kind + "_" + digest[:24]
        nodes[name] = kind, label
        return name

    def wrap(value):
        return "\n".join(textwrap.fill(line, width=45, break_long_words=False, break_on_hyphens=False)
                         for line in value.splitlines())

    def article_node(presentation):
        label = presentation + ("\nCanonical article" if presentation == subject else "")
        return node("article", presentation, label)

    def arrow(a, b, name, style):
        edges.add((a, b, name, style))

    root = node("concept", subject, subject)
    authored = set()
    for edge in graph["edges"]:
        if edge.get("layer") != "semantic" or not edge.get("resolved"):
            continue
        a, b = titles.get(edge["source"]), titles.get(edge["target"])
        if a and b and subject in (a, b):
            authored.add((a, edge["type"], b))
    for a, predicate, b in sorted(authored)[:limit]:
        arrow(node("concept", a, a), node("concept", b, b), predicate, "solid")

    projections = sorted({
        (r["relation"], r["target_kind"], r["presentation"], r["locator"],
         r["claim"], r["reference_id"], r["reference_title"], r.get("part_of") or "")
        for r in evidence if r["article"] == subject
    })
    for role, kind, presentation, locator, claim, reference, title, parent in projections[:limit]:
        if parent:
            work = node("passage", reference, title + "\n" + reference)
            arrow(work, node("work", parent, parent), "part of work", "dashed")
        else:
            work = node("work", reference, title + "\n" + reference)
        if kind == "concept" and role == "about":
            arrow(work, root, "about", "dashed")
        elif kind == "article" and role == "cited_by":
            page = article_node(presentation)
            arrow(page, root, "presentation of", "dotted")
            arrow(work, page, "cited by", "dashed")
        elif kind == "claim" and claim:
            page = article_node(presentation)
            target = node("claim", "\x00".join((presentation, locator, claim)), (locator or "Article-level claim") + "\n" + claim)
            arrow(page, root, "presentation of", "dotted")
            arrow(page, target, "states", "dotted")
            arrow(work, target, role, "dashed")
        else:
            raise ValueError(f"unsupported evidence projection: {kind}/{role}")

    def quoted(x: str):
        return json.dumps(x, ensure_ascii=False)

    header = "Authored links (solid); article structure (dotted); ledger associations (dashed)."
    if max(len(authored), len(projections)) > limit:
        header += f" Limited to {limit} per input layer."
    out = ["digraph evidence {", "  rankdir=LR;", f"  labelloc=t; label={quoted(header)};",
           '  node [style=filled, fontname="sans-serif"]; edge [fontname="sans-serif"];']
    for name, (kind, label) in sorted(nodes.items()):
        shape, fill = ROLE_STYLE[kind]
        out.append(f'  {name} [shape={shape}, fillcolor="{fill}", label={quoted(wrap(label))}];')
    for a, b, label, style in sorted(edges):
        out.append(f"  {a} -> {b} [style={style}, label={quoted(label)}];")
    return "\n".join([*out, "}", ""])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("subject")
    parser.add_argument("--graph", required=True, type=Path)
    parser.add_argument("--evidence", required=True, type=Path)
    parser.add_argument("--limit", type=int, default=12)
    args = parser.parse_args()
    try:
        graph = json.loads(args.graph.read_text(encoding="utf-8"))
        with args.evidence.open(encoding="utf-8", newline="") as src:
            evidence = list(csv.DictReader(src, delimiter="\t"))
        print(graphviz_neighborhood(args.subject, graph, evidence, args.limit), end="")
    except (KeyError, TypeError, OSError, ValueError) as e:
        parser.exit(2, f"Could not build the neighborhood: {e}\n")


if __name__ == "__main__":
    main()
