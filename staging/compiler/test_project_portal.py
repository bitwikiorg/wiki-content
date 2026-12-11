"""Guard source coverage and the project portal's preview contract."""
from pathlib import Path
import re
import unittest

import build
from project_portal import render_project_portal


class ProjectPortalTests(unittest.TestCase):
    root = Path(__file__).resolve().parents[2]

    def load(self, path):
        return (self.root / path).read_text(encoding="utf-8")

    def test_source_drives_all_three_portal_regions(self):
        source = self.load("Portal/BITwiki.mediawiki")
        shell = self.load("Template/BITwiki portal.mediawiki")
        panel = self.load("Template/BITwiki portal/Panel.mediawiki")
        wanted = {"BITwiki:" + p.stem for p in (self.root / "BITwiki").glob("*.mediawiki")
                  if not p.read_text(encoding="utf-8").lstrip().startswith("#REDIRECT")}
        library = source.split("|library=\n", 1)[1].split("|other=\n", 1)[0]
        linked = {t.split("#")[0] for t in re.findall(r"\[\[(BITwiki:[^\]|]+)", library)}
        self.assertEqual(wanted, linked)
        targets = {t.lstrip(":").split("#")[0] for t in re.findall(r"\[\[([^\]|]+)", source)}
        heads = {
            title: set(re.findall(r"^=+\s*(.*?)\s*=+\s*$", self.load(title.replace(":", "/", 1) + ".mediawiki"), re.M))
            for title in targets if title.startswith("BITwiki:")
        }
        markup = render_project_portal(source, shell, panel, targets, heads)
        self.assertEqual(markup.count('class="bwp-panel"'), 15)
        self.assertIn('data-bwp-jump="bwp-library"', markup)
        self.assertIn('?section=', markup)
        self.assertIn("Category%3ABITwiki_foundations", markup)
        self.assertNotIn("{{{", markup)
        self.assertNotIn("templatestyles", markup)

        # A bad source link must not quietly become a destination in the static preview.
        with self.assertRaisesRegex(ValueError, "Unresolved project portal link"):
            render_project_portal(source.replace("BITwiki:Four foundations", "BITwiki:Broken"), shell, panel, targets, heads)

    def test_styles_and_components_are_projected_before_portal(self):
        rows = [r.split("\t") for r in self.load("ops/portal-seed.tsv").splitlines()[1:]]
        by_title = {r[1]: (i, r[0], r[2]) for i, r in enumerate(rows)}
        titles = ("Template:BITwiki portal/styles.css", "Template:BITwiki portal/Panel",
                  "Template:BITwiki portal", "Portal:BITwiki")
        indices = [by_title[t][0] for t in titles]
        self.assertEqual(indices, sorted(indices))
        for t in titles:
            self.assertTrue((build.ROOT / by_title[t][2]).is_file(), t)
