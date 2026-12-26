# Disposable native parser and storage rehearsal

**Status: source-validated fixture; native checks not executed.** This directory
is test input, not deployable wiki content. Do not import it into a shared wiki.
The fixture is purposely outside all mapped MediaWiki roots. It does not change
BITwiki schema or nominate a production Cargo table.

## Preparation and order

1. In an authorized disposable environment, use a fresh MariaDB database and a
   loopback-only MediaWiki configured with Cite, Labeled Section Transclusion,
   Scribunto, ParserFunctions, SMW and Cargo. Match versions to an independently
   verified inventory. In particular, use MediaWiki-compatible Cite and LST
   release branches, not an untested extension master. Record versions and
   confirm the API URL and database belong only to this rehearsal.
2. Initialize extensions per their pinned documentation. Import only the
   `repository_pages` dependencies in `fixture.json`, preserving their actual
   content models. Verify `Property:Provenance` is Text. Then import the fixture
   Cargo template, and create/populate its **new local** `BWRehearsalEvidenceV1`
   table using the Cargo version's standard maintenance workflow.
3. Import the remaining fixture pages, finishing with the two query/reader
   hosts. Let queued updates finish and re-fetch independently from the local
   API. Do not use the deploy tool's default API. This fixture does not contain
   an auto-importer or any credentials.
4. Capture native `action=parse` HTML, direct SMW/Cargo query result records, and
   the local subject page RDF export. Record failures separately; good HTML
   alone does not prove storage and good storage does not prove good rendering.

## Assertion matrix

| ID | Surface | Native positive | Negative |
|---|---|---|---|
| LST-CITE | Render the citation host and the source subject separately. | The host contains the exact claim and its NIST link. Cite renders one reference-list entry with two uses in the host; the subject renders its own one-use reference. | The host does not contain the outside-section sentinel, the source infobox or Cargo invocation; neither page contains an unresolved named reference or raw parser syntax. |
| LUA-SMW | Read the subject and invalid-status fixture, then query their stored property values. | The approved subject has Text provenance, two unique Domain values, and Supported standing. The invalid fixture renders a Scribunto validation diagnostic. | Unknown “Verified” is not stored as standing; the repeated Engineering token does not create a second value; the citation host must not inherit subject identity/provenance from its transcluded fragment. |
| CARGO-MARIADB | Use the Cargo query host plus a direct query of the fixture table, then check server/version evidence separately. | Exactly one matching row with each field equal to `expected.cargo_row`. Actual server information confirms MariaDB, not SQLite or a mock. | No row for the citation host; no edit marker in source or subject-origin fields; no second row or stray unnamed template row. |
| DUAL-PROJECTION | Compare the exact subject and its Cargo evidence row, keeping the queries separate. | SMW's authored Text source note and Cargo's `Subject_origin` agree. Cargo keeps work ID, claim scope and typed relationship as separate fields. | A discussion-page edit marker is not subject provenance in either store. Identical strings do not imply a join, common storage, or equivalence of graph treatment. |
| RDF-SPARQL | Export the subject's RDF using the pinned SMW runtime, find its expanded Provenance property IRI and run an in-memory SPARQL SELECT for the exact subject + property, recording those IRIs. | The query returns the same subject-origin literal as the native SMW query. | It does not return the edit marker. It must not infer that Cargo or every citation exports to RDF. Separately run the prior ledger SPARQL check as a different graph and test; do not merge both graphs to produce positives. |

The failures in the matrix are observations to capture, not assertions about
extension internals. For example, if LST/Cite fails this composition on the
pinned runtime, report the actual parser error instead of rewriting or
duplicating the source to force this test green.

## Source-only tests

```sh
python -m unittest discover -s tests -p 'test_native_rehearsal_fixture.py'
```

These guard fixture scope, selective transclusion and source/record separation.
They do not execute any MediaWiki parser or query engine.

## Upstream syntax and runbook

- [Labeled Section Transclusion](https://www.mediawiki.org/wiki/Extension:Labeled_Section_Transclusion) and [Cite](https://www.mediawiki.org/wiki/Help:Cite).
- [Cargo storage and table creation](https://www.mediawiki.org/wiki/Extension:Cargo/Storing_data) and [Cargo queries](https://www.mediawiki.org/wiki/Extension:Cargo/Querying_data).
- [Semantic MediaWiki maintenance](https://doc.semantic-mediawiki.org/md_content_extensions_SemanticMediaWiki_maintenance_README.html) and [RDF export](https://www.semantic-mediawiki.org/wiki/Help:RDF_export).
- [BITwiki's scoped deployment and local compatibility runbook](../../docs/deployment.md).
