import unittest

from report_article_review_coverage import build_report


class ArticleReviewCoverageTests(unittest.TestCase):
    def test_attempts_not_multiplied_by_cluster_pages(self):
        paths = {"Main/A.mediawiki", "Main/A/Simple.mediawiki"}
        ledgers = {"x": {"article_paths": sorted(paths) * 2,
                         "comparators": [{"outcome": "indexed-adjacent"}, {"outcome": "unverified-access"}]}}
        r = build_report("base", "head", dict.fromkeys(paths, "changed"), paths, ledgers)
        self.assertEqual(r["counts"], {"recorded": 2})
        self.assertEqual(r["ledger_outcomes"], {"indexed-adjacent": 1, "unverified-access": 1})
        for row in r["changed_main_sources"]:
            self.assertEqual(len(row["comparative_audit"]), 1)
            self.assertEqual(row["comparative_audit"][0]["scope"], "recorded_cluster")

    def test_legacy_scope_does_not_absorb_unrelated_child(self):
        paths = {"Main/A.mediawiki", "Main/A/Technical.mediawiki", "Main/A/Examples.mediawiki"}
        ledgers = {"legacy": {"comparative_audit": [{"article": "A", "surfaces": [{"access": "read_stub"}]}]}}
        r = build_report("base", "head", dict.fromkeys(paths, "changed"), paths, ledgers)
        self.assertEqual(r["counts"], {"recorded": 2, "no_record_mapped": 1})
        self.assertEqual(r["ledger_outcomes"], {"read_stub": 1})
        self.assertEqual(r["changed_main_sources"][0]["comparative_audit"][0]["scope"], "recorded_subject")

    def test_empty_comparator_record_and_stale_path_are_not_coverage(self):
        present = "Main/A.mediawiki"
        gone = "Main/B.mediawiki"
        ledgers = {"empty": {"article_paths": [present, gone]}}
        r = build_report("base", "head", {present: "changed", gone: "removed"}, {present}, ledgers)
        self.assertEqual(r["counts"], {"no_record_mapped": 1, "removed": 1})
        self.assertEqual(len(r["scope_notices"]), 2)


if __name__ == "__main__":
    unittest.main()
