import unittest

from render_evidence_neighborhood import graphviz_neighborhood


class EvidenceNeighborhoodTests(unittest.TestCase):
    def setUp(self):
        self.graph = {
            "nodes": [{"id": "a", "title": "A"}, {"id": "b", "title": "B"},
                      {"id": "c", "title": "C"}],
            "edges": [
                {"source": "b", "target": "a", "type": "Related to",
                 "layer": "semantic", "resolved": True},
                {"source": "a", "target": "c", "type": "Wiki link",
                 "layer": "structural", "resolved": True},
                {"source": "a", "target": None, "type": "Depends on",
                 "layer": "semantic", "resolved": False},
            ],
        }
        self.evidence = [
            {"article": "A", "presentation": "A/Technical", "target_kind": "claim",
             "relation": "qualifies", "claim": 'Bounded "example"', "locator": "Test",
             "reference_id": "doi:10/example", "reference_title": "Example study"},
        ]

    def test_keeps_actual_edge_layers_distinct_without_deriving_edges(self):
        result = graphviz_neighborhood("A", self.graph, self.evidence, 12)
        self.assertEqual(result.count('label="Related to"'), 1)
        self.assertIn('style=dashed, label="qualifies"', result)
        self.assertIn('style=dotted, label="states"', result)
        self.assertIn(r'Bounded \"example\"', result)
        for omitted in ("Wiki link", "Depends on", "supports_claim"):
            self.assertNotIn(omitted, result)

    def test_passages_remain_separate_from_parent_and_claims_without_heading_render(self):
        record = dict(self.evidence[0], locator="", reference_id="url:term",
                      reference_title="VIM term", part_of="standard:vim")
        result = graphviz_neighborhood("A", self.graph, [record], 12)
        self.assertIn("Article-level claim", result)
        self.assertIn('style=dashed, label="part of work"', result)
        self.assertIn('label="standard:vim"', result)
        self.assertIn("passage_", result)
        self.assertEqual(result.count('label="qualifies"'), 1)

    def test_order_limit_and_missing_subject(self):
        doubled = self.evidence + [dict(self.evidence[0], claim="Other", locator="Other")]
        a = graphviz_neighborhood("A", self.graph, doubled, 1)
        b = graphviz_neighborhood("A", self.graph, doubled[::-1], 1)
        self.assertEqual(a, b)
        self.assertIn("Limited to 1 per input layer", a)
        self.assertEqual(a.count('label="qualifies"'), 1)
        with self.assertRaisesRegex(ValueError, "unknown"):
            graphviz_neighborhood("absent", self.graph, [], 1)


if __name__ == "__main__":
    unittest.main()
