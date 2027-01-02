---
name: bitwiki-article-quality
description: Generate, remediate, or audit encyclopedia articles in bitwikiorg/wiki-content using the canonical editorial standards, comparative wiki research, and source-to-render validation. Use for BITwiki article batches, not for deployment or general MediaWiki administration.
metadata:
  version: "0.12.0"
---

# BITwiki article quality

This is a portable, manually loadable skill. Open this file explicitly in the repository; the `skills/` location is not the Codex automatic discovery directory.

Start at the authorized checkout and record its SHA, draft branch and allowed paths. Identify the canonical subject before editing: an unsuffixed identity, its Simple and Technical presentations, subordinate Book Matter, and any redirects are not four independent subjects. Treat Core as a legacy compatibility input, not another reading level. Do not change identity, schema, production, or merge state by implication.

Load only the route you need:

- **Whole-corpus quality pass:** use the [comprehensive subject pass](references/comprehensive-pass.md). It maps each check to the canonical section and defines exactly when a page or family may enter the completed count.

- **Generate or remediate:** read [canonical paths and evidence checks](references/editorial.md). Inspect all presentations of the subject. Use external wiki comparators for discovery, not as evidence that the underlying claim is true.
- **Audit or validate:** run `python skills/bitwiki-article-quality/scripts/scan_articles.py "Probability" "Decision theory"` from repo root, substituting the actual titles. It reads source only and emits JSON candidates; omitted signals are not proof of quality. Follow up with claim/source and rendered review. For an exact Git-to-Git corpus comparison, use the structural screen below.
- **Integrate, optimize or adversarially test:** read [implementation and verification](references/integration.md). Demonstrate a supported path and its failure behavior before promoting a technical change. Do not confuse local source checks with successful renderer or query tests.

Prioritize corrections to misleading claims, identity or subject provenance before adding presentation polish. Apply the same quality gate to new articles. Give each subject at least one useful visual explanation, and add distinct views where they teach readers different things; do not manufacture graph edges. Identify any justified visual exception as a recorded gap, not a completed check.

Before calling a batch finished, use the [handoff evidence check](references/handoff.md). Report separate conclusions for authored evidence, comparator access, source checks, preview, and the requested runtime integration. Never infer that a draft is merged, live, or endorsed. Do not install the skill or overwrite other skill registries unless specifically authorized.

For a corpus comparison, run `python skills/bitwiki-article-quality/scripts/compare_corpus_structure.py BASE HEAD`. Use `--details` for reviewable signals by subject and excluded paths. This is a path/role and source-markup screen, not a quality assessment or a renderer. Consult the [pinned comparison](evaluations/corpus-structure-pr166.md) for the classification boundary and practical follow-up.

For changed math, verify the intended operators and accents against the prose, inspect rendered MathML (operator nodes for conditional bars and inequalities, an accent node for a hat, and a named operator rather than adjacent letters), and recompute a worked example. Some lost backslashes produce valid but wrong TeX. Run `python skills/bitwiki-article-quality/scripts/review_math_tokens.py PATH ...` for optional warnings about a few observed patterns. It does not inspect the Git index by itself, infer intended notation, gate CI, or edit files. Review each warning; even a legitimate `\text{hat X}` can trigger it.
