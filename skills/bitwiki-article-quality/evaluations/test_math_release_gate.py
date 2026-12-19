#!/usr/bin/env python3
"""Replay a real hidden math control failure through the repository CLI."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
CHECK = ROOT / "scripts/check_wikitext_controls.py"
BASE = "33f88c33c81529f9b14faff006c8f4718b40d381"
BROKEN = "b134225f091a0a942e6e05c8277abf6a3b249958"
FIXED = "9158ff84641e9d931bde3f738f0b2ce5c7f1aa8f"
HEAD = "09010851d8287b9b1e3151e3f13492b2faa5d7db"
ARTICLE = "Main/Repeated game/Technical.mediawiki"


def git(root, *args):
    return subprocess.check_output(["git", "-C", str(root), *args])


def replay(root, *refs):
    result = subprocess.run([sys.executable, str(CHECK), "--root", str(root), *refs],
                            capture_output=True, text=True)
    return result.returncode, json.loads(result.stdout)


class ReleaseMath(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        for ref in (BASE, BROKEN, FIXED, HEAD):
            if subprocess.run(["git", "-C", str(ROOT), "cat-file", "-e", ref], capture_output=True).returncode:
                raise unittest.SkipTest(f"pinned history unavailable: {ref}")

    def test_actual_sha_range_fails_then_passes(self):
        rc, bad = replay(ROOT, BASE, BROKEN)
        self.assertEqual((rc, bad["scan"], bad["changed_wikitext_files"]), (1, "git-commit", 225))
        self.assertEqual(bad["findings"], [
            {"path": ARTICLE, "line": 9, "column": col, "character": "U+0008"}
            for col in (99, 185)
        ])
        for first, last, total in ((BROKEN, FIXED, 14), (BASE, HEAD, 285)):
            with self.subTest(last=last):
                rc, clean = replay(ROOT, first, last)
                self.assertEqual((rc, clean["head"], clean["changed_wikitext_files"]), (0, last, total))
                self.assertEqual(clean["findings"], [])

    def test_index_result_is_not_worktree_result(self):
        broken, fixed = [git(ROOT, "show", f"{ref}:{ARTICLE}") for ref in (BROKEN, FIXED)]
        self.assertEqual(broken.count(b"\x08"), 2)
        self.assertEqual(fixed.count(b"\\beta"), 2)
        with tempfile.TemporaryDirectory() as tmp:
            scratch = Path(tmp)
            git(scratch, "init", "--quiet")
            path = scratch / ARTICLE
            path.parent.mkdir(parents=True)
            path.write_bytes(broken)
            git(scratch, "add", "--", ARTICLE)
            path.write_bytes(fixed)  # An unstaged fix must not mark the staged bytes clean.
            rc, report = replay(scratch)
            self.assertEqual((rc, report["scan"], len(report["findings"])), (1, "index", 2))
            git(scratch, "add", "--", ARTICLE)
            rc, report = replay(scratch)
            self.assertEqual((rc, report["scan"], report["changed_wikitext_files"], report["findings"]),
                             (0, "index", 1, []))


if __name__ == "__main__":
    unittest.main()
