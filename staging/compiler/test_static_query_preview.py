"""The workbench uses a resolved authored projection, never native SMW."""
import unittest

from build import (
    ROOT, apply_static_query_previews, build_graph, collect_pages, load_json,
    parse_page, render_preview,
)
from static_query_preview import QUERY_SOURCE, relation_rows, result_markup


class StaticQueryPreviewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        manifest = load_json(ROOT / "manifest.json")
        schema = load_json(ROOT / "bitwiki-runtime-schema.json")
        cls.relationships = frozenset(schema["relationships"])
        cls.pages = collect_pages(manifest, schema)
        cls.graph = build_graph(cls.pages, cls.relationships)
        cls.by_title = {p["title"]: p for p in cls.pages}
        cls.domains = {p["title"]: p["parsed"]["identity"].get("domain", "") for p in cls.pages}

    def test_current_source_graph_projects_both_exact_queries(self):
        markov = ("Markov chain", "Conditional probability", "Poisson process")
        poisson = ("Markov chain", "Mathematics, Computer science")
        self.assertEqual(relation_rows("Markov chain", self.graph, self.domains)[1], [markov])
        self.assertEqual(relation_rows("Poisson process", self.graph, self.domains)[1], [poisson])
        poisson_page = self.by_title["Poisson process"]
        markov_page = self.by_title["Markov chain"]
        self.assertNotIn("<table", poisson_page["preview_html"])
        self.assertIn("query not executed", poisson_page["preview_html"])
        pages = [p.copy() for p in self.pages]
        apply_static_query_previews(pages, self.graph, self.relationships)
        by_title = {p["title"]: p for p in pages}
        for title in ("Markov chain", "Poisson process"):
            data = by_title[title]
            self.assertEqual(self.by_title[title]["source"], data["source"])
            self.assertIn("Source-graph preview; native Semantic MediaWiki query not executed.", data["preview_html"])
            self.assertNotIn("{{#ask:", data["preview_html"])
        self.assertIn("<td>Markov chain</td><td>Conditional probability</td><td>Poisson process</td>",
                      by_title["Markov chain"]["preview_html"])
        self.assertIn("<td>Markov chain</td><td>Mathematics, Computer science</td>", by_title["Poisson process"]["preview_html"])
        self.assertNotIn("<td>Poisson process</td><td>", by_title["Poisson process"]["preview_html"])
        self.assertEqual(self.by_title["Markov chain"]["parsed"], markov_page["parsed"])

    def test_unsupported_query_stays_labeled_and_selector_is_not_an_assertion(self):
        query = QUERY_SOURCE["Poisson process"].replace("|limit=12", "|limit=13")
        source = "[[Related to::A source]]\n" + query + "\n"
        projections = result_markup("Poisson process", self.graph, self.domains)
        html = render_preview(source, "wikitext", query_projections=projections)
        self.assertIn("Semantic MediaWiki query not executed in this static preview.", html)
        self.assertNotIn("<table", html)
        self.assertNotIn("#ask", html)
        parsed = parse_page(source, self.relationships)
        self.assertEqual([(r["property"], r["target"]) for r in parsed["semantic"]],
                         [("Related to", "A source")])
        self.assertIn("Property:Related to", parsed["properties"])

    def test_literals_and_nonsemantic_or_wrong_direction_edges_do_not_become_results(self):
        literal = "<pre>\n" + QUERY_SOURCE["Poisson process"] + "\n</pre>\n"
        self.assertIn("#ask", render_preview(literal, "wikitext"))
        ids = {p["title"]: p["id"] for p in self.pages}
        synthetic = {**self.graph, "edges": [*self.graph["edges"],
            {"source": ids["Poisson process"], "target": ids["Markov chain"],
             "type": "Related to", "resolved": True, "layer": "semantic"},
            {"source": ids["Learning"], "target": ids["Poisson process"],
             "type": "Related to", "resolved": True, "layer": "structural"},
            {"source": ids["Memory"], "target": ids["Poisson process"],
             "type": "Related to", "resolved": False, "layer": "semantic"},
        ]}
        self.assertEqual(relation_rows("Poisson process", synthetic, self.domains)[1],
                         [("Markov chain", "Mathematics, Computer science")])
