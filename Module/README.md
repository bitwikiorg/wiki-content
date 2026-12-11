# Module namespace

Source for MediaWiki `Module:*` pages executed by Scribunto/Lua.

## V2 role

Lua supports normalization, validation, computation, projection and diagnostics inside MediaWiki. The current metadata compiler normalizes supplied values and returns diagnostics; a general inference mechanism remains proposed.

```text
wikitext / Template inputs
          +
SMW semantic state
          +
Cargo structured records, where verified
          ↓
Module:BITwiki/*
normalize → check supplied metadata → diagnose / render
          ↓
structured view model / rendered output / maintenance signal
```

- Wikitext/templates remain authoring and public invocation syntax.
- Semantic MediaWiki remains the durable page/property/relationship graph.
- Cargo provides general-purpose relational data where a target and consumer have been verified.
- Lua computes deterministically over permitted wiki state; it does not own an independent database.
- MediaWiki remains the parser, revision, permission, cache, API, and execution substrate.
- BIThub/Discourse remains the interactive conversation/workflow plane and connects through explicit authenticated APIs/plugins/services/agents rather than Scribunto network access.

## Current dependency chain

```text
bitwiki-runtime-schema.json             repository authority
        ↓
Module:BITwiki/Data/Schema              mw.loadData() runtime projection
        ↓
Module:BITwiki/Core                     shared deterministic utilities
        ↓
Module:BITwiki/Compiler                 normalization/type checking/diagnostics
        ↓
Module:Structure                        public compatibility wrapper
        ↓
Template:Knowledge object               wikitext-facing consumer
```

`Module:Structure` is therefore a public adapter, not the whole runtime architecture.

## Compiler contract

The current knowledge-object compiler returns these four fields:

```lua
{
  ok = true,
  schema_version = "...",
  record = normalized_state,
  diagnostics = {...}
}
```

The wrapper renders the declared metadata and diagnostics. A derived field, general graph payload or BIThub projection is not part of the current return contract.

## State and inference boundaries

```text
stored assertion
≠ derived display
≠ derived diagnostic
≠ proposed persistent assertion
```

Safe Lua work includes normalization, explicit type contracts, deterministic inverse display labels, bounded structural diagnostics, and reusable view models. Persistent derived facts require an explicit provenance/governance/write path outside incidental rendering.

## Structured-data access

Cargo offers `mw.ext.cargo` where the target provides the compatible interface. The current compiler does not query it; any consumer needs separate verification and explicit data ownership.

Native structured SMW access through `mw.smw` is **not assumed** from SMW + Scribunto alone. It requires an explicitly deployed compatible SemanticScribunto capability. Until that is verified, higher-level module design must not depend on `mw.smw` as though it were part of the captured runtime.

## Runtime/security boundaries

Scribunto is sandboxed and resource-bounded. Modules must not be designed as:

- arbitrary filesystem/process workers;
- general outbound HTTP clients;
- secret stores;
- long-running daemons or background schedulers;
- autonomous AI/LLM runtimes;
- a second persistent semantic database.

Those responsibilities belong to explicit MediaWiki/Discourse extensions, backend services, authenticated integration APIs, or BITCORE/agent workflows.

## V2 policy

- Use Lua for non-trivial reusable normalization, validation, computation, semantic presentation or diagnostics. Evaluate any future inference rule separately.
- Prefer interface-neutral normalized state when several consumers need the same semantics.
- Keep simple declarative presentation/semantic emission in templates when wikitext remains clearer.
- Do not turn parse-time rendering into surprising writes merely because an extension exposes storage functions.
- Keep graph semantics in Property/SMW and use Cargo for appropriate table-shaped data; storage alone does not grant write authority.
- Do not introduce obsolete numeric-confidence logic; use the current epistemic-status model.
- A module should have real consumers or remove demonstrated duplication rather than exist as architectural ornament.

## Validation and deployment

Repository CI checks all `Module/**/*.lua` with a Lua 5.1 parser and audits the JSON→Lua schema projection. Deployment must still import module dependencies before consumers and test the actual Scribunto runtime with valid and deliberately invalid invocations.

MediaWiki's canonical runtime title for `Structure.lua` is `Module:Structure`; nested repository paths under `Module/` map to corresponding Module subpage titles.

When module responsibilities, dependency order, schema contracts, or state-access assumptions change, update this README, the affected nested README, and `BITwiki/Lua architecture.mediawiki` together.

See `BITwiki/Programmable knowledge substrate.mediawiki`, `BITwiki/Lua architecture.mediawiki`, `BITwiki/MediaWiki substrate.mediawiki`, and `docs/deployment.md`.
