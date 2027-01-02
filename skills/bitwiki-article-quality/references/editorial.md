# Canonical paths and evidence checks

Read the current wiki source at the pinned checkout, not this map as an alternative rulebook.

| Need | Owning source in the wiki-content checkout |
|---|---|
| Find the audience, boundaries and routes | `Portal/BITwiki.mediawiki`; `BITwiki/Organization.mediawiki`; `BITwiki/Navigation.mediawiki`; `Portal/Domains.mediawiki` |
| Article composition and supported reading depths | `BITwiki/Page format.mediawiki`; `BITwiki/Book Matter.mediawiki`; `BITwiki/Readable depth and localization.mediawiki`; `BITwiki/Transclusion.mediawiki` |
| Editorial workflow, sources and provenance | `BITwiki/Editorial protocol.mediawiki`; `BITwiki/Sources.mediawiki`; `BITwiki/Evidence.mediawiki`; `BITwiki/Provenance.mediawiki`; `BITwiki/Claim validation.mediawiki`; `BITwiki/Epistemic audit.mediawiki` |
| Compare useful external coverage and find literature | `BITwiki/Comparative wiki research register.mediawiki`; `BITwiki/Research references.mediawiki`; `BITwiki/Scholarly journal register.mediawiki` (a feed discovery register, not a quality endorsement) |
| Semantic subject identity and typed connections | `BITwiki/Entity types.mediawiki`; `BITwiki/Relationships.mediawiki`; `BITwiki/Semantic properties.mediawiki` |

## From comparison to evidence

1. Pin the BITwiki family and compare it to topic counterparts in Wikipedia, Scholarpedia, Grokipedia and relevant systems in the comparative register. Record exact pages or search attempts, date, and status: accessible/read, partial, inaccessible, or no relevant counterpart found. Shared wording or citations do not count as independent support. Decide which gaps are worth closing and which aliases or subtopics should remain sections.
2. Enumerate candidate works from the compared pages, follow relevant citation trails, normalize DOI/identifier forms, and merge only verified identities. Cross-check edition, translation, version, correction, and retraction. A preprint and a published version can be related without being treated as identical; repeated citations to the same paper count once as a work.
3. Record discovery and verification separately. The minimal portable ledger has **work ID**, exact bibliographic identity/version, discovery URLs, access status, verification status, and **assertion links**. An assertion link names the article/family, exact claim or concept, relationship (e.g. supports, qualifies, contradicts, reports on, or traces origin), relevant location in the source, and caveat. Keep work identity separate from each use; the example predicate names are record labels, not authorization to create SMW properties.
4. Verify identity and passage separately. Resolve a DOI or stable official URL to locate the exact work where possible; leave complete locators for identifiable print/archive sources. Metadata-only, abstract-only, and passage-checked can support different claims; record the limit instead of silently promoting a result. Avoid counting a bibliography entry without a defensible link to the claim.
5. Use the gaps to choose depth. Simple explains the subject without hiding material caveats; Technical adds mechanism, assumptions, limiting cases, methods or derivation. Use canonical fragments if they retain qualifications across contexts. Separate intellectual and evidentiary lineage from the history of wiki edits. Manuscript dates, datasets and papers may support subject provenance; Git hashes and PRs establish revision history only.

## Check the ledger before promoting it

A single named Cite definition may list several sources and then be reused across claims. One tag is not one work. Split the evidence in the ledger first, including distinct sections when they are the actual supporting records. Normalize identifiers, but preserve meaningful version or section distinctions. A numerical result reproducibly derived from a paper's model is not a numerical result reported by that paper; record the derivation and its assumptions.

Use the local gate: `python skills/bitwiki-article-quality/scripts/check_reference_ledger.py path/to/ledger.json`. [Control chart's worked example](../evaluations/control-chart-ledger.json) gives the required v1 keys and separates discovery from per-claim verification. The gate checks structure, exact local claim locators, duplicate locator IDs, recognized link/status vocabulary, and required evidence notes. It does not decide whether a source is authoritative or a claim is true; examine the located passage and rerun the derivation yourself. If a claim locator breaks after editing, remap the evidence against the new text rather than downgrading test coverage.

### Review cited entries that have no typed link

When reviewing a changed subject, inspect ledger entries marked cited that lack a typed association in `links` or `claim_reference_links`. In that revision, resolve named references within their own presentation and section. Record the reference ID, section, whether the citation appears inline or only in the bibliography, what was checked, and either the proposed link or why the item should remain unlinked.

An inline match locates a citation; it does not establish support for the claim. Independently check the passage before linking. Do not turn metadata checks, bibliography visibility or out-of-scope evidence into claim support. This is an advisory review, not a reason to fail CI, auto-link, promote a verification status or remove a citation.

Examples reproduced at `3782df3`:

- JCGM VIM3 entry 2.20 appears inline in Accuracy and precision/Technical under “Conditions are part of the result.” Review it for repeatability; the adjacent reproducibility clause is a different assertion.
- Ziegler also appears inline in Hypercube/Technical, but the ledger records only the book identity and contents. Leave it unlinked pending passage review.
- Sweller (1988) appears only in Cognitive load’s bibliography at this revision. Do not count it as inline evidence.

### Read back a remediation, not just its linter

For a previously diagnosed gap, record the verified prior and fixed Git refs and inspect only the affected family unless the scope actually grew. Existing repository audit output should narrow the search. A warning disappearing is not equivalent to correcting the content: removing a migration marker, or rewriting it in a form the regex misses, can look like success. For an intentionally repaired provenance value, also check the replacement's actual source/lineage and its supporting locators. Omission is otherwise appropriate when the field cannot be justified. For a depth repair, show that both expected nonredirect presentations exist under the same subject. Keep screenshot/render and semantic assertions as separate checks. See the [pinned readback](../evaluations/corpus-structure-pr166.md#remediation-readback-v07).

### Compare designs before comparing numerical results

For each consequential quantitative claim, pair the exact source table and row with: **unit and denominator**, how observations or groups entered the comparison, **outcome and time horizon**, and **reference condition/scale**. Label whether each number is empirically observed, calculated from reported data, or constructed for an illustration. Preserve those roles across Simple and Technical: a relative change is not a percentage-point change, and an assigned comparison still says nothing about a different outcome or comparator.

If the wording implies an intervention, spell out the counterfactual: the same target population under what alternative policy, and what outcome would be measured when? Check overlap or actual assignment and whether the design measures that outcome at all. To stress-test an observational inference, try constructing two worlds with identical observed outcomes but opposite intervention effects. Do not use software support for a citation to fill a gap in the comparison. Work through the [Spaced repetition replay](../evaluations/design-comparability-pr166.md) when teaching this check.
