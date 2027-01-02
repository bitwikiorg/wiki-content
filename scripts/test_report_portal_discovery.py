import unittest

from report_portal_discovery import report


class PortalDiscoveryTest(unittest.TestCase):
    def fixture(self, items, subjects):
        rows = [{"title": name, "surface": ns, "content_model": "wikitext",
                 "source_path": str(i)} for i, (name, ns, _) in enumerate(items)]
        return report(rows, lambda r: items[int(r["source_path"])][2], set(subjects))

    def test_portal_roles_and_template_surfaces(self):
        data = self.fixture([
            ("Portal:Test", "Portal", """[[Present#heading]] [[By Alias]] [[Missing]]
{{Fixture}} [[Special:Search/Outline|Find an outline]] [[Category:Portals]]
<!-- [[Comment]] --> <nowiki>[[Example]]</nowiki> [[help:present]]
[[:Category:Math]] {{#ask: [[Domain::Math]] }}
<includeonly>[[Portal-include-only]]</includeonly>"""),
            ("Fixture", "Main", "[[Not reachable from template title]]"),
            ("Template:Fixture", "Template", "<noinclude>[[Doc]]</noinclude><includeonly>[[Only template]] {{Fixture}}</includeonly>"),
            ("Present", "Main", "[[Category:Math]]\n|domain=Math"),
            ("By Alias", "Main", "#REDIRECT [[Present]]"),
            ("Only template", "Main", "{{Knowledge object\n|title={{Nested}}\n|domain=Math\n}}"),
            ("Help:Present", "Help", ""),
        ], {"Present", "Only template", "Fixture"})
        routes = data["portals"]["Portal:Test"]
        self.assertEqual({(x["target"], x["destination"], x["route"]) for x in routes["explicit_main_links"]},
                         {("Present","Present","direct"), ("By Alias","Present","direct"),
                          ("Only template","Only template","template-source")})
        self.assertEqual([x["target"] for x in routes["unlocated_or_ambiguous_links"]], ["Missing"])
        self.assertEqual(routes["category_candidates"], {"Math": ["Present"]})
        self.assertEqual(routes["literal_domain_candidates"], {"Math": ["Only template"]})
        self.assertEqual(routes["special_fallbacks"], ["Special:Search/Outline"])
        self.assertEqual(data["summary"]["unique_explicit_canonical_destinations"], 2)

    def test_shadow_redirect_cycle_and_noncanonical_page(self):
        data = self.fixture([
            ("Portal:Test", "Portal", "[[Shadow title]] [[A]] [[Article/Simple]]"),
            ("Shadow_title", "Main", ""),
            ("Shadow title", "Main", ""),
            ("A", "Main", "#REDIRECT [[B]]"),
            ("B", "Main", "#REDIRECT [[A]]"),
            ("Article/Simple", "Main", ""),
        ], {"Shadow title"})
        self.assertIn("Shadow title", data["mapped_title_collisions"])
        portal = data["portals"]["Portal:Test"]
        self.assertEqual([x["target"] for x in portal["unlocated_or_ambiguous_links"]], ["A", "Shadow title"])
        self.assertFalse(portal["explicit_main_links"][0]["canonical_subject_candidate"])


if __name__ == "__main__":
    unittest.main()
