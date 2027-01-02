"""Offline real-subject provenance contract; run with Python unittest + texlua.
This runs the checked-out Lua modules, not the MediaWiki/SMW/Cargo stack.
"""
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from audit_subject_provenance import findings

ROOT = Path(__file__).resolve().parents[1]
LUA = shutil.which("texlua") or shutil.which("lua")
EDIT = "BITwiki PR #166; https://github.com/bitwikiorg/wiki-content/pull/166"
SUBJECTS = {
    "Validation set": ("Cawley and Talbot (2010)", "Varma and Simon (2006)"),
    "Feedback": ("Wiener", "Åström and Murray"),
    "Process capability index": ("Kane", "NIST/SEMATECH"),
}

BOOT = """
mw = {
    text = { nowiki = tostring },
    loadData = function(name)
        assert(name == "Module:BITwiki/Data/Schema")
        return dofile("Module/BITwiki/Data/Schema.lua")
    end,
}
package.preload["Module:BITwiki/Core"] = function()
    return dofile("Module/BITwiki/Core.lua")
end
package.preload["Module:BITwiki/Compiler"] = function()
    return dofile("Module/BITwiki/Compiler.lua")
end
local Compiler = require("Module:BITwiki/Compiler")
local Structure = dofile("Module/Structure.lua")
"""


def literal(value):
    # Quote the checked-out article text as data, never as executable Lua source.
    return '"' + "".join(f"\\{b:03d}" for b in value.encode("utf-8")) + '"'


def frame_literal(fields):
    return "{" + ",".join(
        f"[{literal(key)}]={literal(value)}" for key, value in fields.items()
    ) + "}"


class SubjectProvenanceLuaTest(unittest.TestCase):
    def test_template_distinguishes_validation_from_property_emission(self):
        template = (ROOT / "Template/Knowledge object.mediawiki").read_text(encoding="utf-8")
        validation = re.search(r"\{\{#invoke:Structure\|validateKnowledgeObject\b.*?\n\}\}", template, re.S)
        self.assertIsNotNone(validation)
        self.assertIn("|provenance={{{provenance|}}}", validation[0])
        self.assertIn("{{#if:{{{provenance|}}}|[[Provenance::{{{provenance}}}]]|''Not specified''}}", template)

    @unittest.skipUnless(LUA, "texlua or lua is required for the offline compiler test")
    def test_real_subjects_and_misplaced_edit_pointer(self):
        for name, source_anchors in SUBJECTS.items():
            with self.subTest(subject=name):
                source = (ROOT / "Main" / f"{name}.mediawiki").read_text(encoding="utf-8")
                # Intentionally limited to these three literal, flat infobox fixtures.
                templates = re.findall(r"\{\{Knowledge object\n([^{}]+)\}\}", source)
                self.assertEqual(len(templates), 1)
                pairs = re.findall(r"^\s*\|([a-z_]+)\s*=([^\n]*)", templates[0], re.M)
                args = dict(pairs)
                self.assertEqual(len(args), len(pairs))
                value = args["provenance"].strip()
                for anchor in source_anchors:
                    self.assertIn(anchor, value)
                self.assertIn("<ref", source)
                self.assertFalse(list(findings(source)))
                wrong_line = " |provenance=" + EDIT
                misplaced = source.replace(" |provenance=" + args["provenance"], wrong_line, 1)
                self.assertNotEqual(source, misplaced)
                self.assertEqual([f["reason"] for f in findings(misplaced)],
                                 ["wiki_repository_edit_reference"])

                program = BOOT + f"""
local args = {frame_literal(args)}
local expected = {literal(value)}
local misplaced = {literal(EDIT)}
assert(Compiler.compileKnowledgeObject(args).record.provenance == expected, "source text lost")
args.edit_history = misplaced
assert(Compiler.compileKnowledgeObject(args).record.provenance == expected, "edit history overrode provenance")
args.provenance = nil
assert(Compiler.compileKnowledgeObject(args).record.provenance == "", "edit history substituted for omission")
args.provenance = misplaced
local result = Compiler.compileKnowledgeObject(args)
assert(result.ok and result.record.provenance == misplaced, "current contract is permissive text, not a source verifier")
assert(not string.find(Structure.validateKnowledgeObject({{args=args}}), "validation-error", 1, true),
       "no public validation error is generated for a misplaced edit pointer today")
"""
                with tempfile.TemporaryDirectory() as temp:
                    path = Path(temp) / "contract.lua"
                    path.write_text(program, encoding="utf-8")
                    result = subprocess.run([LUA, str(path)], cwd=ROOT,
                                            capture_output=True, text=True, timeout=15,
                                            env={**os.environ, "LC_ALL": "C"})
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
