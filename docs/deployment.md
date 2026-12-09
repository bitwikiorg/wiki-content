# BITwiki deployment and recovery runbook

**Repository-maintainer instructions, not deployable MediaWiki content.** Public wiki architecture belongs in `BITwiki/`; executable deployment policy and operational checklists belong alongside the tooling. This GitHub repository is public: never commit secrets.

## Authority and preflight

- Reconcile target wiki `Special:NamespaceInfo`, `Special:Version`, installed extensions, and current site state before acting. A repository folder is a title projection, not a configured MediaWiki namespace.
- `manifest.json` owns mapped source folders; `scripts/deployment_plan.py` recursively discovers deployable files, titles, models, dependency order and explicitly declared checkpoints.
- Source CI, generated reports, dry runs and staging previews do **not** establish a deployed or approved MediaWiki revision.

## Verify source before publication

```bash
python scripts/validate_v2.py
python scripts/test_editorial_architecture.py
python -m unittest discover -s scripts -p test_deploy_mediawiki.py
python scripts/audit_runtime_schema.py
python scripts/audit_substrate.py
python scripts/audit_workflow.py
python scripts/audit_mainspace.py
python scripts/deployment_plan.py --check
python -m py_compile scripts/deployment_plan.py scripts/deploy_mediawiki.py
python scripts/deploy_mediawiki.py
```

The last command is a **dry run**. Live writes require `--execute` and separately supplied `BITWIKI_BOT_USER` / `BITWIKI_BOT_PASSWORD`. An existing page with different source must be explicitly reviewed before `--overwrite-existing` is allowed; content-model mismatches are refused. New-page writes use create-only semantics, and existing-page edits use the checked base revision to detect concurrent changes.

## Dependency and checkpoint rules

1. Verify installed runtime support: MediaWiki, Semantic MediaWiki, Scribunto and relevant parser extensions. Do not presume native `mw.smw` without a compatible SemanticScribunto deployment.
2. Deploy and refresh schema and Property definitions before dependent pages. Confirm that `Property:Provenance` resolves as Text in Semantic MediaWiki before refreshing its consumers. A stale definition can appear as Page. For the compiler: `Module:BITwiki/Data/Schema` → `Module:BITwiki/Core` → `Module:BITwiki/Compiler` → `Module:Structure` → `Template:Knowledge object` → articles.
3. Check nested module paths and Lua 5.1 compatibility. Validate a correct and an intentionally invalid `Template:Knowledge object` invocation in an isolated target before broad publication.
4. `scripts/deployment_plan.py` retains support for explicitly configured runtime checkpoints. **No Cargo `Knowledge_requests` checkpoint or public research-queue producer/consumer remains in the current source plan.** Do not re-create that table or deploy the former queue solely because an old runbook described it.
5. When adopting any new Cargo use case, explicitly declare its schema, create/recreate and verify the target table, and register a checkpoint when the producer/consumer dependency warrants one. Cargo remains an optional capability; it is not automatically BITwiki's operational source of truth.
6. Scribunto performs bounded parser-time computation. Cross-service BIThub/agent writes require separately authenticated and permission-bounded integration, attribution, provenance, failure handling and review.

## Publication, verification and recovery

- Treat deployments as **additive and non-destructive by default**. Explicitly review every rename, merge, redirect, overwrite or live deletion against current target revisions and incoming links.
- On private staging, use the native local Math renderer and check MathML, raw tags, and rendering errors on existing source. The verified baseline was 115 formulas on `Semiconductor/Technical` and 15 on `Crystal dislocation/Technical`, with both source pages unchanged. Keep renderer settings local to the target.
- After import inspect rendering, actual revision IDs, `Special:AllPages`, categories, wanted templates, redirects and transclusion host pages. For semantic edits inspect `Special:Browse`, `Special:Ask`, properties/concepts and rebuilds as applicable.
- Verify persisted semantic values even for pages whose source and revision did not change. In a private restore, `Bit` and `Semiconductor fabrication` rendered but had five infobox fields come back empty in the semantic index. Once the Property definitions were refreshed, a scoped rebuild restored the expected values without an article edit. For the same diagnosed cases, run this from the private MediaWiki installation root after checking the affected revisions:

  ```bash
  php maintenance/run.php "$PWD/extensions/SemanticMediaWiki/maintenance/rebuildData.php" \
    --skip-properties --force-update --page 'Bit|Semiconductor fabrication'
  ```

  Query Domain, Entity type, Epistemic status, and Provenance again and compare both values and revision IDs. Do not create a dummy edit to refresh unchanged source, or turn a failed scoped check into an unrestricted production rebuild.
- Before retiring compatibility templates or redirects, verify their current callers, incoming links, rendered behavior, and live target state. Do not infer safe live deletions from missing repository files.
- Record reviewed source SHA, deployment plan, credentials authority (not secrets), affected titles, operator, checkpoint evidence, pre/post revision IDs and a tested rollback/restore path.
- Run source checks and compare target state again after the change. A green GitHub Action does not prove the target wiki changed.

## Public/private separation

The former public `BITwiki:Requested knowledge`, `BITwiki:Computational scope` and `BITwiki:Deployment prerequisites` pages are no longer staged as deployable namespace source. Coverage records are retained in `ops/knowledge-requests.json`, **publicly visible in this GitHub repository but not published as wiki pages**. A truly private internal operations service requires a separately authorized migration and access controls.

Removing files from this repository's deployable tree does **not** remove pages or Cargo tables already present on `bitwiki.org`. Any live retirement or privacy remediation needs a separate authorized maintenance action.

## Rehearsal compatibility checks

On an isolated, version-matched MediaWiki **after** importing the reviewed source and bundled assets, run:

```bash
python scripts/check_mediawiki.py --api http://127.0.0.1:8093/api.php
python scripts/check_mediawiki_browser.py --index http://127.0.0.1:8093/index.php
```

These are read-only checks of the target. The first runs the repository's source
contract, checks expected page titles and content models, and requests native
renders for reader-facing wikitext. It flags unresolved redirects, missing
transclusions, unsupported markup, and parser errors. It does not treat normal
red links as errors or judge editorial quality. Repeat `--title` for selected
pages; omit it for the full plan. The second uses Python Playwright and Chromium
to check a representative desktop sample; it does not claim exhaustive browser
coverage. On an isolated rehearsal a missing extension is still a failed
capability, not a passing page.

Template-namespace CSS must retain its literal `.css` suffix and use the
`sanitized-css` model. `MediaWiki:Common.css` remains plain `css`. If staging
already has styles at the wrong title/model, review the collisions; don't
overwrite or delete anything automatically. File uploads are a separate import
step from wikitext and should be verified against the media entries in
`ops/portal-seed.tsv`. The older `ops/stage_portal_seed.py` is not a full-corpus
installer and is not compatible with the current homepage seed. A successful
render doesn't prove Semantic MediaWiki indexing; verify persisted properties
and query results separately before import approval.
