#!/usr/bin/env python3
"""Portable fixture tests plus a pinned evaluation on real PR sources."""
import importlib.util
import subprocess
import tempfile
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1]
REPO = SKILL.parents[1]
SPEC = importlib.util.spec_from_file_location("scan_articles", SKILL / "scripts/scan_articles.py")
SCAN = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(SCAN)
BASE = "34c02c120882f7f8e27c6a2ab98b17520e63701c"


class Signals(unittest.TestCase):
    def test_do_not_equate_markup_with_verified_work(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            folder = root / "Main" / "Example"
            folder.mkdir(parents=True)
            (folder.parent / "Example.mediawiki").write_text(
                '''{{Knowledge object|provenance=PR #166}}
<!-- <ref>fabrication</ref> {{#mermaid:hidden}} -->
<nowiki><ref>syntax example</ref></nowiki>
<ref name="book">http://doi.org/10.1234/EXAMPLE</ref>
<ref name="book" />
<ref name="book">https://doi.org/10.1234/example.</ref>
{{#mermaid:graph TD; A-->B}}
== Sources ==
* Printed source, edition 2, p. 73.
* [https://example.org/article Publisher's work]
* [[Example/Simple|Reader navigation rather than bibliography]]
== Other ==
* A non-reference list item.
''', encoding="utf-8")
            (folder / "Simple.mediawiki").write_text("#REDIRECT [[Example]]", encoding="utf-8")
            pages = SCAN.family("Example", root)["source_presentations"]
            canonical = pages["canonical"]
            self.assertEqual(canonical["inline_ref_openers"], 2)
            self.assertEqual(canonical["named_ref_reuse_signals"], 1)
            self.assertEqual(canonical["explicit_doi_candidates"], ["10.1234/example"])
            self.assertEqual(canonical["visual_syntax_candidates"], ["mermaid"])
            self.assertEqual(canonical["possible_editorial_lineage_in_provenance"], ["PR #166"])
            self.assertEqual([e["has_explicit_external_locator"] for e in canonical["bibliography_entries"]], [False, True])
            self.assertTrue(pages["Simple"]["redirect"])
            self.assertFalse(pages["Technical"]["present"])

    def test_declared_titles_cannot_read_outside_main(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            main = root / "Main"
            main.mkdir()
            target = root / "private.mediawiki"
            target.write_text("never read", encoding="utf-8")
            (main / "Example.mediawiki").symlink_to(target)
            for title in ("../private", "Main:private", "Example"):
                with self.subTest(title=title), self.assertRaises(ValueError):
                    SCAN.family(title, root)

    def test_editorial_locator_not_subject_provenance(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            main = root / "Main"
            main.mkdir()
            (main / "Example.mediawiki").write_text(
                '{{Knowledge object|provenance=Journal edition, 1950}}'
                "\n'''The first revision was recorded in commit abc1234.'''\n"
                '<syntaxhighlight lang=text>{{#mermaid:example}}</syntaxhighlight>',
                encoding="utf-8")
            result = SCAN.family("Example", root)["source_presentations"]["canonical"]
            self.assertEqual(result["possible_editorial_lineage_in_provenance"], [])
            self.assertEqual(result["visual_syntax_candidates"], [])

    def test_real_pr_readback_not_current_tree(self):
        has_base = subprocess.run(["git", "-C", str(REPO), "cat-file", "-e", BASE], capture_output=True)
        if has_base.returncode:
            self.skipTest("Pinned PR source history not present")
        paths = [
            "Main/Probability.mediawiki", "Main/Probability/Simple.mediawiki",
            "Main/Probability/Technical.mediawiki", "Main/Game theory.mediawiki",
            "Main/Decision theory.mediawiki", "Main/Brier score.mediawiki",
        ]
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for path in paths:
                payload = subprocess.check_output(["git", "-C", str(REPO), "show", f"{BASE}:{path}"])
                out = root / path
                out.parent.mkdir(parents=True, exist_ok=True)
                out.write_bytes(payload)
            probability = SCAN.family("Probability", root)["source_presentations"]
            self.assertEqual(len(probability["Technical"]["bibliography_entries"]), 3)
            self.assertEqual(probability["Technical"]["inline_ref_openers"], 0)
            self.assertEqual(probability["canonical"]["inline_ref_openers"], 1)
            self.assertIn("V2 public corpus", probability["canonical"]["possible_editorial_lineage_in_provenance"][0])
            game = SCAN.family("Game theory", root)["source_presentations"]["canonical"]
            self.assertEqual(len(game["explicit_doi_candidates"]), 3)
            decision = SCAN.family("Decision theory", root)["source_presentations"]["canonical"]
            wiki = SCAN.family("Brier score", root)["source_presentations"]
            self.assertEqual(decision["explicit_doi_candidates"], ["10.1109/tssc.1966.300074"])
            self.assertEqual(wiki["canonical"]["inline_ref_openers"], 2)
            self.assertFalse(wiki["Simple"]["present"])


if __name__ == "__main__":
    unittest.main()
