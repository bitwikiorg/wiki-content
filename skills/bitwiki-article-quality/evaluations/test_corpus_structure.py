#!/usr/bin/env python3
"""Verify simple role exclusions, paired sources, and pinned Git-tree counts."""

import importlib.util
import unittest

from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
SPEC = importlib.util.spec_from_file_location("corpus", HERE.parent / "scripts/compare_corpus_structure.py")
CORPUS = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(CORPUS)


class CorpusScreen(unittest.TestCase):
    def test_counts_subjects_not_paths_or_bibliography_markers(self):
        rows = {
            "Main/Subject.mediawiki": "<!-- <ref>ignore</ref> -->{{#mermaid:graph TD; A-->B;}}",
            "Main/Subject/Simple.mediawiki": "<ref name='shared' />",
            "Main/Subject/Technical.mediawiki": "<ref name='shared'>Locatable book</ref>",
            "Main/Subject/Definition.mediawiki": "Book Matter, not a new subject",
            "Main/Other/Technical.mediawiki": "#REDIRECT [[Subject/Technical]]",
            "Main/Other/Simple.mediawiki": "orphan",
            "Main/AdS/CFT correspondence.mediawiki": "Slash-title article",
            "Main/Outline of artificial intelligence.mediawiki": "navigation",
            "Main/Outline of artificial intelligence/Simple.mediawiki": "navigation",
            "Main/Main Page.mediawiki": "landing page",
            "Main/Test set.mediawiki": "real subject despite the word Test",
            "tests/native_rehearsal/Fake.mediawiki": "do not count",
        }
        report = CORPUS.summarize(rows)
        self.assertEqual(report["counts"]["main_source_paths"], 11)
        self.assertEqual(report["counts"]["subject_families"], 3)
        self.assertEqual(report["counts"]["paired_families"], 1)
        self.assertEqual(report["counts"]["any_inline_citation"], 1)
        self.assertEqual(report["counts"]["any_mermaid_marker"], 1)
        self.assertEqual(report["counts"]["paired_both_inline_citation"], 0)
        self.assertEqual(report["orphan_reading_paths"], ["Other/Simple"])
        self.assertEqual(report["signals_by_family"]["Subject"]["citation"], ["Technical"])
        self.assertEqual(report["signals_by_family"]["Subject"]["named_ref_reuse"], ["Simple"])

    def test_frozen_comparison_and_independent_diff_identity(self):
        base = "33f88c33c81529f9b14faff006c8f4718b40d381"
        head = "32190f60ecc1320bf2860215edc372297dbed684"
        try:
            _, a = CORPUS.snapshot(REPO, base)
            _, b = CORPUS.snapshot(REPO, head)
        except CORPUS.subprocess.CalledProcessError:
            self.skipTest("frozen PR trees are not available in this clone")
        before, after = CORPUS.summarize(a), CORPUS.summarize(b)
        for report, expected in [(before, (1356, 499, 404)), (after, (1434, 555, 415))]:
            c = report["counts"]
            self.assertEqual((c["main_source_paths"], c["subject_families"], c["paired_families"]), expected)
            self.assertEqual(sum(c["roles"].values()), c["main_source_paths"])
        diff = CORPUS.git(REPO, "diff", "--name-only", "--diff-filter=A", "-z", base, head, "--", "Main").decode().split("\0")
        additions = [p for p in diff if p.endswith(".mediawiki")]
        self.assertEqual(len(additions), 78)
        canonical_additions = {
            p[5:-10] for p in additions if p.count("/") == 1
        }
        self.assertEqual(canonical_additions, set(after["signals_by_family"]) - set(before["signals_by_family"]))
        self.assertEqual(sum(p.endswith("/Simple.mediawiki") for p in additions), 11)
        self.assertEqual(sum(p.endswith("/Technical.mediawiki") for p in additions), 11)


if __name__ == "__main__":
    unittest.main()
