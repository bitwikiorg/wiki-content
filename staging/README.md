# BITwiki staging workbench

This directory contains an **inspectable micro-staging projection for BITwiki/MediaWiki**.

It is a workshop, validator, graph explorer, and promotion preview. It is **not** a replacement wiki, not a second semantic authority, and not the final publication/runtime system.

The governing question is:

> What will this knowledge become if we promote it, what is it connected to, and how do we display it?

## Authority boundary

The existing repository structure remains the deployable MediaWiki source:

```text
Main/
BITwiki/
Template/
Property/
Concept/
Category/
Module/
MediaWiki/
SMWSchema/
manifest.json
bitwiki-runtime-schema.json
```

The staging system reads those surfaces and emits derived artifacts under `build/staging/`. It does not add frontmatter to `.mediawiki` files, write generated JSON beside source pages, or introduce a parallel ontology.

```text
MediaWiki-native source
        ↓ read only
staging/compiler/build.py
        ↓
build/staging/site/
        ↓
GitHub Pages / local static server
```

`build/` is transient generated output and must not become canonical source.

## Compact GitHub Pages landing page

The homepage is intentionally an at-a-glance index of canonical articles,
repository source pages, domains, and a small set of notable subjects. It does
not render the entire MediaWiki Main Page or load the whole graph at startup.

Startup fetches only `data/pages.json` and `data/build-meta.json`. Search
text and the graph load on demand. Directory results render 40 entries at a
time. Individual articles are loaded on selection. The original MediaWiki
Main Page is available as a regular source article.

The page is a read-only inspection preview, not a MediaWiki emulator. SMW
queries, Cargo queries, templates beyond supported static composition, and
Scribunto functions do not execute in the browser.

## Derived views

Each staged source object exposes five inspection modes:

- **Read** — approximate human preview using MediaWiki-like visual grammar.
- **Source** — exact repository source, kept first-class and directly inspectable.
- **Structure** — extracted identity, headings, categories, wikilinks, templates, modules, properties, and semantic relations.
- **Graph** — local graph neighborhood with semantic, structural, and runtime layers kept distinct.
- **Promote** — target MediaWiki title/content model, validation state, runtime dependencies, and deployment contract.

The static build also emits:

```text
data/pages.json
data/page/<stable-id>.json
data/ontology.json
data/graph.json
data/search.json
data/build-meta.json
```

These are inspection artifacts, not canonical facts independent of the source that generated them.

## Graph layers

The graph deliberately separates different kinds of connection:

- **semantic** — controlled SMW relationships from `bitwiki-runtime-schema.json`;
- **structural** — ordinary wiki links and category membership;
- **runtime** — template, Lua module, and property dependencies.

Unresolved targets remain visible as unresolved edges rather than silently disappearing.

## Read-only readiness audit

Run `python scripts/audit_staging_readiness.py` after the staging build. It emits an ignored, CI-uploaded `v2-staging-readiness.json` containing source-SHA-bound per-page K01–K18 diagnostic statuses. Missing typed links and resolvable citations are review leads, not automatic factual failures; editorial merit and the live MediaWiki runtime are never marked verified by a static build. The external comparative wiki and primary-source catalogs remain independent research assets in ChatGPT Library rather than an additional article canon.

## Local build

From repository root:

```bash
python staging/compiler/build.py
python -m http.server 8000 --directory build/staging/site
```

Then open `http://localhost:8000/`.

## Promotion safety

The workbench never writes to MediaWiki. Actual promotion remains governed by the existing deployment contract and tooling, including `scripts/deployment_plan.py` and `scripts/deploy_mediawiki.py`.

A successful staging build means only that the repository projection was generated successfully. It does not prove the remote MediaWiki runtime is synchronized or executable.

## Optional evidence neighborhood

```sh
python staging/compiler/build.py --out build/staging \
  --evidence-subject "Markov chain" \
  --evidence-ledger data/reference-audit/stochastic-chains.json
```

Open the generated **Evidence preview** link. It shows reviewed citation
assessments separately from resolved, one-hop authored semantic relationships.
Each evidence row links back to the presentation and, when recorded, the
exact section in the static reader. A sectionless row links to the page top.
The report includes readable tables, a JSON download with ledger digests, and
Graphviz DOT source (up to 12 associations and 12 authored edges). The
N-Triples download includes the full selected evidence slice and its ledger
digests; it does not export the separate authored edge layer. The example
SPARQL query lists distinct citation roles, reference records and declared
works, without treating topic links as citations. Solid
DOT edges are authored relationships, dotted edges describe article structure,
and dashed edges come from the reviewed ledger. These are inspection views, not proof of claims
or a native SMW, Cargo, or RDF query endpoint.

The preview is opt-in and takes exactly one canonical Main-space title. Supply
reviewed JSON files from `data/reference-audit/` only; repeat the ledger flag
for more than one. Invalid associations block the preview before the existing
output is replaced. Neither the normal nor the opt-in build needs Graphviz or
RDFLib. To render the DOT separately in a local environment with Graphviz:

```sh
dot -Tsvg build/staging/site/evidence/neighborhood.dot -o /tmp/bitwiki-neighborhood.svg
```


To run the downloaded example against the download in an isolated Python
environment with RDFLib (not a build dependency):

```sh
python -c 'from pathlib import Path; from rdflib import Graph; p=Path("build/staging/site/evidence"); print(Graph().parse(p/"neighborhood.nt", format="nt").query((p/"neighborhood.rq").read_text()).serialize(format="csv").decode(), end="")'
```

This queries a local reviewed-ledger projection, not native SMW or Cargo
storage. A declared canonical work groups source locators; counts of those
works do not measure independent corroboration.
