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
