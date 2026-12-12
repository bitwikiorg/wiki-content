# Article-quality skill evaluation: #166

Corpus baseline: `34c02c120882f7f8e27c6a2ab98b17520e63701c` (2026-12-12). All reads; no wiki, branch, or article changed in this evaluation.

## What changed from prototype 0.1 to 0.2

The disposable 0.1 probe used a title-page-only boolean: “contains a references heading or ref string,” plus a search for an angle-bracket Mermaid tag. It reported a citation signal for all four titles below and could not tell that Probability/Technical has three bibliography bullets but no inline citations. It also did not inspect the native parser-function pattern found in BITwiki’s Relationships page. The 0.2 scan separates each presentation, locators, inline references, reference reuse, DOI candidates, and parser-function syntax. A ref count does not score the evidence; parse/composition and citation fit remain separate tests.

| Family | Inspected surfaces | Observed source distinctions |
|---|---:|---|
| Probability | 3 | Inline refs canonical/Simple/Technical: 1/0/0. Technical lists 3 sources or topics, none with an explicit external locator. “Measure-theoretic probability texts” is not a specific work. Canonical links an identifiable 1950 Kolmogorov edition. |
| Game theory | 3 | Inline refs: 3/2/2. Canonical repeats workflow provenance. The real references must be deduplicated by work, not counted as seven independent works. |
| Decision theory | 3 | Inline refs: 1/0/0. Two book entries on canonical page have identifiable authors/titles/years despite lacking links. The older primary Howard work has a DOI; its publisher target resolved but the page presented a challenge, not the article text. |
| Brier score | 1 | Two inline source definitions; neither variant is present. No explicit local Mermaid/Graphviz/network graph syntax was found. This is a signal to inspect composition before assigning a render result. |

The canonical Probability, Game theory and Decision theory values `V2 public corpus; Wave N compiled context` are input to `Template/Knowledge object.mediawiki`. Its `provenance` branch emits an SMW property and also passes the field into the Lua normalization route. The examples establish source wiring, not Cargo storage. The workflow text belongs in revision history unless supported as provenance of the actual subject or assertion.

## Bounded comparison and evidence check

On Dec 12, [Wikipedia's Brier score](https://en.wikipedia.org/wiki/Brier_score) was readable. Its decomposition is a useful candidate depth gap; its statement that lower Brier is necessarily better calibration does **not** follow. On four outcomes 0, 0, 1, 1 a constant 0.5 is exactly calibrated on the sample and scores 0.25. The sequence of forecasts 0.1, 0.1, 0.9, 0.9 scores 0.01 but is not exactly calibrated on that sample. The BITwiki draft already avoids that inference. The direct [Grokipedia](https://grokipedia.com/page/Brier_score) and [Scholarpedia](https://www.scholarpedia.org/article/Brier_score) title routes were not readable via the search tool, and an indexed exact-topic search of Scholarpedia/nLab surfaced no suitable counterpart in that pass. These are access/search statuses, not claims the pages cannot exist. This was a method evaluation on one comparison, not an exhaustive cross-wiki harvest.

| Work identity | Discovery and verification | Claim or concept link |
|---|---|---|
| Glenn W. Brier, 1950, DOI `10.1175/1520-0493(1950)078<0001:VOFEIT>2.0.CO;2` | BITwiki canonical and Wikipedia original-definition section; same work under publisher URL and DOI. [AMS record](https://journals.ametsoc.org/view/journals/mwre/78/1/1520-0493_1950_078_0001_vofeit_2_0_co_2.xml). | **traces origin → vector score**, identity confirmed; the binary factor-of-two follows from complementary probabilities and outcomes. |
| A. H. Murphy, 1973, DOI `10.1175/1520-0450(1973)012<0595:ANVPOT>2.0.CO;2` | Discovered through comparator decomposition; [AMS original record and abstract](https://journals.ametsoc.org/configurable/content/journals%24002fapme%24002f12%24002f4%24002f1520-0450_1973_012_0595_anvpot_2_0_co_2.xml). | **candidate support → deeper decomposition**; abstract confirms the partition is studied, not a substitute for checking the equations before adopting them. |
| Pedro Dal Bó, 2005, DOI `10.1257/000282805775014434` | Game theory canonical; [publisher abstract](https://www.aeaweb.org/articles?id=10.1257%2F000282805775014434) confirms random continuation and finite control, and [author working paper](https://www.econstor.eu/bitstream/10419/80230/1/35478496X.pdf#page=12) adds expected durations. Prepublication version is linked to, not merged with, the journal version. | **reports on → repeated-game study design**; record which version supplies each level of detail. |
| Ronald A. Howard, 1966, DOI `10.1109/TSSC.1966.300074` | Decision theory canonical; [publisher DOI](https://doi.org/10.1109/TSSC.1966.300074) reached a challenge; [indexed author abstract](https://scixplorer.org/abs/1966ITSSC...2...22H/abstract) available. | **candidate support → value of information and decisions**; abstract suffices for broad topic only, not every asserted derivation. |

## Repeatable checks and next gates

- `PYTHONDONTWRITEBYTECODE=1 python skills/bitwiki-article-quality/evaluations/test_scan_articles.py -v` passed 4 tests including a frozen real-PR replay and negative syntax, provenance and path cases.
- Skill frontmatter passed the standard skill-creator validator.
- Source-signal and manual reading evaluation only. No independent agent skill-use trial or real MediaWiki render/query results are claimed. The next trial should give an agent a fresh article family and compare its candidate list, factual corrections, false positives and time against the same work without the skill.

## v0.3 follow-up: Control chart

Follow-up checkout: `91a2a64d1d251e47902314537b9b1a3826350a88`. Applied the v0.2 workflow to Control chart, an actual canonical article with neither depth variant present. The scanner found **one** inline ref definition, **three** reuses and **no** explicit DOI candidates or graph syntax. Reading the one definition showed it contains **two distinct handbook sections**. A tag or DOI-only gate would therefore undercount or overcount the evidence. The official [general section](https://www.itl.nist.gov/div898/handbook/pmc/section3/pmc31.htm) explains setup; the [variables section](https://www.itl.nist.gov/div898/handbook/pmc/section3/pmc32.htm) distinguishes control from specification and qualifies false alarms and limit changes. Neither reports the exact 100-point number used here: it was independently computed as 0.23688360375 under the article's independence and known normal baseline assumptions.

[English Wikipedia](https://en.wikipedia.org/wiki/Control_chart) was available and can lead to literature on chart types and run rules, but adds no support to this specific calculation. [Scholarpedia](https://www.scholarpedia.org/article/Control_chart), [Grokipedia](https://grokipedia.com/page/Control_chart), and curated [PlanetMath](https://planetmath.org/controlchart) routes were unreadable in this evaluation; an indexed site search did not find a suitable PlanetMath page. This is a bounded access check, not a statement that no material exists.

Result: v0.3 adds a [fixture](control-chart-ledger.json) and gate for two reusable section identities and four exact claim locators (three direct passages, one derivation). It catches a duplicated DOI under different locator spellings, stale claim text, uncaveated abstract-only verification and a derived-number record missing its derivation. A useful next visualization for this article is a numeric axis with measured or example subgroup means and their control limits, not an unlabeled graph. In particular, do not plot the individual-part specification limit as a second control limit for the sample mean. No renderer was run here: there was no visual artifact in the three inspected source locations to verify. No articles were edited.

## v0.4 follow-up: replay the whole evidence pipeline

Checkout `109e8a8dba82fcfb809c3df6d1889da04fbda1f3` added a repository RDF export and real isolated SPARQL checker. The earlier skill's direct claim scanner did not exercise that path or record independent verification layers. The new replay uses both commands with all six actual ledgers, checks render status separately and adds a deliberate stale heading to a temporary copy of the Control chart ledger. It does not modify the originals.

| Layer | Observed outcome |
|---|---|
| Source | 37 selected associations, 22 unique selected works, 0 rejections in unchanged inputs. Control chart projected three associations spanning canonical, Simple, and Technical. In the stale fixture, the exporter returned 1, rejected precisely the altered link for the missing heading, and retained two valid ones. TSV SHA-256 `12311d092f06aab5a1775c9fa5da9208e76055ecabffd1cf698f63ed6dd2f803`. |
| Recorded comparator access | Eight read, one read-adjacent, two adjacent-only, one indexed-adjacent-only, ten unverified-access, one unverified-subject. These are prior audit statuses, not fresh discovery or missing-page counts. |
| Query | RDFLib 7.6.0 parsed 547 triples. SPARQL found two Learning generic references and two qualifying assessments, with the expected ledger digest. It rejected a support-role promotion and found no projection of the unselected Taguchi source. Forward/reversed ledger order produced byte-identical N-Triples, SHA-256 `5e4601f96b14358b0ff30a1e256d6e8811ae919bd1c5910b1ed2ffc1d2377429`. |
| Native render / data integrations | Not run. Command executed only local source and RDF verification. No MediaWiki/SMW/Cargo/DB endpoint was touched. |

Reproduce with the [local replay](../scripts/replay_reference_review.py) in an isolated RDFLib environment. Also tested without RDFLib: source passed, query and render were separately `not_run`, and the command exited 1 instead of reporting a complete verification success. Original skill fixture suites still passed 9/9.

## v0.5 follow-up: one diagram, two plausible meanings

At `e2428d942541ec57490d643a7fd30eb42fa7b14e`, Markov chain/Simple draws the machine's Running and Stopped states. Markov chain/Technical reports a two-step Running→Stopped probability. Applying the outgoing edges in order gives 0.8 × 0.2 + 0.2 × 0.6 = 0.28, matching all four factors in Technical. A disposable mutant exchanges the two off-diagonal values and the two self-loop values while retaining the same two states, four directed edges, labels, and valid row sums. It instead gives 0.6 × 0.4 + 0.4 × 0.8 = 0.56. No authored discrepancy was found.

Both alternatives rendered in standalone Chromium with Mermaid 8.14.0. Each SVG contained four directed marker-bearing paths and all four labels. Thus the label-and-syntax gate passed **both**; the source-to-claim arithmetic check accepted only the authored version. This does not verify MediaWiki rendering or SMW. Reproduce with two local commands using an already authorized isolated browser and bundle:

```sh
python skills/bitwiki-article-quality/evaluations/test_edge_fidelity.py --emit-fixture /tmp/states.json -v
node skills/bitwiki-article-quality/evaluations/render_state_fixture.cjs /tmp/states.json /path/to/mermaid.min.js /path/to/chromium /path/to/playwright-core
```

**Discoverability check:** the skill package was tracked at `skills/bitwiki-article-quality/`, and the script/checks run by path with no skill installation. No tracked `AGENTS.md`, `.agents/skills/` link, nor outside-skill documentation pointer was found. [OpenAI's repo-local skill guide](https://developers.openai.com/blog/skills-agents-sdk) describes `.agents/skills/` as the discovery location; automatic selection is not demonstrated for this repo's current location. In an existing agent workflow, explicitly point at the versioned skill file; do not claim installation or move it by implication.
