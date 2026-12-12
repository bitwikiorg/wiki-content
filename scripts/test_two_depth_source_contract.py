"""Regressions for legacy and two-localization contracts."""
import re
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, main
from unittest.mock import patch

import audit_substrate
import validate_v2


def localized(base, role):
    other = "Technical" if role == "Simple" else "Simple"
    return f"''Reader localizations:'' '''{role}''' · [[{base}/{other}|{other}]]"


class TwoDepthSourceTests(TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.base = "Example"
        self.depth = self.root / "Main" / self.base
        self.depth.mkdir(parents=True)
        self.host = self.depth.with_suffix(".mediawiki")
        self.host.write_text("{{:Example/Simple}}\n[[Example/Technical|Technical]]")
        for role in ("Simple", "Technical"):
            self.write(role, localized(self.base, role))

    def write(self, role, text):
        (self.depth / f"{role}.mediawiki").write_text(text, encoding="utf-8")

    def derivative(self, role):
        p = self.depth / f"{role}.mediawiki"
        return validate_v2.is_reading_depth_derivative(
            p.relative_to(self.root), p.read_text(encoding="utf-8"), root=self.root
        )

    def directory(self):
        with patch.object(audit_substrate, "ROOT", self.root):
            return audit_substrate.is_reading_depth_directory(self.depth)

    def test_new_reciprocal_navigation(self):
        self.assertTrue(self.derivative("Simple"))
        self.assertTrue(self.derivative("Technical"))
        self.assertTrue(self.directory())

    def test_existing_standalone_link_style(self):
        self.write("Simple", "[[Example/Technical|Read the technical explanation]]")
        self.write("Technical", "[[Example/Simple|Simple explanation]]")
        self.assertTrue(self.directory())

    def test_existing_pair_style(self):
        line = "'''Reading depth:''' [[Example/Simple|Simple]] · [[Example/Technical|Technical]]"
        self.write("Simple", line)
        self.write("Technical", line)
        self.assertTrue(self.directory())

    def test_legacy_remains_compatible(self):
        for role in ("Simple", "Technical"):
            self.write(role, f"{{{{Reading depth|base=Example|current={role}}}}}")
        self.assertTrue(self.directory())

    def test_selector_base_only_matches_runtime_contract(self):
        for role in ("Simple", "Technical"):
            self.write(role, "{{Reading depth|base=Example}}")
            self.assertTrue(self.derivative(role))
        self.assertTrue(self.directory())

    def test_selector_ignores_legacy_current_and_missing_presentation(self):
        self.write("Simple", "{{Reading depth|base=Example|current=Core}}")
        (self.depth / "Technical.mediawiki").unlink()
        self.assertTrue(self.derivative("Simple"))
        self.assertTrue(self.directory())

    def test_legacy_wrong_base_rejected(self):
        self.write("Simple", "{{Reading depth|base=Other|current=Simple}}")
        self.assertFalse(self.derivative("Simple"))
        self.assertFalse(self.directory())

    def test_unrelated_link_rejected(self):
        self.write("Technical", localized("Other", "Technical"))
        self.assertFalse(self.derivative("Simple"))
        self.assertFalse(self.directory())

    def test_commented_navigation_rejected(self):
        self.write("Technical", "<!--" + localized("Example", "Technical") + "-->")
        self.assertFalse(self.derivative("Simple"))
        self.assertFalse(self.directory())

    def test_scattered_prose_fragments_rejected(self):
        self.write("Simple", "''Reader localizations:''\n'''Simple'''\nSome prose [[Example/Technical|Technical]] follows.")
        self.assertFalse(self.derivative("Simple"))
        self.assertFalse(self.directory())

    def test_unrelated_additional_localization_rejected(self):
        self.write("Technical", localized("Example", "Technical") + " · [[Other/Simple|Simple]]")
        self.assertFalse(self.directory())

    def test_missing_host_rejected(self):
        self.host.unlink()
        self.assertFalse(self.derivative("Simple"))
        self.assertFalse(self.directory())

    def test_missing_sibling_rejected(self):
        (self.depth / "Technical.mediawiki").unlink()
        self.assertFalse(self.derivative("Simple"))
        self.assertFalse(self.directory())

    def test_wrong_host_transclusion_rejected(self):
        self.host.write_text("{{:Other/Simple}}\n[[Example/Technical|Technical]]")
        self.assertFalse(self.directory())

    def test_missing_host_technical_link_rejected(self):
        self.host.write_text("{{:Example/Simple}}")
        self.assertFalse(self.directory())

    def test_hybrid_directory_rejected(self):
        self.write("Simple", "{{Reading depth|base=Example|current=Simple}}")
        self.assertFalse(self.directory())

class SharedSelectorTests(TestCase):
    """Evaluate this template's small expression subset, not MediaWiki rendering."""

    src = (Path(__file__).resolve().parents[1] / "Template" / "Reading depth.mediawiki").read_text(encoding="utf-8").split("<includeonly>", 1)[1].split("</includeonly>", 1)[0]

    def render(self, title, available, current="Core", base="Example"):

        def normalize(value):
            value = value.replace("_", " ").strip()
            return value[:1].upper() + value[1:]

        def evaluate(source):
            out, pos = [], 0
            while pos < len(source):
                if not source.startswith("{{", pos):
                    out.append(source[pos])
                    pos += 1
                    continue
                # Collect one expression, respecting nesting and link-label pipes.
                start = pos
                end = []
                while pos < len(source):
                    if source.startswith("{{{", pos):
                        end.append("}}}")
                        pos += 3
                    elif source.startswith("{{", pos):
                        end.append("}}")
                        pos += 2
                    elif source.startswith("[[", pos):
                        end.append("]]")
                        pos += 2
                    elif end and source.startswith(end[-1], pos):
                        closer = end.pop()
                        pos += len(closer)
                        if not end:
                            break
                    else:
                        pos += 1
                self.assertFalse(end, source[start:])
                block = source[start:pos]
                if block.startswith("{{{"):
                    key, _, default = block[3:-3].partition("|")
                    out.append({"base": base, "current": current}.get(key, default))
                    continue
                inner = block[2:-2]
                # Split only the outer expression's pipes.
                chunks, stack, offset, last = [], [], 0, 0
                while offset < len(inner):
                    if inner.startswith("{{{", offset):
                        stack.append("}}}")
                        offset += 3
                    elif inner.startswith("{{", offset):
                        stack.append("}}")
                        offset += 2
                    elif inner.startswith("[[", offset):
                        stack.append("]]")
                        offset += 2
                    elif stack and inner.startswith(stack[-1], offset):
                        offset += len(stack.pop())
                    elif inner[offset] == "|" and not stack:
                        chunks.append(inner[last:offset])
                        offset += 1
                        last = offset
                    else:
                        offset += 1
                chunks.append(inner[last:])
                verb, _, first = chunks[0].partition(":")
                verb = verb.strip()
                if verb == "FULLPAGENAME":
                    out.append(normalize(evaluate(first)) if first else title)
                    continue
                value = evaluate(first).strip()
                if verb == "#if":
                    selected = 1 if value else 2
                elif verb == "#ifexist":
                    selected = 1 if normalize(value) in available else 2
                elif verb == "#ifeq":
                    selected = 2 if value == evaluate(chunks[1]).strip() else 3
                else:
                    self.fail(f"unexpected selector expression: {verb}")
                out.append(evaluate(chunks[selected]) if selected < len(chunks) else "")
            return "".join(out)

        rendered = evaluate(self.src)
        self.assertNotIn("Core", rendered)
        links = dict(re.findall(r"\[\[([^|\]]+)\|([^\]]+)\]\]", rendered))
        for target in links:
            self.assertIn(normalize(target), available)
            self.assertNotEqual(normalize(target), title)
        return links, rendered

    def test_legacy_core_on_canonical_page(self):
        links, _ = self.render("Example", {"Example", "Example/Simple", "Example/Technical"})
        self.assertEqual(links, {"Example/Simple": "Simple", "Example/Technical": "Technical"})

    def test_simple_and_technical_on_actual_displayed_page(self):
        for current, other in [("Simple", "Technical"), ("Technical", "Simple")]:
            links, html = self.render(f"Example/{current}", {"Example", "Example/Simple", "Example/Technical"}, current=other)
            self.assertEqual(links, {"Example": "Canonical article", f"Example/{other}": other})
            self.assertIn(f'aria-current="page">{current}', html)

    def test_missing_presentation_and_canonical_fallback(self):
        links, _ = self.render("Example/Simple", {"Example", "Example/Simple"}, current="Simple")
        self.assertEqual(links, {"Example": "Canonical article"})
        links, _ = self.render("Example", {"Example", "Example/Technical"})
        self.assertEqual(links, {"Example/Technical": "Technical"})

    def test_missing_all_alternatives_and_blank_base(self):
        self.assertEqual(self.render("Example", {"Example"})[0], {})
        self.assertEqual(self.render("Example", {"Example", "Example/Simple"}, base=""), ({}, ""))

    def test_base_normalization_for_current_page(self):
        links, _ = self.render("Two words/Simple", {"Two words", "Two words/Simple"}, base="Two_words")
        self.assertEqual(links, {"Two_words": "Canonical article"})


if __name__ == "__main__":
    main()
