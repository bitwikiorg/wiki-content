#!/usr/bin/env python3
"""Replay actual Control chart claim mapping and one negative case per gate."""
import copy
import importlib.util
import json
import math
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
SPEC = importlib.util.spec_from_file_location("ledger", HERE.parent / "scripts/check_reference_ledger.py")
LEDGER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(LEDGER)
FIXTURE = json.loads((HERE / "control-chart-ledger.json").read_text(encoding="utf-8"))


class EvidenceLedger(unittest.TestCase):
    def test_actual_article_separates_sources_and_derivation(self):
        result = LEDGER.verify(REPO, FIXTURE)
        self.assertEqual((result["works"], result["claim_locators"], result["typed_links"]), (2, 4, 4))
        self.assertEqual(result["evidence_status_counts"]["passage_checked"], 3)
        self.assertEqual(result["evidence_status_counts"]["derived_checked"], 1)
        p = math.erfc(3 / math.sqrt(2))
        self.assertAlmostEqual(p, .002699796, places=8)
        self.assertAlmostEqual(1 - (1 - p) ** 100, .23688360375, places=10)

    def test_wrong_or_stale_claim_locator_is_not_accepted(self):
        draft = copy.deepcopy(FIXTURE)
        draft["assertion_links"][0]["excerpt"] = "checks whether all measurements passed approval"
        with self.assertRaisesRegex(ValueError, "claim locator absent"):
            LEDGER.verify(REPO, draft)

    def test_doi_url_and_doi_literal_do_not_count_twice(self):
        draft = copy.deepcopy(FIXTURE)
        draft["works"][0]["locator"] = "https://doi.org/10.1234/Test%2Fcase"
        draft["works"][1]["locator"] = "doi:10.1234/test/case"
        with self.assertRaisesRegex(ValueError, "duplicate locator"):
            LEDGER.verify(REPO, draft)

    def test_handbook_reference_is_not_an_implicit_computation(self):
        draft = copy.deepcopy(FIXTURE)
        del draft["assertion_links"][2]["derivation"]
        with self.assertRaisesRegex(ValueError, "derived claim lacks"):
            LEDGER.verify(REPO, draft)

    def test_abstract_access_without_disclosed_limit_is_not_promoted(self):
        draft = copy.deepcopy(FIXTURE)
        draft["assertion_links"][0]["verification"] = "abstract_checked"
        with self.assertRaisesRegex(ValueError, "limited evidence"):
            LEDGER.verify(REPO, draft)


if __name__ == "__main__":
    unittest.main()
