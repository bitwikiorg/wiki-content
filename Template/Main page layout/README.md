# Main Page layout components

[Main Page](../../Main/Main%20Page.mediawiki) calls [Main page layout](../Main%20page%20layout.mediawiki). This directory holds its reusable cards, semantic diagrams, octagonal artwork, live counters, and footer.

`styles.css` is served as `Template:Main page layout/styles.css` with the `sanitized-css` content model. MediaWiki needs TemplateStyles, InputBox, and ParserFunctions for the complete layout. The counters report the wiki that renders the page. The diagrams do not need uploaded files or webfonts.

The [GitHub Pages fallback](../../staging/compiler/main-page-preview.wikitext) keeps the Main Page readable in the static workbench without executing native templates, search forms, or counters. Keep it aligned with the homepage's reader-facing content.
