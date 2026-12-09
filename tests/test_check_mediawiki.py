import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import unittest
from unittest.mock import patch
from check_mediawiki import Render, check, inspect
from deployment_plan import build_plan, ROOT


class CompatibilityTests(unittest.TestCase):
    def test_titles_match_literal_stylesheet_references(self):
        by_title = {r["title"]: r for r in build_plan()["pages"]}
        css = list((ROOT / "Template").rglob("*.css"))
        self.assertTrue(css)
        for path in css:
            title = "Template:" + path.relative_to(ROOT / "Template").as_posix()
            self.assertEqual(by_title[title]["content_model"], "sanitized-css")
        self.assertEqual(by_title["MediaWiki:Common.css"]["content_model"], "css")

    def test_missing_real_transclusion_fails(self):
        parsed = {"text": "<p>Example</p>", "templates": [{"ns": 10, "title": "Template:Needed"}]}
        self.assertEqual(inspect(parsed, {"Template:Needed": {"missing": True}}),
                         ["missing transclusion: Template:Needed"])

    def test_parser_errors_and_unsupported_tags_fail(self):
        html = '<strong class="error">Missing stylesheet</strong>&lt;categorytree&gt;Example'
        self.assertEqual(Render(html).errors, {"error", "unrendered tag: categorytree"})

    def test_examples_are_not_errors(self):
        self.assertFalse(Render("<pre>&lt;ref&gt;</pre><code>&lt;math&gt;</code>").errors)

    @patch("check_mediawiki.states", return_value={"Page": {"contentmodel": "wikitext", "redirect": True}})
    @patch("check_mediawiki.api")
    def test_unresolved_redirect_fails(self, api, _states):
        api.return_value = {"parse": {"title": "Page", "text": "Redirect"}}
        rows, _ = check("http://wiki/api.php", [{"title":"Page", "content_model":"wikitext", "surface":"Main"}])
        self.assertIn("redirect did not resolve", rows[0]["failures"])


if __name__ == "__main__":
    unittest.main()
