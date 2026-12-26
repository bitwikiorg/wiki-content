import unittest

from check_wikitext_controls import scan


class WikitextControlTests(unittest.TestCase):
    def test_actual_tex_control_escape_pattern_is_rejected(self):
        text = "intro\n<math>" + chr(7) + "lpha+" + chr(8) + "eta</math>\n"
        hits = list(scan("Main/Band gap/Technical.mediawiki", text))
        self.assertEqual([(d["line"], d["column"], d["character"]) for d in hits],
                         [(2, 7, "U+0007"), (2, 13, "U+0008")])

    def test_normal_tex_unicode_and_line_whitespace_pass(self):
        self.assertEqual(list(scan("Main/Repeated game/Technical.mediawiki",
                                   "\t<math>\\alpha+\\beta</math> Ω\r\n")), [])
