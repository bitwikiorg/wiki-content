"""Performance guardrails for the compact GitHub Pages content index."""
import unittest
from pathlib import Path

from build import inline_markup, stable_id

ROOT = Path(__file__).resolve().parents[2]


class FrontendPerformanceContract(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = (ROOT / "staging/frontend/index.html").read_text(encoding="utf-8")
        cls.js = (ROOT / "staging/frontend/app.js").read_text(encoding="utf-8")

    def test_recursive_mutation_observer_is_removed(self):
        # Rewriting the same link's text inside a childList observer causes an
        # infinite feedback loop (each textContent assignment mutates childList).
        self.assertNotIn("MutationObserver", self.html)
        self.assertNotIn("clarifyExactGitHubSourceLink", self.html)

    def test_boot_only_loads_small_index_and_build_metadata(self):
        startup = self.js.split("async function initialize() {", 1)[1].split("function renderNamespaces()", 1)[0]
        self.assertIn("loadJSON('./data/pages.json')", startup)
        self.assertIn("loadJSON('./data/build-meta.json')", startup)
        self.assertNotIn("graph.json", startup)
        self.assertNotIn("search.json", startup)
        self.assertNotIn("ontology.json", startup)
        self.assertNotIn("loadFullPage", startup)

    def test_sidebar_does_not_fetch_all_portal_pages(self):
        sidebar = self.js.split("function renderSidebarPortals() {", 1)[1].split("function canonicalArticles()", 1)[0]
        self.assertNotIn("loadFullPage", sidebar)
        self.assertIn("pages.slice(0, 20)", sidebar)

    def test_compact_homepage_and_bounded_directories(self):
        overview = self.js.split("function renderOverview() {", 1)[1].split("function renderDirectory(", 1)[0]
        self.assertIn("BITwiki content index", overview)
        self.assertNotIn("loadFullPage(", overview)
        self.assertIn("maxResults = 40", self.js)
        self.assertIn("matches.slice(0, maxResults)", self.js)
        self.assertIn("maxResults: maxResults + 40", self.js)

    def test_expensive_data_only_loaded_on_specific_routes(self):
        self.assertIn("async function ensureGraph()", self.js)
        self.assertIn("async function ensureSearch()", self.js)
        self.assertIn("if (q) await ensureSearch();", self.js)
        self.assertIn("await ensureGraph();", self.js)

    def test_internal_section_links_preserve_destination_and_escape_fragments(self):
        fragment = 'A "quoted" heading & detail'
        escaped = 'A &quot;quoted&quot; heading &amp; detail'
        self.assertEqual(
            inline_markup(f'[[Measurement#{fragment}|Read example]]'),
            f'<a href="#/page/{stable_id("Measurement")}" data-section="{escaped}">Read example</a>',
        )
        self.assertEqual(
            inline_markup(f'[[#{fragment}|Same page]]'),
            f'<a href="#" data-local-section data-section="{escaped}">Same page</a>',
        )
        self.assertEqual(inline_markup('[[Measurement|Normal link]]'),
                         f'<a href="#/page/{stable_id("Measurement")}">Normal link</a>')
        self.assertEqual(inline_markup('[[#|Empty section]]'), 'Empty section')

    def test_canonical_directory_and_overview_share_optional_type_filter(self):
        self.assertIn("page.knowledge_object ?? Boolean(page.entity_type)", self.js)
        self.assertIn("state.pages.filter(isCanonicalArticle)", self.js)
        self.assertIn("!coreOnly || isCanonicalArticle(page)", self.js)

    def test_browser_cache_busted(self):
        self.assertIn("styles.css?v=compact-20261116", self.html)
        self.assertIn("app.js?v=canonical-objects-1", self.html)


if __name__ == "__main__":
    unittest.main()
