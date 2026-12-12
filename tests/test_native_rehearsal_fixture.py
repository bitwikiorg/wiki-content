"""Check the disposable fixture structure; never run native wiki actions."""
import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from deployment_plan import build_plan

FIXTURE = ROOT / "tests/native_rehearsal/fixture.json"


class NativeRehearsalFixtureTests(unittest.TestCase):
    def setUp(self):
        self.fixture = json.loads(FIXTURE.read_text())
        self.pages = {p["title"]: p["source"] for p in self.fixture["pages"]}
        self.expect = self.fixture["expected"]

    def test_fixture_is_not_a_deployable_source_surface(self):
        self.assertEqual(len(self.pages), len(self.fixture["pages"]))
        self.assertTrue(all((ROOT / name).is_file() for name in self.fixture["repository_pages"]))
        self.assertTrue(all(p["model"] == "wikitext" for p in self.fixture["pages"]))
        plan = build_plan()
        deployable = {page["title"] for page in plan["pages"]}
        self.assertFalse(self.pages.keys() & deployable)

    def test_marked_region_contains_reference_but_not_identity_or_data_store(self):
        page = self.pages[self.expect["subject_title"]]
        m = re.search(r'<section begin="([^"]+)"\s*/>(.*?)<section end="\1"\s*/>', page, re.S)
        self.assertIsNotNone(m)
        label, fragment = m.groups()
        self.assertIn(self.expect["claim_sentence"], fragment)
        self.assertIn(self.expect["source_url"], fragment)
        for excluded in (self.expect["excluded_source_marker"], "Knowledge object", "BW rehearsal evidence row"):
            self.assertNotIn(excluded, fragment)
            self.assertIn(excluded, page)
        reader = self.pages[self.expect["citation_title"]]
        self.assertIn("{{#lst:" + self.expect["subject_title"] + "|" + label + "}}", reader)
        name = re.search(r'<ref name="([^"]+)">', fragment)[1]
        self.assertIn('<ref name="' + name + '" />', reader)
        self.assertEqual(reader.count("<references />"), 1)
        self.assertNotIn(self.expect["source_url"], reader)

    def test_table_declaration_storage_and_query_match_exact_fixture_rows(self):
        doc = self.pages["Template:BW rehearsal evidence row"]
        table = self.expect["cargo_table"]
        declared, stored = re.search(r"<noinclude>(.+)</noinclude><includeonly>(.+)</includeonly>", doc, re.S).groups()
        self.assertIn("{{#cargo_declare:_table=" + table, declared)
        self.assertIn("{{#cargo_store:_table=" + table, stored)
        self.assertNotIn("#cargo_store", declared)
        self.assertNotIn("#cargo_declare", stored)
        row = self.expect["cargo_row"]
        subject = self.pages[self.expect["subject_title"]]
        queries = self.pages[self.expect["query_title"]]
        self.assertIn("#cargo_query:tables=" + table, queries)
        self.assertIn("#ask:[[" + self.expect["subject_title"] + "]]", queries)
        self.assertIn("|fields=" + ",".join(row), queries)
        for field, value in row.items():
            self.assertIn("|" + field + "=" + ("URL" if field == "Source_url" else "String"), declared)
            self.assertIn("|" + field + "={{{" + field.lower() + "|}}}", stored)
            self.assertIn("|" + field.lower() + "=" + value, subject)

    def test_edit_history_never_becomes_subject_or_reference_metadata(self):
        marker = self.expect["edit_marker"]
        self.assertEqual([t for t, s in self.pages.items() if marker in s],
                         ["Talk:" + self.expect["subject_title"]])
        subject = self.pages[self.expect["subject_title"]]
        self.assertIn("|provenance=" + self.expect["subject_origin"], subject)
        self.assertIn("|subject_origin=" + self.expect["subject_origin"], subject)
        self.assertIn("|status=" + self.expect["valid_status"], subject)
        bad = self.pages[self.expect["invalid_title"]]
        self.assertIn("|status=" + self.expect["invalid_status"], bad)
        self.assertNotIn("#cargo_store", bad)
        self.assertNotIn("BW rehearsal evidence row", bad)
