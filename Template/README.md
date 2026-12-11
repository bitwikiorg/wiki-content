# Template namespace

Deployable/source-controlled `Template:*` pages.

Templates are BITwiki's **declarative authoring, transclusion, semantic-emission, and stable public invocation layer**. They should remain understandable from wikitext; non-trivial reusable procedure belongs in Scribunto/Lua when that improves correctness, composability, or reuse.

```text
wikitext author
    ↓
Template invocation
    ├── declarative rendering / transclusion
    ├── SMW property emission
    ├── Cargo record declaration/storage where explicitly designed
    └── #invoke → Module:BITwiki/* for reusable procedural logic
```

Templates do not own an independent ontology. They expose contracts over canonical page/SMW/Cargo state and delegate deterministic computation to the Lua compiler layer where appropriate.

## V2 templates

| Template | Role |
|---|---|
| `Knowledge object` | common semantic identity; invokes `Module:Structure`, which delegates normalization/type checking to `Module:BITwiki/Compiler` |
| `Knowledge domain category` | shared composition/query surface for substantive Domain categories |
| `Domain portal` | Domain navigation and SMW query surface |
| `Topic portal` | focused navigation surface |
| `BITwiki portal` and `BITwiki portal/Panel` | project reading paths, standards library, and sibling portal handoffs; scoped TemplateStyles |
| `Source status` | editorial/source-lineage notice |

### Knowledge-object compiler path

```text
{{Knowledge object}}
        ↓
Module:Structure
        ↓
Module:BITwiki/Compiler
        ↓
Module:BITwiki/Core + Module:BITwiki/Data/Schema
        ↓
normalized record + diagnostics
```

`Module:Structure` is a public compatibility/runtime wrapper, not the entire type system. Compiler-facing vocabulary is owned by `bitwiki-runtime-schema.json` and projected into Scribunto through `Module:BITwiki/Data/Schema`.

The former `Template:Knowledge request` and its Cargo queue are retired from deployable source. A future, authorized Cargo template can model public or operational table-shaped records where ownership, schema and target behavior are verified.

## Compatibility templates

This directory carries the current source-controlled template set. Current runtime state must be verified against the live wiki.

| Template | Captured callers | Disposition |
|---|---:|---|
| `Infobox` | 80 | **Compatibility-critical**; keep until callers are migrated and verified |
| `BITwiki complex decorative circle` | 3 | live legacy presentation |
| `BITwiki constructs decorative circle` | 2 | live legacy presentation |
| `BITwiki footer` | 2 | live legacy presentation |
| `BITwiki header element` | 2 | live legacy presentation |
| `BITwiki implementations decorative circle` | 2 | live legacy presentation |
| `BITwiki projects decorative circle` | 2 | live legacy presentation |
| `BITwiki simple decorative circle` | 2 | live legacy presentation |
| `BITwiki` | 0 | live namespace page; review before retirement |

Their presence here preserves compatibility/runtime behavior; it **does not make them the preferred visual or composition standard**.


## Design rules

- Keep simple declarative composition in wikitext.
- Move repeated non-trivial normalization, validation or semantic presentation into reusable modules. Proposed inference is not part of the current compiler.
- Use SMW for durable semantic assertions and Cargo for appropriate general-purpose relational records.
- Do not add parse-time write side effects merely because an extension makes them technically possible.
- Do not manufacture templates only for visual symmetry; a template needs a stable shared contract or multiple real consumers.
- When a template changes a public contract or module dependency, update this README and the corresponding `BITwiki:*` standard.

See `BITwiki/Programmable knowledge substrate.mediawiki`, `BITwiki/Lua architecture.mediawiki`, `BITwiki/MediaWiki substrate.mediawiki`, `BITwiki/Templates and categories.mediawiki`, `BITwiki/Transclusion.mediawiki`, and `docs/deployment.md`.
