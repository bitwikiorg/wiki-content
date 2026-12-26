"""Dependency-free table checks; the optional CLI runs real SPARQL separately."""
import unittest

from check_reference_conformance import differences, expected
from export_reference_evidence import DCT, uri


class ReferenceConformanceTests(unittest.TestCase):
    def setUp(self):
        self.row = {
            "subject_iri": uri("claim", "article/claim"),
            "predicate_iri": DCT + "references", "object_iri": uri("work", "part"),
            "relation": "qualifies", "target_kind": "claim",
            "reference_id": "url:term", "reference_title": "A term in a standard",
            "source_url": "https://example.org/term",
            "alternate_source_url": "https://example.org/standard.pdf#page=22",
            "presentation": "Example/Technical", "locator": "A section",
            "claim": "This applies only under stated conditions.",
            "part_of": "standard:edition", "work_id": "standard:edition",
            "discovered_via": '["Publisher index"]', "verification": "page-checked: scope",
        }

    def test_check_detects_wrong_role_missing_locator_and_no_parent_citation(self):
        good = expected([self.row])
        bad = {k: v.copy() for k, v in good.items()}
        reference = self.row["object_iri"]
        parent = uri("work", self.row["work_id"])
        subject = self.row["subject_iri"]
        p = self.row["predicate_iri"]
        self.assertIn((reference, parent), good["parts"])
        self.assertNotIn((subject, p, parent), good["edges"])
        self.assertEqual(differences(good, good), {})
        bad["edges"].add((subject, p, parent))
        bad["roles"].remove((subject, p, reference, "qualifies"))
        bad["roles"].add((subject, p, reference, "supports_claim"))
        bad["identifiers"].remove((reference, self.row["alternate_source_url"]))
        report = differences(good, bad)
        self.assertEqual((report["roles"]["missing"], report["roles"]["extra"]), (1, 1))
        self.assertEqual(report["identifiers"]["missing"], 1)
        self.assertEqual(report["edges"]["extra"], 1)

    def test_exact_claim_and_assessment_notes_remain_independent_of_titles(self):
        data = expected([self.row])
        self.assertIn((self.row["subject_iri"], self.row["claim"]), data["descriptions"])
        self.assertIn((self.row["subject_iri"], "Section: A section"), data["descriptions"])
        self.assertTrue(any(t[-1] == "Discovery lead: Publisher index" for t in data["assessment_notes"]))
        self.assertTrue(any(t[-1] == "page-checked: scope" for t in data["assessment_notes"]))
        self.assertFalse(any(t[-1] == "page-checked: scope" for t in data["descriptions"]))

    def test_injection_like_iris_and_contradictory_work_id_fail_early(self):
        with self.assertRaisesRegex(ValueError, "canonical local"):
            expected([dict(self.row, subject_iri='urn:uuid:x> } FILTER (true) #')])
        with self.assertRaisesRegex(ValueError, "parent-work identity"):
            expected([dict(self.row, work_id=self.row["reference_id"])])
        with self.assertRaisesRegex(ValueError, "relation or target"):
            expected([dict(self.row, relation="about")])
