# BITwiki project portal components

The [portal shell](../BITwiki%20portal.mediawiki) owns the masthead and three regions.
[Panel](Panel.mediawiki) is a reusable card with a label, heading, short description and one wiki link per bullet.
[TemplateStyles](styles.css) scopes all visual rules to the shell. It falls back to a single column on narrow screens.
Content and destinations are maintained once in [Portal:BITwiki](../../Portal/BITwiki.mediawiki).

The static workbench composes these exact template bodies and CSS through the bounded
[project portal renderer](../../staging/compiler/project_portal.py); it does not run arbitrary templates.
Build from the repository root with `python staging/compiler/build.py`. Serve the generated
`build/staging/site` locally and open the route `#/wiki/Portal%3ABITwiki` to inspect the design.
This preview does not verify native MediaWiki or TemplateStyles sanitization.
