"""Opt-in, static evidence neighborhood; never writes canonical article data."""
from __future__ import annotations

import importlib.util
import json
from html import escape
from pathlib import Path
from urllib.parse import quote

LINK = '<a href="./evidence/index.html">Evidence preview</a>'
ANCHOR = '<a href="#/graph">Graph</a>'
STYLE = """
body{font:1rem/1.55 system-ui,sans-serif;color:#202124;background:#fff;margin:2rem auto;max-width:74rem;padding:0 1rem}
a{color:#1356a3}code{overflow-wrap:anywhere}th,td{text-align:left;vertical-align:top;padding:.6rem;border:1px solid #888}
table{border-collapse:collapse;min-width:40rem}table caption{text-align:left;font-weight:bold;padding:.5rem 0}
.table-scroll{overflow:auto;max-width:100%}.muted{color:#484c51}ul{padding-left:1.5rem}
"""


def repo_script(root: Path, name: str):
    # Internal call sites name fixed repository code paths, never CLI-selected modules.
    spec = importlib.util.spec_from_file_location("_bitwiki_" + name, root / "scripts" / (name + ".py"))
    if spec is None or spec.loader is None:
        raise ValueError("unable to load the repository evidence utility")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def collect_preview(root: Path, graph: dict, subject: str, ledgers: list[Path]) -> tuple[dict, str]:
    home = (root / "data" / "reference-audit").resolve()
    files = sorted({p.resolve() for p in ledgers})
    # No private/scratch input may accidentally become an inspectable site asset.
    if not files or any(p.parent != home or p.suffix != ".json" or not p.is_file() for p in files):
        raise ValueError("evidence preview requires JSON ledgers from data/reference-audit/")
    nodes = {n["id"]: n for n in graph["nodes"]}
    matches = [n for n in nodes.values() if n["title"] == subject and n["namespace"] == "Main"]
    if len(matches) != 1:
        raise ValueError("evidence subject must match one canonical Main-space article title")
    center = matches[0]
    tool = repo_script(root, "export_reference_evidence")
    rows, rejected = tool.collect(root, files)
    if rejected:
        raise ValueError(f"{len(rejected)} ledger associations were rejected; run the reference exporter for details")
    chosen = [
        {**{k: row[k] for k in tool.WORK_COLUMNS},
         "audit_ledgers": [{"sha256": digest, "basename": name} for digest, name in row["_ledgers"]]}
        for row in rows if row["article"] == subject
    ]
    if not chosen:
        raise ValueError(f"no selected evidence associations for {subject}")
    edges = sorted({
        (nodes[e["source"]]["title"], e["type"], nodes[e["target"]]["title"])
        for e in graph["edges"]
        if e["layer"] == "semantic" and e["resolved"]
        and e["source"] in nodes and e["target"] in nodes
        and center["id"] in (e["source"], e["target"])
    })
    report = {
        "subject": subject,
        "page_id": center["id"],
        "authority": "Inspection only; authored article assertions and reviewed ledger associations are distinct",
        "counts": tool.counts(chosen, []),
        "authored_edges": [dict(zip(("source", "predicate", "target"), edge)) for edge in edges],
        "evidence_associations": chosen,
    }
    # Reuse the standalone renderer's wrapping, quoting and semantic layering.
    renderer = repo_script(root, "render_evidence_neighborhood")
    return report, renderer.graphviz_neighborhood(subject, graph, chosen, limit=12)


def render(data: dict) -> str:
    subject = escape(data["subject"])
    page = quote(data["page_id"], safe="")
    edges = "".join(
        f"<li>{escape(e['source'])} → <strong>{escape(e['predicate'])}</strong> → {escape(e['target'])}</li>"
        for e in data["authored_edges"]
    )
    authored = f"<ul>{edges}</ul>" if edges else "<p>No resolved one-hop authored semantic edge for this article.</p>"
    rows = []
    for row in data["evidence_associations"]:
        title = escape(row["reference_title"])
        source = row["source_url"]
        reference = f'<a href="{escape(source, quote=True)}" rel="noreferrer">{title}</a>' if source.startswith("https://") else title
        target = row["presentation"] + (" § " + row["locator"] if row["locator"] else "")
        kind = f"{row['relation']} ({row['target_kind']})"
        work = f"<br><span>Work: <code>{escape(row['work_id'])}</code></span>" if row["part_of"] else ""
        rows.append(
            f"<tr><td>{reference}{work}</td><td><strong>{escape(kind)}</strong><br>{escape(target)}"
            f"<br>{escape(row['claim'])}</td><td>{escape(row['verification'])}</td></tr>"
        )
    counts = data["counts"]
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<title>Evidence neighborhood: {subject}</title><style>{STYLE}</style></head>
<body><main>
<nav aria-label="Evidence preview"><a href="../#/page/{page}">Back to staged article</a></nav>
<h1>Evidence neighborhood: {subject}</h1>
<p>Inspection only. An authored semantic edge is a source assertion. A ledger association records how a reference was assessed. Neither proves a claim, and distinct works are not necessarily independent evidence.</p>
<ul><li><a href="./neighborhood.json">Download neighborhood JSON</a></li><li><a href="./neighborhood.dot">Download Graphviz DOT source</a> (solid: authored edge; dotted: article structure; dashed: ledger association; at most 12 associations and 12 authored edges).</li></ul>
<h2>Authored semantic edges</h2>{authored}
<h2>Reviewed reference associations</h2>
<p>{counts['exported_rows']} association rows, {counts['selected_reference_records']} reference records, and {counts['selected_works']} distinct declared works.</p>
<div class="table-scroll"><table><caption>Ledger associations for {subject}</caption>
<thead><tr><th scope="col">Reference</th><th scope="col">Role and target</th><th scope="col">Verification recorded</th></tr></thead>
<tbody>{''.join(rows)}</tbody></table></div>
</main></body></html>
"""


def write_preview(site: Path, data: dict, graph_source: str) -> None:
    target = site / "evidence"
    target.mkdir()
    (target / "neighborhood.json").write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (target / "neighborhood.dot").write_text(graph_source, encoding="utf-8")
    (target / "index.html").write_text(render(data), encoding="utf-8")
    index = site / "index.html"
    html = index.read_text(encoding="utf-8")
    if html.count(ANCHOR) != 1:
        raise ValueError("cannot find the unique workbench navigation insertion point")
    index.write_text(html.replace(ANCHOR, ANCHOR + "\n      " + LINK), encoding="utf-8")
