# Corpus structural screen, PR #166

Base: `33f88c33c81529f9b14faff006c8f4718b40d381`. Draft snapshot: `32190f60ecc1320bf2860215edc372297dbed684`. Run from the repository checkout:

```sh
python skills/bitwiki-article-quality/scripts/compare_corpus_structure.py 33f88c3 32190f6 --details
PYTHONDONTWRITEBYTECODE=1 python skills/bitwiki-article-quality/evaluations/test_corpus_structure.py -v
```

| Count | Base | Draft | Change |
|---|---:|---:|---:|
| Tracked Main .mediawiki source paths | 1,356 | 1,434 | +78 |
| Canonical encyclopedia subject families | 499 | 555 | +56 |
| Families with both authored depths | 404 (81.0%) | 415 (74.8%) | +11 pairs, −6.2 percentage points |
| Neither authored depth | 95 | 140 | +45 |
| One authored depth only; orphan reading files | 0; 0 | 0; 0 | 0 |
| Families with a literal inline ref body somewhere | 193 (38.7%) | 261 (47.0%) | +68, +8.3 percentage points |
| Paired families with ref bodies in both depths | 106 | 124 | +18 |
| Families with any literal Mermaid marker | 0 | 20 | +20 |
| Paired families with Mermaid markers in both depths | 0 | 19 | +19 |

The pair count increased while coverage fell because 45 new subjects arrived as canonical articles without depth derivatives. Independent `git diff --diff-filter=A` confirms 56 canonical additions plus 11 Simple and 11 Technical files. Both trees include 39 redirects, nine verified list/outline Book Matter paths (three families × three presentations), and one landing path; all are excluded from the subject denominator. Domain exemplars such as Algorithm remain genuine subjects; AdS/CFT correspondence is a canonical slash-title documented by its directory README. The legacy Epistemic Tiers section paths are redirects, not articles. Native rehearsal pages live as fixture JSON outside Main and are not counted. Only exact Git blobs were read; no legacy parameter changes or runtime checks were inferred.

Inline marker counts are coverage candidates, not claims of valid sourcing. A named ref reuse can work without a local definition, a bibliography can be adequate for some purposes, and templates, file-based visualizations, or transclusions can supply a display. Conversely, a marker alone does not establish renderer support or fidelity.

## Three priorities verified by source inspection

1. **Remedy the forecast-evaluation cluster's reading-depth gap.** Receiver operating characteristic, Probability calibration and Brier score each have a canonical file but no Simple/Technical sources, despite cross-linking in their prose. Add distinct presentations only where they help: distinguish ranking and threshold tradeoffs, numerical calibration and proper scoring with the same worked data. For visuals, a reliability curve and an ROC plot are different projections, not substitutes; retain each plot’s denominator and definition.
2. **Fix generic citations in the paired Artificial intelligence family.** Its Simple Sources gives a book title with no edition or claim locator, while Technical has one identifiable fourth-edition URL plus several bare references and no inline ref bodies. The observable gap is claim-to-passage linkage for its formal model/evaluation claims, not a demand for a URL on every reference or a claim that the cited book does not support them.
3. **Address misleading subject provenance independently of citation count.** Probability's canonical file already cites Kolmogorov for mathematical foundations but supplies `V2 public corpus; Wave 5 compiled context` to the Knowledge object template; the field emits an SMW Provenance property. Trace actual subject lineage separately from the editing workflow and do not treat the template path as evidence of a populated Cargo table.

Subsequent same-run remediation replaced the Probability subject-provenance value and its placeholder bibliography; the table above remains pinned to the pre-remediation commit.

No article, fixture, schema, or deployment configuration was changed by this analysis.

## Remediation readback (v0.7)

Compare `32190f60ecc1320bf2860215edc372297dbed684` with `b81b12249995864bcda806c9ff190184a109f2e0` by running `PYTHONDONTWRITEBYTECODE=1 python skills/bitwiki-article-quality/evaluations/test_remediation_readback.py -v`. Reuses the canonical provenance audit and the corpus classifier for only three forecast families rather than scanning the corpus again.

- **Probability:** the provenance audit reports one literal `legacy_corpus_ingestion` at the old Knowledge object parameter. The repaired value names Kolmogorov (1933) and de Finetti (1937), with locatable works in the source. The old `V2 public corpus` marker is detected without any commit or PR ID. Two deliberately unchanged-in-meaning alternatives (blank or “Migrated from an earlier draft”) produce no audit finding but fail the case-specific expected replacement. This tests readback, not mandatory population of optional metadata or remote availability of citations.
- **Forecast evaluation:** Brier score, Probability calibration, and Receiver operating characteristic remain the same three subjects; their tracked presentation sources grow from 3 to 9. All three now have Simple and Technical nonredirect bodies with inline reference and Mermaid markers. This does not independently certify all six renderings.
- **Evidence preview:** built with `python staging/compiler/build.py --out /tmp/brier-preview --evidence-subject "Brier score" --evidence-ledger data/reference-audit/forecast-evaluation.json`. The resulting JSON records 2 works, 2 associations, and no resolved authored semantic edge; Technical's `supports_claim` and Simple's `cited_by` are different types. Local Graphviz rendered five directed edges: two presentation links, one claim-scope edge, and two ledger links, with no authored edge added. The [canonical runbook](../../../staging/README.md#optional-evidence-neighborhood) distinguishes these graph layers.
- **Browser:** offline Chromium at a 390 px viewport presented the two labeled rows and explicit empty authored-edge state. The 640 px evidence table scrolled inside a 358 px container rather than expanding the 390 px document. This is a local workbench preview check, not a native MediaWiki/SMW/Cargo result.
