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
