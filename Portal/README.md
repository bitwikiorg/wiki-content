# Portal title projection

Files representing `Portal:*` titles used by V2 navigation.

Important: the archived 2026-08-18 MediaWiki namespace configuration does **not** list a dedicated Portal namespace. Until live `Special:NamespaceInfo` proves otherwise, this directory is a repository/title projection rather than evidence that `Portal` is a configured namespace.

Portals are **subject-orientation interfaces over canonical knowledge**. They are not ontology, semantic authority, or substitutes for contents, outlines, lists, glossaries, categories, Concepts, or explicit relationships.

```text
canonical pages + SMW relationships + authored navigation
                         ↓
             query / Template / Lua projection
                         ↓
                    Portal view
```

A portal may combine authored orientation with computed semantic/query views. If Lua is used, it should transform existing state deterministically rather than maintain an independent membership database.

## Relationship to BIThub

The same underlying BITwiki state may be projected differently in BIThub/Discourse—for example as entity cards, graph neighborhoods, contribution tasks, or contextual navigation. A BIThub-native interface and a Portal page can therefore be two presentations of the same canonical knowledge without needing duplicate semantic truth.

## Design rules

- Keep portals useful for orientation rather than recursively mirroring every taxonomy level.
- Prefer canonical focused portal titles; retain legacy slash paths only as redirects where required.
- Use categories, Concepts, explicit relationships, contents, outlines, lists, and glossaries for the jobs they model better.
- Treat portal hierarchy as navigation, not automatically as ontology.
- Update this README when the portal execution/interface model changes.

See `BITwiki/Navigation.mediawiki`, `BITwiki/Programmable knowledge substrate.mediawiki`, `BITwiki/Ecosystem.mediawiki`, and `Template/README.md`.

## Project entry point

[Portal:BITwiki](BITwiki.mediawiki) is the entry point for project purpose, governance, standards, architecture and research collections. Its goal-based paths and grouped links point to the existing authored pages and register indexes. Internals remains the encyclopedia-anatomy portal; General Reference, Community and Domains retain their existing jobs. The project route reuses the Main Page portal card. `Template:BITwiki portal` provides its layout, `Template:BITwiki portal/Panel` provides its reusable cards, and `Template:BITwiki portal/styles.css` supplies the responsive design. The GitHub workbench projects these same source templates and stylesheet; it does not execute MediaWiki.

## Starter portal set

The starter has seven editable portal templates and seven canonical examples. A stylesheet, nested component, or media file is a dependency, not an extra portal.

| Type | Reusable template | Canonical example |
| --- | --- | --- |
| Main page | Template:Main page portal | Main Page |
| Domain | Template:Domain dashboard | Portal:Materials science |
| Community | Template:Community portal | Portal:Community |
| Internals | Template:Internals portal | Portal:Internals (Book Matter) |
| General Reference | Template:General Reference portal | Portal:General Reference |
| Tools | Template:Tools portal | Portal:Tools |
| Open Problems | Template:Open problems portal | Portal:Open problems |

See [the deployment map](../ops/portal-seed.tsv) for all source paths and native wiki titles, in dependency order. Styles use MediaWiki's sanitized-css content model via TemplateStyles. Upload the included original schematic artwork under the mapped names; the figures are not measured results. Main Page uses a reusable navigation block while retaining the rest of its authored content. No global skin or namespace changes are part of this seed.

Planned page links should retain their native red state. Shared authored collections such as the BITwiki glossary and research reference register are linked, not duplicated. Older experimental designs remain in history. This seed does not migrate articles or change the policy on public publication.
