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
