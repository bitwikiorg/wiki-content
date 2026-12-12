# Design comparability replay, PR #166

Reviewed exact draft `d98b6a8ab85b7888655eadf5bdb314358693cf23`, Spaced repetition/Technical. Independently checked the primary papers, not a comparator's retelling.

| Evidence | Unit, selection and outcome | Supported comparison and boundary |
|---|---|---|
| [Settles & Meeder (2016), §4.1/Table 2](https://aclanthology.org/P16-1174.pdf#page=6) | Historical student–word lesson/practice session traces. The corpus was about 12.9 million traces; the reported split trained on the first 90% and tested on the last 10%. The unit is not 12.9 million distinct students or 12.9 million held-out tests. | HLR vs Leitner: lower MAE (0.128 vs 0.235), but AUC was numerically lower (0.538 vs 0.542); no claim here that the AUC gap is statistically significant. Relative reduction in prediction error is about 45.53%, not better delayed recall. |
| [Same paper, §§4.3–4.4/Table 4](https://aclanthology.org/P16-1174.pdf#page=7) | Controlled assignments to interface/scheduling variants. “Daily retention” is return to an activity the following day among users engaged in that activity, not retention of vocabulary. | The reported +12% for any activity is HLR without lexeme features versus HLR, not HLR versus Leitner. Even randomized assignment cannot change the measured outcome into another one. |
| [Lindsey, Shroyer, Pashler & Mozer (2014), procedure and Results](https://home.cs.colorado.edu/~mozer/Research/Selected%20Publications/reprints/LindseyShroyerPashlerMozer2014Published.pdf#page=4) | Review policy varied across item groups within participants. Assignment was counterbalanced and review trials equal; the second cumulative exam was 28 days after the first. | Personalized review's 16.5% boost versus massed review and 10.0% versus common spaced review are relative changes against different denominators. This assigned, delayed knowledge outcome is a different question from next-day app activity; it does not establish transfer or the effect of the Duolingo algorithm. |

The exact staged article keeps the historical prediction result separate from delayed academic retention and labels its computed half-life example as constructed. No authored conflation found. A serviceable clarification for a future article wave is to name the unit/held-out design explicitly; “historical attempts” should not be read as unique learners or independent assigned schedules. Distinguishing the paper's next-day return experiment can further prevent the ambiguous word “retention” from merging the studies.

**Two plausible but unsupported repairs to reject:** “45.5% lower Table 2 error proves 45.5% better durable learning”; “the randomized +12% result shows HLR improved long-term vocabulary over Leitner.” These fail even with the correct paper and valid numbers. The first changes prediction error to an intervention outcome; the second changes both comparator and outcome.

The included constructed counterexample assigns schedule A to easy items and B to hard ones. The same recorded outcomes fit an alternate B-only policy that improves recall by 5 percentage points or lowers it by 10. An omitted result is not zero, and a fit on historical assignments is not an estimate of that switch. No fixture values were copied into an article.

```sh
PYTHONDONTWRITEBYTECODE=1 python skills/bitwiki-article-quality/evaluations/test_design_comparability.py -v
```

This reproduces the table arithmetic, the staged half-life example and the synthetic counterfactual. The paper/design mapping was manually checked; the executable does not certify source truth or a causal effect.
