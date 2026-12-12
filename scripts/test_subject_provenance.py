"""Regression tests for source-only provenance candidates."""
import unittest

from audit_subject_provenance import findings


class SubjectProvenanceAuditTests(unittest.TestCase):
    def test_reports_literal_mixed_legacy_value_without_dropping_qualifier(self):
        source = "{{Knowledge object\n |title=Example\n |provenance=V2 public corpus; study (2020)\n}}"
        [row] = list(findings(source))
        self.assertEqual((row["line"], row["surface"]), (3, "knowledge_object_parameter"))
        self.assertEqual(row["reason"], "legacy_corpus_ingestion")
        self.assertEqual(row["value"], "V2 public corpus; study (2020)")

    def test_distinguishes_wiki_revision_from_software_history(self):
        source = ("[[Provenance::https://github.com/bitwikiorg/wiki-content/pull/166]]\n"
                  "[[Provenance::https://github.com/example/actual-subject/commit/abc1234]]\n"
                  "{{Knowledge object|provenance=Foundational paper (1974)}}")
        [row] = list(findings(source))
        self.assertEqual(row["reason"], "wiki_repository_edit_reference")
        self.assertEqual(row["surface"], "semantic_annotation")

    def test_documentation_comments_and_unrelated_parameters_are_not_flagged(self):
        source = ("<!--\n[[Provenance::V2 public corpus]] -->\n"
                  "<nowiki>[[Provenance::V2 public corpus]]</nowiki>\n"
                  "{{Source status|provenance=V2 public corpus}}\n"
                  "{{Knowledge object|provenance=}}")
        self.assertEqual(list(findings(source)), [])


if __name__ == "__main__":
    unittest.main()
