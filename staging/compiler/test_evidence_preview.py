"""Optional evidence views keep sources separate and execute no external process."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import build
from evidence_preview import CITATION_QUERY, render, repo_script


class EvidencePreviewTests(unittest.TestCase):
    def test_actual_preview_has_independent_labeled_layers_without_runtime_dependencies(self):
        ledger = build.ROOT / "data" / "reference-audit" / "stochastic-chains.json"
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            with patch("subprocess.Popen", side_effect=AssertionError("external process attempted")), \
                 patch.dict("sys.modules", {"rdflib": None}):
                result = build.build(root / "opt-in", evidence_subject="Markov chain", evidence_ledgers=[ledger])
                default = build.build(root / "default")
            self.assertEqual(result["evidence_preview"], "evidence/index.html")
            self.assertNotIn("evidence_preview", default)
            self.assertFalse((root / "default/site/evidence").exists())
            site = root / "opt-in/site"
            self.assertIn('href="./evidence/index.html"', (site / "index.html").read_text())
            pages = {p["title"]: p for p in json.loads((site / "data/pages.json").read_text())}
            self.assertTrue(pages["Markov chain"]["knowledge_object"])
            self.assertIsNone(pages["Markov chain"]["entity_type"])
            self.assertFalse(pages["Markov chain/Technical"]["knowledge_object"])
            data = json.loads((site / "evidence/neighborhood.json").read_text())
            triples = {tuple(row[k] for k in ("source", "predicate", "target")) for row in data["authored_edges"]}
            self.assertIn(("Markov chain", "Depends on", "Conditional probability"), triples)
            self.assertIn(("Markov chain", "Related to", "Poisson process"), triples)
            self.assertNotIn(("Poisson process", "Depends on", "Markov chain"), triples)
            self.assertEqual(data["counts"]["exported_rows"], 2)
            self.assertTrue(all(row["article"] == "Markov chain" for row in data["evidence_associations"]))
            self.assertTrue(all(len(row["audit_ledgers"][0]["sha256"]) == 64 for row in data["evidence_associations"]))
            text = (site / "evidence/neighborhood.dot").read_text()
            self.assertIn("style=solid", text)
            self.assertIn("style=dashed", text)

            exporter = repo_script(build.ROOT, "export_reference_evidence")
            canonical, rejected = exporter.collect(build.ROOT, [ledger])
            self.assertFalse(rejected)
            selected = [row for row in canonical if row["article"] == "Markov chain"]
            self.assertLess(len(selected), len(canonical))
            self.assertEqual((site / "evidence/neighborhood.nt").read_text(), exporter.ntriples(selected))
            self.assertEqual((site / "evidence/neighborhood.rq").read_text(), CITATION_QUERY)
            evidence_page = (site / "evidence/index.html").read_text()
            self.assertIn('href="./neighborhood.nt" download', evidence_page)
            self.assertIn('href="./neighborhood.rq" download', evidence_page)
            self.assertIn("not the authored semantic edges", evidence_page)
            self.assertIn(
                '<a href="../#/wiki/Markov_chain%2FTechnical?section=Stationarity%20is%20not%20always%20convergence">'
                'Markov chain/Technical § Stationarity is not always convergence</a>', evidence_page,
            )
            self.assertIn(
                '<a href="../#/wiki/Markov_chain?section=Historical%20example">'
                'Markov chain § Historical example</a>', evidence_page,
            )

    def test_unreviewed_inputs_fail_before_existing_output_is_replaced(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            private = root / "private.json"
            private.write_text("private notes")
            out = root / "preserve"
            out.mkdir()
            sentinel = out / "existing"
            sentinel.write_text("keep this")
            with self.assertRaisesRegex(ValueError, "data/reference-audit"):
                build.build(out, evidence_subject="Markov chain", evidence_ledgers=[private])
            self.assertEqual(sentinel.read_text(), "keep this")

    def test_untrusted_input_remains_text_in_html_and_dot(self):
        injection = '</table><script>alert(1)</script>" [href="javascript:bad"]'
        data = {
            "subject": injection, "page_id": 'x" onclick="bad',
            "counts": {"exported_rows": 1, "selected_reference_records": 1, "selected_works": 1},
            "authored_edges": [],
            "evidence_associations": [{
                "reference_title": injection, "reference_id": "url:evil", "target_kind": "claim",
                "relation": "supports_claim", "presentation": "Example", "locator": injection,
                "claim": injection, "subject_iri": "urn:claim", "part_of": "",
                "source_url": "javascript:bad", "verification": injection,
            }],
        }
        html = render(data)
        self.assertNotIn("<script>", html)
        self.assertNotIn('onclick="bad', html)
        self.assertNotIn('href="javascript:bad', html)
        self.assertIn("&lt;script&gt;", html)
        renderer = repo_script(build.ROOT, "render_evidence_neighborhood")
        data["evidence_associations"][0]["article"] = injection
        source = renderer.graphviz_neighborhood(
            injection, {"nodes": [{"id": "a", "title": injection}], "edges": []},
            data["evidence_associations"], limit=12,
        )
        self.assertNotIn('label="" [href=', source)
        self.assertIn(r'\"javascript:bad\"', source)
        self.assertNotIn('URL=', source)
