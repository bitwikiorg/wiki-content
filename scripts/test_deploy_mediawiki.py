"""Regression checks for MediaWiki's stored text normalization."""

from unittest import TestCase

from deploy_mediawiki import same_wiki_text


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
