# Article evidence ledgers

These JSON ledgers record how a reference was found, what was checked, and which article, concept, or particular claim it informs. Discovery is not verification. An article-level citation is not an endorsement of every claim in the article.

## Queryable local export

From the repository root, pass reviewed ledgers explicitly:

```sh
python scripts/export_reference_evidence.py \
  data/reference-audit/process-capability-index.json \
  data/reference-audit/causality-learning.json > /tmp/bitwiki-reference-evidence.tsv
```

Use `--root` to check the same ledgers against a particular checkout. The program emits UTF-8 TSV on stdout and structured counts and rejected edges on stderr. Exit status 1 means at least one association could not be selected; its diagnostics remain with the export. Exit status 2 means malformed input. No wiki content or database is written.

Join on `reference_id` (DOIs are normalized case-insensitively). Read `relation` and `target_kind` together: a qualifying citation and a claim-support citation are different; `cited_by/article` alone establishes neither. The human-readable verification and discovery values remain in the export. Unlinked or candidate references stay in the ledger, not in the asserted association export.

Optional graph columns are explicit subject, predicate, and object IRIs. A citation projects as [DCMI `references`](https://www.dublincore.org/specifications/dublin-core/dcmi-terms/#http://purl.org/dc/terms/references) from the article or scoped claim record to the work. An explicit topic association projects as [DCMI `subject`](https://www.dublincore.org/specifications/dublin-core/dcmi-terms/#http://purl.org/dc/terms/subject) from the work to the concept. These are deliberately weaker statements than evidentiary support. The URNs identify local records and are not deployment routes; a changed claim or locator can generate a new URN.

The source check uses literal section headings and inline citations, including named reuse with one unambiguous definition. It does not expand Cite templates or transclusions, verify remote availability, match the exact claim sentence against the cited passage, or implement native RDF/SPARQL, SMW, or Cargo. Keep reviewed ledgers and human claim-source judgment authoritative.

## RDF and isolated SPARQL check

Choose `--format nt` for a dependency-free [RDF 1.1 N-Triples](https://www.w3.org/TR/n-triples/) projection. Alongside the weaker DCMI triples, RDF statement records retain each typed ledger assessment. Each statement points through [PROV-O `wasDerivedFrom`](https://www.w3.org/TR/prov-o/#wasDerivedFrom) to the content-addressed audit input. This is the provenance of the **assessment record**, not a replacement for the intellectual history or primary sources of its subject.

```sh
python scripts/export_reference_evidence.py --format nt \
  data/reference-audit/process-capability-index.json \
  data/reference-audit/causality-learning.json > /tmp/bitwiki-reference-evidence.nt
python scripts/check_reference_sparql.py /tmp/bitwiki-reference-evidence.nt
```

The last command uses an optional, independently installed RDFLib in an isolated Python environment. The repository and export itself add no dependency. The exact DOI-and-claim query must find the two Learning presentations, two generic references, and two qualifying assessments linked to the expected input ledger digest. Negative queries must find neither a support assertion for that pair nor the unselected Taguchi source. This exercises real SPARQL locally, not a BITwiki query endpoint, a native SMW export, or a Cargo table.

### Native-runtime rehearsal (not run by this exporter)

Use an isolated, disposable MediaWiki/MariaDB pair with new storage, loopback-only access, throwaway credentials, and versions pinned to a verified extension inventory. Import the draft's small dependency closure, including `Property:Provenance`, the Knowledge object template and its Lua modules, in [runbook order](../../docs/deployment.md). Run the existing MediaWiki API and browser checks against that local instance, then use native SMW to query the actual stored Text property and capture the page's RDF export. Compare identifiers and predicates explicitly; native SMW output and the reference-ledger projection are different graphs.

The repository has no active Cargo producer for this bridge. To test Cargo/MariaDB separately, use a differently named **temporary fixture table** (one row per evidence association) with verified work ID, association type, and target type as separate columns. Declare/store it only inside the disposable wiki, create/populate it using the pinned extension's [Cargo maintenance workflow](https://www.mediawiki.org/wiki/Extension:Cargo/Storing_data), and compare `#cargo_query` results with the fixture's expected positives and negatives. Do not revive the retired request table, assume extension presence from source, or deploy this fixture.

## Inspect evidence and authored relationships together

The local workbench exports separate semantic and navigation layers. To draw a
bounded neighborhood without treating ordinary links as semantic assertions:

```sh
python staging/compiler/build.py --out /tmp/bitwiki-workbench
python scripts/export_reference_evidence.py data/reference-audit/*.json > /tmp/bitwiki-reviewed.tsv
python scripts/render_evidence_neighborhood.py 'Markov chain' \
  --graph /tmp/bitwiki-workbench/site/data/graph.json \
  --evidence /tmp/bitwiki-reviewed.tsv | dot -Tsvg > /tmp/bitwiki-markov-evidence.svg
```

The graph includes only resolved, explicitly authored semantic edges touching
the named subject, and reviewed ledger associations for its presentations.
Line styles separate the two from article structure. Inverse, transitive, and
vocabulary-equivalence edges are not inferred. An empty layer is not proof
that relevant relationships or evidence do not exist. This is a local
Graphviz visualization, not the native Network or KnowledgeGraph extension.

## Count referenced works without losing passage addresses

A reference record can identify a precise passage of a larger work. Its
`part_of` value identifies that work without replacing the passage URI, source
URL, or claim locator. Use `--format tsv-work` to include both IDs and alternate
source locators; the default TSV column layout is unchanged. Export statistics
distinguish the number of selected reference records from the number of
distinct declared works. Neither count establishes independent corroboration.

For the metrology ledger, the exported VIM term pages retain distinct source
links but group under one published work. RDF describes those paths with
`dcterms:isPartOf`. The graph does not infer that an article cited the entire
work just because it cited one passage. Run the local check against the separate
metrology graph:

```sh
python scripts/export_reference_evidence.py --format nt \
  data/reference-audit/measurement-accuracy.json > /tmp/bitwiki-metrology.nt
python scripts/check_reference_work_sparql.py /tmp/bitwiki-metrology.nt
```

## Audit coverage between two draft commits

`python scripts/report_article_review_coverage.py BASE HEAD` reads the exact Git
objects and reports which changed Main-space sources have a comparative ledger
mapped to them, along with each ledger's reported access outcomes. It supports
both current cluster records and the earlier subject-level comparison format.
It also lists changed sources without a map so reviewers can prioritize them.
Use the starting draft commit as BASE to distinguish this work from other
content already on the branch. A mapped entry is an audit trail, not proof
that every page, claim, or candidate reference was independently verified.

To compare the full selected association projection, generate the work-aware
TSV and N-Triples from the **same** inputs in the **same** checkout, then run
the optional conformance check with RDFLib:

```sh
python scripts/export_reference_evidence.py --format tsv-work data/reference-audit/*.json > /tmp/bitwiki-work-evidence.tsv
python scripts/export_reference_evidence.py --format nt data/reference-audit/*.json > /tmp/bitwiki-work-evidence.nt
python scripts/check_reference_conformance.py /tmp/bitwiki-work-evidence.tsv /tmp/bitwiki-work-evidence.nt
```

This compares relation roles, work grouping and alternate citation locators
in addition to the generic graph edges. It does not replace source checking.
