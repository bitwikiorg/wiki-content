#!/usr/bin/env python3
"""Demonstrate bounded false greens in one pinned BITwiki draft review."""

import csv
import importlib.util
import io
import json
import math
import subprocess
import sys
import tempfile
import unittest
from collections import Counter
from fractions import Fraction
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
REF = "0bfc571caeb91f59a2aa5a6d6fd67920fbd8c913"
SCAN = importlib.util.spec_from_file_location("scan_articles", HERE.parent / "scripts/scan_articles.py")
SCANNER = importlib.util.module_from_spec(SCAN)
SCAN.loader.exec_module(SCANNER)


def show(path):
    return subprocess.check_output(["git", "-C", str(ROOT), "show", f"{REF}:{path}"])


class EvidenceBoundaries(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if subprocess.run(["git", "-C", str(ROOT), "cat-file", "-e", REF], capture_output=True).returncode:
            raise unittest.SkipTest(f"pinned history unavailable: {REF}")

    def test_positive_export_does_not_validate_the_exact_claim(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            paths = ["scripts/export_reference_evidence.py", "data/reference-audit/control-chart.json",
                     "Main/Control chart.mediawiki", "Main/Control chart/Simple.mediawiki",
                     "Main/Control chart/Technical.mediawiki"]
            for filename in paths:
                dest = repo / filename
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(show(filename))
            export, ledger = [repo / p for p in paths[:2]]
            data = json.loads(ledger.read_bytes())
            link = next(row for row in data["links"] if row["target"] == "Control chart#What the chart measures")
            self.assertIn("Subgroup means", link["claim"])
            false_claim = "A process is in statistical control whenever every observed item satisfies its specification."
            link["claim"] = false_claim
            # Mutate only a throwaway ledger, retaining the valid source citation and locator.
            candidate = ledger.with_name("negative-source-scope.json")
            candidate.write_text(json.dumps(data), encoding="utf-8")
            for selected in (ledger, candidate):
                result = subprocess.run([sys.executable, str(export), "--root", str(repo), str(selected)],
                                        text=True, capture_output=True)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(json.loads(result.stderr)["rejected"], [])
                rows = list(csv.DictReader(io.StringIO(result.stdout), delimiter="\t"))
                self.assertEqual(len(rows), 3)
                self.assertEqual(any(r["claim"] == false_claim for r in rows), selected == candidate)
            source = (repo / paths[2]).read_text(encoding="utf-8")
            self.assertIn("103, 103, 104 and 104", source)
            self.assertIn("94 to 106", source)
            readings = (103, 103, 104, 104)
            upper_control = 100 + 3 * (2 / math.sqrt(len(readings)))
            self.assertTrue(all(94 <= x <= 106 for x in readings))
            self.assertGreater(sum(readings) / len(readings), upper_control)

    def test_named_bibliography_can_contain_unresolved_placeholders(self):
        source = show("Main/Validation set/Technical.mediawiki").decode()
        ready = SCANNER.source_rows(source)
        self.assertEqual(len(ready), 2)
        self.assertIn({"item": "statistical model-selection texts.", "has_explicit_external_locator": False}, ready)
        self.assertIn("the extremal selected estimate is optimistically biased", source)
        # Common-mode mean-zero noise alone does not cause selection on noise.
        risk = (Fraction(1, 5), Fraction(3, 10))
        observed_selected = []
        for perturbation in (Fraction(-1, 20), Fraction(1, 20)):
            scores = [r + perturbation for r in risk]
            self.assertEqual(scores.index(min(scores)), 0)
            observed_selected.append(min(scores))
        self.assertEqual(sum(observed_selected) / 2, risk[0])

    def test_recorded_access_values_distinguish_unread_and_absent(self):
        records = json.loads(show("data/reference-audit/goal-pursuit.json"))["comparators"]
        counts = Counter(row["outcome"] for row in records)
        self.assertEqual(counts, {"read": 1, "unverified-access": 2, "indexed-adjacent": 2})
        self.assertNotIn("missing", counts)
        self.assertTrue(all(row["url"] for row in records))


if __name__ == "__main__":
    unittest.main()
