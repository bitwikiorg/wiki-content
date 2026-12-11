#!/usr/bin/env python3
"""Read-only regression tests for permissive metadata and reusable content.

Runs without MediaWiki or network access. Parser previews and schema checks are
not substitutes for observed live Semantic MediaWiki behavior.
"""

from __future__ import annotations

import contextlib
import io
import json
import re
import math
import os
from pathlib import Path
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "staging" / "compiler"))

import validate_v2 as validator  # noqa: E402
import build as staging  # noqa: E402


def write(root: Path, name: str, content: str) -> None:
    target = root / name
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")


def fixture_repository(root: Path, extra: str, *, include_category: bool = True) -> None:
    # Supply exactly the fixed baseline dependencies required by the current
    # validator, so the test isolates new-content rather than corpus bootstrap.
    for domain in validator.ALLOWED_DOMAINS:
        write(root, "Category/" + domain + ".mediawiki", "Domain category.")
        write(root, "Portal/" + domain + ".mediawiki", "= " + domain + " =\n[[Category:" + domain + "]]")
    write(root, "Category/Domain exemplars.mediawiki", "Domain exemplar index.")
    write(root, "Template/Knowledge object.mediawiki", "<includeonly></includeonly>")
    write(
        root, "Main/Baseline exemplar.mediawiki",
        "{{Knowledge object\n |entity_type=Concept\n |domain="
        + ", ".join(sorted(validator.ALLOWED_DOMAINS))
        + "\n |status=Established\n |provenance=Fixture\n}}\n"
        + "[[Category:Domain exemplars]]",
    )
    write(
        root, "Main/New subject.mediawiki",
        "{{Knowledge object\n |entity_type=Species\n |domain=History\n"
        + extra + "\n}}\n= A new legitimate subject =\n"
        + ("[[Category:Arts]]" if include_category else ""),
    )


def run_validator(root: Path) -> tuple[int, dict]:
    old = Path.cwd()
    try:
        os.chdir(root)
        with contextlib.redirect_stdout(io.StringIO()):
            try:
                validator.main()
            except SystemExit as exc:
                exit_code = int(exc.code)
            else:
                exit_code = 0
        report = json.loads((root / "v2-validation.json").read_text(encoding="utf-8"))
        return exit_code, report
    finally:
        os.chdir(old)


class SourceContractTests(unittest.TestCase):
    def test_legacy_source_metadata_is_not_public_notice(self):
        source = (ROOT / "Template" / "Source status.mediawiki").read_text(encoding="utf-8")
        include = source.split("</includeonly>", 1)[0]
        self.assertEqual(include.strip(), "<includeonly>")
        self.assertNotIn("mw-message-box", include)
        self.assertIn("provenance", source)

    def test_optional_metadata_and_unregistered_values_do_not_block(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            fixture_repository(root, " |status=\n |provenance=", include_category=True)
            exit_code, report = run_validator(root)
        self.assertEqual(exit_code, 0)
        self.assertTrue(report["valid"])
        self.assertEqual(report["knowledge_object_required_fields_missing"], [])
        self.assertTrue(report["unregistered_entity_type_values"])
        self.assertTrue(report["unregistered_domain_values"])
        self.assertIn("Arts", report["missing_category_pages"])

    def test_unclassified_page_is_not_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            fixture_repository(root, " |status=\n |provenance=", include_category=False)
            exit_code, report = run_validator(root)
        self.assertEqual(exit_code, 0)
        self.assertTrue(report["valid"])
        self.assertTrue(any("New subject" in p for p in report["uncategorized_content_or_navigation_pages"]))

    def test_explicit_invalid_epistemic_status_still_fails(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            fixture_repository(root, " |status=Verified\n |provenance=Fixture")
            exit_code, report = run_validator(root)
        self.assertEqual(exit_code, 1)
        self.assertFalse(report["valid"])
        self.assertTrue(report["invalid_epistemic_status_values"])

    def test_template_delegates_multi_domain_and_status_emission(self):
        source = (ROOT / "Template" / "Knowledge object.mediawiki").read_text(encoding="utf-8")
        self.assertIn("{{#invoke:Structure|renderDomains|domain={{{domain}}}}}", source)
        self.assertIn("{{#invoke:Structure|renderStatus|status={{{status}}}}}", source)
        self.assertNotIn("[[Domain::{{{domain}}}]]", source)

    def test_book_matter_reuse_using_three_real_source_sections(self):
        originals = {
            "Pilot/Boundary": ("System boundary", "Overview"),
            "Pilot/Causal explanation": ("Causality", "Overview"),
            "Pilot/Hypothesis": ("Hypothesis", "Overview"),
        }
        lookup: dict[str, str] = {}
        for name, (article, section) in originals.items():
            source = (ROOT / "Main" / (article + ".mediawiki")).read_text(encoding="utf-8")
            fragment = staging.extract_section(source, section)
            self.assertIsNotNone(fragment)
            self.assertTrue(len(fragment) > 60)
            lookup[name] = fragment

        two_hosts = {
            "Pilot/Systems reading": "= Systems reading =\n{{:Pilot/Boundary}}\n{{:Pilot/Hypothesis}}\n",
            "Pilot/Causal reading": "= Causal reading =\n{{:Pilot/Boundary}}\n{{:Pilot/Causal explanation}}\n",
        }
        before = {
            title: staging.expand_static_transclusions(source, title, lookup)
            for title, source in two_hosts.items()
        }
        for result in before.values():
            self.assertIn(lookup["Pilot/Boundary"], result)
        self.assertIn(lookup["Pilot/Hypothesis"], before["Pilot/Systems reading"])
        self.assertNotIn(lookup["Pilot/Hypothesis"], before["Pilot/Causal reading"])

        lookup["Pilot/Boundary"] += "\n''Updated canonical explanation.''\n"
        after = {
            title: staging.expand_static_transclusions(source, title, lookup)
            for title, source in two_hosts.items()
        }
        for result in after.values():
            self.assertIn("Updated canonical explanation.", result)
        # These are isolated staging-only pilot hosts, not production Main pages.

    def test_measurement_traceability_is_reused_in_technical_metrology(self):
        """Expand the actual canonical paragraph in its actual article consumer."""
        def main(title):
            return (ROOT / "Main" / (title + ".mediawiki")).read_text(encoding="utf-8")

        source = main("Measurement")
        consumer = "Semiconductor metrology/Technical"
        host = main(consumer)
        section = staging.extract_section(source, "Traceability is a property of a result")
        self.assertIsNotNone(section)
        selected = re.findall(r"<onlyinclude>(.*?)</onlyinclude>", source, re.S)
        self.assertEqual(len(selected), 1)
        paragraph = selected[0]
        self.assertIn(paragraph, section)
        self.assertIn("A traceable result can still be too uncertain", section)
        self.assertIn("The measurand, procedure, reference chain and conditions", paragraph)
        self.assertNotRegex(paragraph, r"\[\[[^\]\n]+::|\[\[Category:|\{\{")
        parsed_host = staging.parse_page(host, set())
        self.assertIn("Measurement", parsed_host["transclusions"])
        self.assertNotIn("Measurement", staging.parse_page(main("Semiconductor metrology"), set())["transclusions"])

        def render(value):
            return staging.expand_static_transclusions(host, consumer, {"Measurement": value})

        expanded = render(source)
        self.assertEqual(expanded.count(paragraph), 1)
        self.assertIn("For a reported pitch or linewidth", expanded)
        self.assertNotIn("balance may be calibrated", expanded)
        self.assertNotIn("Preview cannot resolve transclusion", expanded)
        self.assertEqual(len(re.findall(r"<references\s*/>", expanded, re.I)), 1)
        for name in ("trace-vim", "trace-nist"):
            tag = f'<ref name="{name}">'
            self.assertEqual(expanded.count(tag), 1)
            self.assertLess(expanded.index(tag), expanded.index("<references"))
        original_parse = staging.parse_page(host, set())
        expanded_parse = staging.parse_page(expanded, set())
        for field in ("identity", "semantic", "categories"):
            self.assertEqual(original_parse[field], expanded_parse[field])

        # A canonical wording change enters the consumer without a second copy.
        edited = source.replace("reference chain and conditions", "revised chain and conditions", 1)
        self.assertNotEqual(source, edited)
        self.assertIn("revised chain and conditions", render(edited))
        # The consumer's own included introduction does not pass on the paragraph.
        extracted = staging.expand_static_transclusions(
            "{{:Semiconductor metrology/Technical}}",
            "Probe",
            {consumer: host, "Measurement": source},
        )
        self.assertNotIn(paragraph, extracted)
        self.assertIn("quantitative characterization of wafer materials", extracted)

    def test_composition_cycles_are_reported_not_infinitely_expanded(self):
        lookup = {"Pilot/A": "{{:Pilot/B}}", "Pilot/B": "{{:Pilot/A}}"}
        result = staging.expand_static_transclusions("{{:Pilot/A}}", "Pilot/Host", lookup)
        self.assertIn("Preview cannot resolve transclusion", result)

    def test_embedded_metadata_requires_host_semantics_review(self):
        lookup = {"Pilot/Unqualified identity": "[[Entity type::Concept]]"}
        result = staging.expand_static_transclusions(
            "{{:Pilot/Unqualified identity}}", "Pilot/Unrelated host", lookup
        )
        self.assertIn("[[Entity type::Concept]]", result)
        # Static preview is deliberately not treated as an SMW parsing oracle.


    def test_semiconductor_two_localizations_and_canonical_identity(self):
        """Canonical Main owns identity; exactly Simple and Technical own prose.

        Static projection verifies onlyinclude behavior, not live SMW or rendering.
        """
        root = (ROOT / "Main/Semiconductor.mediawiki").read_text(encoding="utf-8")
        simple = (ROOT / "Main/Semiconductor/Simple.mediawiki").read_text(encoding="utf-8")
        technical = (ROOT / "Main/Semiconductor/Technical.mediawiki").read_text(encoding="utf-8")

        self.assertEqual(root.count("{{Knowledge object"), 1)
        self.assertIn("{{:Semiconductor/Simple}}", root)
        self.assertIn("[[Semiconductor/Technical|Technical", root)
        self.assertIn("{{#ask:", root)
        self.assertIn("[[Related to::Electric current]]", root)
        self.assertIn("[[Related to::Computer architecture]]", root)
        self.assertIn("[[Related to::Energy conversion]]", root)
        self.assertNotIn("{{Reading depth|base=Semiconductor|current=Core}}", root)
        self.assertNotIn("== What the name refers to ==", root)
        for derivative in (simple, technical):
            self.assertNotIn("{{Knowledge object", derivative)
            self.assertNotIn("[[Related to::", derivative)
            self.assertNotIn("[[Depends on::", derivative)
            self.assertNotIn("[[Part of::", derivative)
            self.assertIn("<references/>", derivative)
        self.assertEqual(simple.count("<onlyinclude>"), 1)
        self.assertEqual(simple.count("</onlyinclude>"), 1)
        self.assertIn("== From silicon to computers ==", simple.split("<onlyinclude>", 1)[1].split("</onlyinclude>", 1)[0])
        self.assertIn("'''Simple''' · [[Semiconductor/Technical|Technical]]", simple)
        self.assertIn("[[Semiconductor/Simple|Simple]] · '''Technical'''", technical)
        self.assertNotIn("{{Reading depth|", simple)
        self.assertNotIn("{{Reading depth|", technical)
        self.assertIn("== Terminology across material, device, circuit, and system ==", technical)

        def preview(variant: str) -> str:
            return staging.expand_static_transclusions(
                root, "Semiconductor", {"Semiconductor/Simple": variant}
            )

        rendered = preview(simple)
        self.assertIn("A '''semiconductor''' is a material", rendered)
        self.assertIn("== How does it work? ==", rendered)
        self.assertNotIn("= Semiconductor — Simple =", rendered)
        self.assertNotIn("current=Simple", rendered)
        changed = simple.replace(
            "A '''semiconductor''' is a material",
            "A '''semiconductor''' is a revised material", 1
        )
        self.assertNotEqual(changed, simple)
        self.assertIn("is a revised material", preview(changed))
        self.assertNotIn("is a revised material", rendered)

        # Technical depth must be independent, quantitatively supported, not filler.
        self.assertNotIn("{{:Semiconductor/Simple}}", technical)
        self.assertNotIn("<pre>", technical)
        math_open = re.findall(r"<math(?:\s+[^>]*)?>", technical)
        self.assertGreaterEqual(len(math_open), 60)
        self.assertEqual(len(math_open), technical.count("</math>"))
        for marker in (
            r"f(E)=\frac{1}{1+", r"np=n_i^2", r"\mathbf J_n",
            r"\mathbf J_p", r"V_{\mathrm{bi}}", r"I_D\simeq",
            r"U_{\mathrm{SRH}}", r"\operatorname{Tr}",
        ):
            self.assertIn(marker, technical)
        self.assertGreaterEqual(technical.count("<ref name="), 25)
        self.assertIn("{{#invoke:Semiconductor|idealJunction|Na=1e16|Nd=1e16|ni=1e10|T=300}}", technical)
        lua = (ROOT / "Module/Semiconductor.lua").read_text(encoding="utf-8")
        for marker in ("function p.idealJunction", "parsePositive", "math.log(Na / ni)", "math.log(Nd / ni)"):
            self.assertIn(marker, lua)
        for forbidden in ("mw.smw", "mw.ext.cargo", "[[Related to::", "os.execute", "io.open"):
            self.assertNotIn(forbidden, lua)
        # Independently recomputed model quantities using consistent SI units.
        q = 1.602176634e-19
        kb = 1.380649e-23
        eps0 = 8.8541878128e-12
        thermal = kb * 300 / q
        vbi = thermal * math.log((1e16 / 1e10) ** 2)
        doped_m3 = 1e16 * 1e6
        eps_si = 11.7 * eps0
        width = math.sqrt((2 * eps_si / q) * (2 / doped_m3) * vbi)
        self.assertAlmostEqual(thermal, 0.025852, places=6)
        self.assertAlmostEqual(vbi, 0.7143, places=4)
        self.assertAlmostEqual(width * 1e6, 0.4298, places=4)
        self.assertAlmostEqual(eps_si / width, 2.410e-4, delta=2e-7)
        self.assertAlmostEqual(2 * vbi / width, 3.32e6, delta=10000)
        self.assertAlmostEqual((1e10 ** 2) / 1e16, 1e4, delta=1)
        for source in (root, simple, technical):
            names = re.findall(r'<ref name="([^"]+)">', source)
            self.assertEqual(len(names), len(set(names)), "Duplicate citation definitions")

    def test_main_page_links_to_existing_source_and_respects_page_roles(self):
        """The public entry point cannot depend on retired pages or internal queues."""
        page = (ROOT / "Main" / "Main Page.mediawiki").read_text(encoding="utf-8")

        self.assertEqual(page.count("{{Main page layout"), 1)
        layout = (ROOT / "Template/Main page layout.mediawiki").read_text(encoding="utf-8")
        parts = ROOT / "Template/Main page layout"
        summary = (ROOT / "staging/compiler/main-page-preview.wikitext").read_text(encoding="utf-8")
        self.assertIn('<templatestyles src="Template:Main page layout/styles.css" />', layout)
        self.assertTrue((parts / "styles.css").is_file())
        for component in ("Card", "Diagram", "Footer", "Graphic", "Stats"):
            self.assertTrue((parts / (component + ".mediawiki")).is_file())
        for heading in ("Start Exploring", "Quick Access", "Learn More", "Latest",
                        "What Makes BITwiki Different", "Featured Articles", "Ideas in Practice"):
            self.assertIn(heading, layout)
            self.assertIn(heading, summary)
        self.assertIn("[[Causality/Simple|", layout)
        self.assertIn("[[Causality/Technical|", layout)
        self.assertNotIn("[[Causality|Core", layout)

        # Check both views; neither may use an article identity or a retired route.
        page += layout + summary + (parts / "Footer.mediawiki").read_text(encoding="utf-8")
        for forbidden in (
            "[[BITwiki:Charter", "[[BITwiki:BITCORE Manifesto", "[[BITwiki:V1 public corpus inventory",
            "[[BITwiki:V1 implementation audit", "[[BITwiki:Requested knowledge",
            "[[BITwiki:Deployment prerequisites", "[[BITwiki:Computational scope",
            "{{Knowledge object", "{{Reading depth", "{{Source status",
        ):
            self.assertNotIn(forbidden, page)
        for target in re.findall(r"\|target=([^|}]+)", layout):
            page += "\n[[" + target + "]]"

        for segment in page.split("[[")[1:]:
            link = segment.split("]]", 1)[0]
            target = link.split("|", 1)[0].split("#", 1)[0].strip()
            # A leading colon links to a category without categorizing the page.
            target = target.removeprefix(":").strip()
            if target.startswith("Special:"):
                continue
            namespace, sep, local = target.partition(":")
            if not sep:
                source_path = ROOT / "Main" / (target + ".mediawiki")
            else:
                self.assertIn(
                    namespace,
                    ("BITwiki", "Portal", "Category", "Template", "Property", "Help"),
                    msg=f"Unexpected entry-point namespace: {target}",
                )
                source_path = ROOT / namespace / (local + ".mediawiki")
            self.assertTrue(
                source_path.is_file(),
                msg=f"Main Page contains an unresolved source link: {target}",
            )


if __name__ == "__main__":
    unittest.main(verbosity=2)
