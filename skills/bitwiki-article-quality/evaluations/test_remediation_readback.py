#!/usr/bin/env python3
"""Pin two remediation readbacks and test why an empty audit alone is insufficient."""

import importlib.util
import subprocess
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
BEFORE = "32190f60ecc1320bf2860215edc372297dbed684"
AFTER = "b81b12249995864bcda806c9ff190184a109f2e0"


def load(name, file):
    spec = importlib.util.spec_from_file_location(name, file)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


AUDIT = load("subject_provenance", REPO / "scripts/audit_subject_provenance.py")
CORPUS = load("corpus_structure", HERE.parent / "scripts/compare_corpus_structure.py")
TOPICS = ("Brier score", "Probability calibration", "Receiver operating characteristic")


def source(ref, title):
    return CORPUS.git(REPO, "show", f"{ref}:Main/{title}.mediawiki").decode()


def family_slice(ref):
    files = {}
    for title in TOPICS:
        paths = CORPUS.git(REPO, "ls-tree", "-r", "-z", "--name-only", ref, "--",
                           f"Main/{title}.mediawiki", f"Main/{title}").decode().split("\0")
        for path in paths:
            if path.endswith(".mediawiki"):
                files[path] = CORPUS.git(REPO, "show", f"{ref}:{path}").decode()
    return CORPUS.summarize(files)


def verified_probability_replacement(page):
    """Fixture-specific restoration check, not a rule that optional provenance is mandatory."""
    match = AUDIT.OBJECT.search(page)
    fields = {} if match is None else {
        p["value"].strip() for p in AUDIT.FIELD.finditer(match["body"])
    }
    return (not list(AUDIT.findings(page)) and len(fields) == 1 and
            all(term in next(iter(fields)) for term in ("Kolmogorov (1933)", "de Finetti (1937)")) and
            "kolmogorov_foundations.pdf" in page and "AIHP_1937__7_1_1_0" in page)


class RemediationReadback(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        for ref in (BEFORE, AFTER):
            if subprocess.run(["git", "-C", str(REPO), "cat-file", "-e", ref], capture_output=True).returncode:
                raise unittest.SkipTest(f"pinned history unavailable: {ref}")

    def test_before_and_after_subject_lineage(self):
        prior, current = [source(ref, "Probability") for ref in (BEFORE, AFTER)]
        self.assertEqual([(row["surface"], row["reason"]) for row in AUDIT.findings(prior)],
                         [("knowledge_object_parameter", "legacy_corpus_ingestion")])
        self.assertFalse(verified_probability_replacement(prior))
        self.assertTrue(verified_probability_replacement(current))

    def test_marker_disappearing_is_not_proof_of_repair(self):
        good = source(AFTER, "Probability")
        after_match = AUDIT.OBJECT.search(good)
        old_value, = [m["value"] for m in AUDIT.FIELD.finditer(after_match["body"])]
        for redacted in ("", "Migrated from an earlier draft"):
            mutated = good.replace(old_value, redacted, 1)
            with self.subTest(redacted=redacted):
                self.assertEqual(list(AUDIT.findings(mutated)), [])
                self.assertFalse(verified_probability_replacement(mutated))
        legacy_without_pr = good.replace(old_value, "V2 public corpus; Wave 5 compiled context", 1)
        self.assertEqual([row["reason"] for row in AUDIT.findings(legacy_without_pr)], ["legacy_corpus_ingestion"])

    def test_forecast_cluster_gained_depths_not_duplicate_subjects(self):
        a, b = map(family_slice, (BEFORE, AFTER))
        self.assertEqual(set(a["signals_by_family"]), set(TOPICS))
        self.assertEqual(set(b["signals_by_family"]), set(TOPICS))
        self.assertEqual((a["counts"]["paired_families"], b["counts"]["paired_families"]), (0, 3))
        self.assertEqual((a["counts"]["main_source_paths"], b["counts"]["main_source_paths"]), (3, 9))
        self.assertEqual(b["counts"]["paired_both_inline_citation"], 3)
        self.assertEqual(b["counts"]["paired_both_mermaid_marker"], 3)


if __name__ == "__main__":
    unittest.main()
