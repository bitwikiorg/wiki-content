"""Regression checks for the static, source-preserving GitHub Pages projection."""
import html
import re
import unittest
from build import (
    ROOT,
    build_graph,
    parse_page,
    stable_id,
    expand_static_transclusions,
    extract_section,
    inline_markup,
    render_preview,
    search_body,
    validate_identity,
)


class StagingProjectionTests(unittest.TestCase):
    def test_runtime_template_dependencies_ignore_params_and_magic_words(self):
        parsed = parse_page(
            "{{DISPLAYTITLE:Example}} {{DEFAULTSORT:Example}} {{PAGENAME}} "
            "{{Outer|{{{title|{{Fallback}}}}}}} {{#if:{{{known}}}|{{Inner}} }}",
            set(),
        )
        self.assertEqual(parsed["templates"], ["Template:Fallback", "Template:Inner", "Template:Outer"])

    def test_graph_distinguishes_builtin_properties_from_missing_sources(self):
        title = "Property:Example"
        parsed = parse_page(
            "[[Has type::Text]] [[Imported from::foaf:name]] "
            "[[Property description::Example]] [[Custom undeclared::X]]",
            set(),
        )
        self.assertIn("Property:Has type", parsed["properties"])
        graph = build_graph([
            {"id": "example", "title": title, "namespace": "Property", "parsed": parsed}
        ], set())
        self.assertEqual(
            [(edge["target_title"], edge["resolved"]) for edge in graph["edges"]],
            [("Property:Custom undeclared", False)],
        )

    def test_queries_are_not_assertions_and_preserve_nested_dependencies(self):
        parsed = parse_page(
            "[[Related to::Current source]] "
            "{{#ask: [[Related to::Subject]] [[Domain::Physics]] "
            "|?Domain |default={{Missing result|{{{1|Text}}}}} }} "
            "{{#show:Article|?Domain|default=[[Related to::Not an assertion]]}} "
            "{{#compound_query: [[Related to::Other]] ; ?Domain }} "
            "[[Related to::Following assertion]]",
            {"Related to"},
        )
        self.assertEqual(parsed["templates"], ["Template:Missing result"])
        self.assertEqual(parsed["properties"], ["Property:Domain", "Property:Related to"])
        self.assertEqual(
            [item["target"] for item in parsed["semantic"]],
            ["Current source", "Following assertion"],
        )

    def test_unbalanced_query_does_not_hide_following_source(self):
        parsed = parse_page(
            "{{#ask: [[Related to::Ambiguous in invalid markup]]\n"
            "[[Related to::Preserve during lint]]",
            {"Related to"},
        )
        self.assertIn("Preserve during lint", [item["target"] for item in parsed["semantic"]])

    def test_static_preview_uses_internal_anchors_for_labeled_page_relationships(self):
        source = (
            "[[Related to::Machine learning|Learning tools]] "
            "[[Domain::Machine learning|Label stays text]] "
            "[[Related to::Unknown title|Unresolved stays text]] "
            "[[Related to::Machine learning]]"
        )
        rendered = render_preview(
            source, "wikitext", frozenset({"Related to"}), frozenset({"Machine learning"})
        )
        self.assertIn(f'<a href="#/page/{stable_id("Machine learning")}">Learning tools</a>', rendered)
        self.assertEqual(rendered.count("<a "), 1)
        self.assertIn("Label stays text", rendered)
        self.assertIn("Unresolved stays text", rendered)

    def test_multidomain_values_are_validated_individually(self):
        schema = {"entity_types": ["Concept"], "domains": ["Biology", "Computer science"], "epistemic_statuses": ["Established"]}
        correct = {"entity_type": "Concept", "domain": "Biology, Computer science", "status": "Established", "provenance": "Test"}
        self.assertEqual(validate_identity(correct, schema), [])
        wrong = {**correct, "domain": "Biology, Imaginary domain"}
        issues = validate_identity(wrong, schema)
        self.assertEqual(len(issues), 1)
        self.assertEqual(issues[0]["value"], "Imaginary domain")
        self.assertEqual(issues[0]["severity"], "warning")

    def test_projection_matches_lua_optionality_and_severity(self):
        schema = {"entity_types": ["Concept"], "domains": ["Biology"], "epistemic_statuses": ["Supported"]}
        self.assertEqual(validate_identity({"title": "Example", "status": "  "}, schema), [])
        issues = validate_identity(
            {"entity_type": "Species", "domain": " Biology, Literature ", "status": "Verified"}, schema,
        )
        self.assertEqual(
            [(issue["field"], issue["severity"], issue["value"]) for issue in issues],
            [("entity_type", "warning", "Species"), ("domain", "warning", "Literature"),
             ("status", "error", "Verified")],
        )

    def test_read_preview_hides_metadata_and_renders_references(self):
        content = """{{Source status|status=test}}
{{Knowledge object
 |title=Example
 |entity_type=Concept
 |domain=Biology
 |status=Established
 |provenance=Test
}}
{{Reading depth|base=Example|current=Core}}
= Example =
== Overview ==
A '''bit''' <sub>2</sub> with [[Information theory]]<ref name="source">[https://doi.org/10.1002/j.1538-7305.1948.tb01338.x Shannon (1948)]</ref>.
== References ==
<references />
"""
        preview = render_preview(content, "wikitext")
        self.assertNotIn("{{Source status", preview)
        self.assertNotIn("{{Knowledge object", preview)
        self.assertNotIn("{{Reading depth", preview)
        self.assertIn("<strong>bit</strong>", preview)
        self.assertIn("<sub>2</sub>", preview)
        self.assertIn('class="citation"', preview)
        self.assertIn('class="references"', preview)
        self.assertIn("Shannon", preview)
        self.assertIn('id="section-2"', preview)

    def test_reference_reuse(self):
        source = 'Test<ref name="a">[https://example.com An example]</ref>. Again<ref name="a" />. <references />'
        html = render_preview(source, "wikitext")
        self.assertEqual(html.count('aria-label="Reference 1"'), 2)
        self.assertEqual(html.count('id="reference-1"'), 1)

    def test_transclusion_uses_source_and_skips_literal_examples(self):
        lookup = {"Book Matter/Example": "== Mechanism ==\nFactual source passage.\n== Applications ==\nAn application."}
        source = "{{:Book Matter/Example}}\n<pre>\n{{:Book Matter/Example}}\n</pre>"
        rendered = expand_static_transclusions(source, "Host", lookup)
        self.assertIn("Static preview transcluded from", rendered)
        self.assertEqual(rendered.count("Factual source passage."), 1)
        self.assertIn("<pre>\n{{:Book Matter/Example}}\n</pre>", rendered)
        selected = expand_static_transclusions("{{#lsth:Book Matter/Example|Mechanism}}", "Host", lookup)
        self.assertIn("Factual source passage.", selected)
        self.assertNotIn("An application.", selected)

    def test_transclusion_cycle_is_bounded(self):
        lookup = {"A": "{{:B}}", "B": "{{:A}}"}
        rendered = expand_static_transclusions("{{:A}}", "Host", lookup)
        self.assertIn("Preview cannot resolve transclusion", rendered)

    def test_search_indexes_body_not_only_title(self):
        content = "= Article =\nAn unusual but important biochemical oscillation."
        self.assertIn("biochemical oscillation", search_body(content))

    def test_search_retains_prose_between_named_reference_reuse_and_new_definition(self):
        source = (ROOT / "Main/Markov chain.mediawiki").read_text(encoding="utf-8")
        self.assertIn("a stopped machine restarts differently", search_body(source))

    def test_search_excludes_bibliography_without_eating_surrounding_prose(self):
        source = (
            'First.<ref name="a">Original citation text</ref>\n'
            'Reuse.<ref name="a" />\n'
            '== Next section ==\nHere is the explanation.\n'
            'More.<ref>New citation text</ref>\n'
            'End.<references />'
        )
        result = search_body(source)
        self.assertIn("Here is the explanation", result)
        self.assertIn("End.", result)
        self.assertNotIn("citation text", result)

    def test_read_preview_preserves_real_documented_nowiki_examples(self):
        relations = (ROOT / "BITwiki/Relationships.mediawiki").read_text(encoding="utf-8")
        rendered = render_preview(relations, "wikitext")
        self.assertIn("<code>[[Implements::Example protocol]]</code>", rendered)
        self.assertNotIn("&lt;nowiki&gt;", rendered)
        transclusion = (ROOT / "BITwiki/Transclusion.mediawiki").read_text(encoding="utf-8")
        rendered = render_preview(transclusion, "wikitext")
        self.assertIn("<code>{{#lsth:Example page|Section heading}}</code>", rendered)
        self.assertIn("<code>{{:Example page}}</code>", rendered)

    def test_literal_examples_are_not_parsed_as_references_templates_or_links(self):
        source = ('<!-- <nowiki>hidden text</nowiki> -->'
                  '<nowiki><ref>Example</ref> {{Reading depth|base=Example}} '
                  '[[Example article]] <em>example</em> <!-- literal comment --></nowiki>')
        rendered = render_preview(source, "wikitext")
        self.assertIn("&lt;ref&gt;Example&lt;/ref&gt;", rendered)
        self.assertIn("{{Reading depth|base=Example}}", rendered)
        self.assertIn("[[Example article]]", rendered)
        self.assertIn("&lt;em&gt;example&lt;/em&gt;", rendered)
        self.assertIn("&lt;!-- literal comment --&gt;", rendered)
        self.assertNotIn("hidden text", rendered)
        self.assertNotIn('class="citation"', rendered)
        self.assertNotIn("<a ", rendered)

    def test_knowledge_graph_worked_queries_remain_copyable_text(self):
        source = (ROOT / "Main/Knowledge graph/Technical.mediawiki").read_text(encoding="utf-8")
        expected = re.findall(r'<syntaxhighlight lang="(?:turtle|sparql|cypher)">\n(.*?)\n</syntaxhighlight>',
                              source, re.DOTALL)
        self.assertEqual(len(expected), 3)
        rendered = render_preview(source, "wikitext")
        for code in expected:
            self.assertIn(f'<pre class="source-code"><code>{html.escape(code)}</code></pre>', rendered)
        self.assertNotIn("&lt;syntaxhighlight", rendered)

    def test_source_code_examples_do_not_execute_wikitext(self):
        source = ('<source lang="text">\n{{#ask: [[Example]]}}\n<ref>Example</ref>\n'
                  '@@CITE1@@\n</source>\nProse<ref>Real citation</ref>')
        rendered = render_preview(source, "wikitext")
        self.assertIn('{{#ask: [[Example]]}}\n&lt;ref&gt;Example&lt;/ref&gt;', rendered)
        self.assertNotIn('wikitext-query-note', rendered)
        self.assertEqual(rendered.count('class="citation"'), 1)
        self.assertIn("@@CITE1@@</code></pre>", rendered)

    def test_untrusted_source_is_escaped(self):
        rendered = inline_markup('<img src=x onerror=alert(1)>')
        self.assertNotIn("<img", rendered)
        self.assertIn("&lt;img", rendered)


if __name__ == "__main__":
    unittest.main()
