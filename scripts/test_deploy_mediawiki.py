"""Regression checks for MediaWiki's stored text normalization."""

from unittest import TestCase

from deploy_mediawiki import same_wiki_text
from deployment_plan import build_plan


class WikiTextComparisonTests(TestCase):
    def test_normalizes_source_line_endings_and_terminal_whitespace(self):
        source = "  first  \r\nsecond\rthird \t\r\n\v\0"
        actual = "  first  \nsecond\nthird"
        for model in ("wikitext", "Scribunto"):
            with self.subTest(model=model):
                self.assertTrue(same_wiki_text(actual, source, model))

    def test_preserves_changes_outside_the_normalization(self):
        for model in ("wikitext", "Scribunto"):
            for actual in ("first\nsecond", " first \nchanged", " first \nsecond\n"):
                with self.subTest(model=model, actual=actual):
                    self.assertFalse(same_wiki_text(actual, " first \r\nsecond\n", model))
            with self.subTest(model=model, whitespace="nonbreaking space"):
                self.assertFalse(same_wiki_text("text", "text\u00a0", model))

    def test_other_models_require_exact_text(self):
        self.assertTrue(same_wiki_text("{}\n", "{}\n", "json"))
        self.assertFalse(same_wiki_text("{}", "{}\n", "json"))

class SiteInterfaceDeploymentTests(TestCase):
    def test_known_interface_files_keep_their_runtime_titles_and_models(self):
        indexed = {page["source_path"]: page for page in build_plan()["pages"]}
        for source, title, model in (
            ("MediaWiki/Common.css", "MediaWiki:Common.css", "css"),
            ("MediaWiki/KnowledgeGraphOptions.js", "MediaWiki:KnowledgeGraphOptions", "javascript"),
        ):
            with self.subTest(source=source):
                self.assertEqual(indexed[source]["title"], title)
                self.assertEqual(indexed[source]["content_model"], model)
