"""Adversarial source/identity checks for the portable reference bridge."""
import csv
import hashlib
import io
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import export_reference_evidence as export

from export_reference_evidence import COLUMNS, DCT, PROV, collect, counts, has_ref, ntriples, reference, uri


class ExportReferenceEvidenceTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        (self.root / "Main" / "Example").mkdir(parents=True)
        (self.root / "Main/Example.mediawiki").write_text("canonical example")
        (self.root / "Main/Example/Simple.mediawiki").write_text(
            '<ref name="key">[https://doi.org/10.1234/first Primary work]</ref>\n'
            '== Checked section ==\nA claim.<ref name="key" />\n'
            '== Uncited section ==\nNo citation.\n'
        )
        self.work = {"id": "doi:10.1234/FIRST", "url": "https://doi.org/10.1234/first",
                     "title": "Primary work", "verification": "Full paper; example checked",
                     "discovered_via": ["Comparator", "Original work"]}
        self.candidate = {"id": "ref:unchecked", "title": "Discovery-only",
                          "verification": "comparator-bibliography-only",
                          "discovered_via": ["Comparator"]}
        self.link = {"reference_id": self.work["id"], "article": "Example",
                     "presentation": "Example/Simple", "locator": "Checked section",
                     "predicate": "qualifies", "claim": "A claim."}

    def ledger(self, links, refs=None, name="first.json", shape="claim_reference_links"):
        path = self.root / name
        path.write_text(json.dumps({"references": refs or [self.work, self.candidate], shape: links}))
        return path

    def test_join_preserves_qualifies_and_excludes_unlinked_candidates(self):
        rows, rejected = collect(self.root, [self.ledger([self.link])])
        self.assertEqual(rejected, [])
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["reference_id"], "doi:10.1234/first")
        self.assertEqual(rows[0]["predicate_iri"], DCT + "references")
        buffer = io.StringIO()
        writer = csv.DictWriter(buffer, fieldnames=COLUMNS, delimiter="\t", extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)
        buffer.seek(0)
        with sqlite3.connect(":memory:") as db:
            db.executescript("create table works(id text primary key, title text);"
                             "create table links(work text, relation text, target_kind text);")
            for row in csv.DictReader(buffer, delimiter="\t"):
                db.execute("insert or ignore into works values (?,?)", (row["reference_id"], row["reference_title"]))
                db.execute("insert into links values (?,?,?)", (row["reference_id"], row["relation"], row["target_kind"]))
            self.assertEqual(db.execute(
                "select title,relation,target_kind from works join links on works.id=links.work"
            ).fetchall(), [("Primary work", "qualifies", "claim")])
            self.assertEqual(db.execute(
                "select id from works where id='ref:unchecked' union select work from links where relation='supports_claim'"
            ).fetchall(), [])

    def test_reject_unknown_dangling_wrong_section_and_unverified(self):
        malformed = [
            {**self.link, "predicate": "proves"},
            {**self.link, "reference_id": "ref:undeclared"},
            {**self.link, "locator": "Uncited section"},
            {**self.link, "reference_id": self.candidate["id"]},
            {**self.link, "presentation": "Example/Technical"},
            {**self.link, "presentation": "../../Other"},
        ]
        rows, rejects = collect(self.root, [self.ledger(malformed)])
        self.assertEqual(rows, [])
        self.assertEqual(len(rejects), len(malformed))
        for fragment in (
            "unsupported relation", "undeclared reference", "scoped source citations",
            "does not qualify", "missing Main-space source", "does not belong",
        ):
            self.assertTrue(any(fragment in r["reason"] for r in rejects), fragment)

    def test_exact_doi_and_ambiguous_named_citation(self):
        w = reference(self.work)
        self.assertFalse(has_ref("", "<ref>https://doi.org/10.1234/first.extra</ref>", w))
        self.assertTrue(has_ref("", "<ref>doi:10.1234/FIRST.</ref>", w))
        p = '<ref name="x">doi:10.1234/first</ref><ref name="x">Different work</ref>'
        self.assertFalse(has_ref(p, '<ref name="x" />', w))

    def test_portable_semantics_and_order_independent_dedup(self):
        relation = {"reference_id": self.work["id"], "relation": "about",
                    "target_kind": "concept", "target": "Example"}
        a = self.ledger([self.link])
        b = self.ledger([relation], name="second.json", shape="links")
        rows, rejected = collect(self.root, [a, b])
        self.assertEqual(rejected, [])
        self.assertEqual(rows, collect(self.root, [b, a, b])[0])
        claim = next(row for row in rows if row["target_kind"] == "claim")
        concept = next(row for row in rows if row["target_kind"] == "concept")
        self.assertEqual(concept["predicate_iri"], DCT + "subject")
        self.assertEqual(concept["subject_iri"], claim["object_iri"])
        self.assertNotEqual(concept["object_iri"], claim["subject_iri"])

    def test_nt_preserves_generic_edge_typed_assessment_and_input_digest(self):
        link = {**self.link, "claim": 'Quoted "claim" on two\nlines.'}
        a = self.ledger([link])
        b = self.ledger([link], name="copied.json")
        rows, rejected = collect(self.root, [a, b])
        self.assertEqual(rejected, [])
        ntriples_out = ntriples(rows)
        self.assertEqual(ntriples_out, ntriples(collect(self.root, [b, a])[0]))
        row, = rows
        self.assertIn(
            f'<{row["subject_iri"]}> <{DCT}references> <{row["object_iri"]}> .\n',
            ntriples_out,
        )
        self.assertIn(f'<{PROV}wasDerivedFrom>', ntriples_out)
        self.assertIn("sha256:" + hashlib.sha256(a.read_bytes()).hexdigest(), ntriples_out)
        self.assertIn(json.dumps(link["claim"]), ntriples_out)
        self.assertIn('"qualifies"', ntriples_out)
        self.assertNotIn('"supports_claim"', ntriples_out)
        self.assertNotIn("ref:unchecked", ntriples_out)

    def test_eleven_distinct_passages_are_one_work_not_eleven_sources(self):
        parent = "standard:jcgm-200-2012"
        passage_ids = (3, 9, 13, 14, 15, 18, 20, 24, 26, 39, 41)
        refs = [
            {**self.work, "id": f"url:vim3-2-{i}", "title": f"VIM3 §2.{i}",
             "url": f"https://jcgm.bipm.org/vim/en/2.{i}.html", "part_of": parent}
            for i in passage_ids
        ]
        refs[0]["alternate_url"] = "https://www.bipm.org/alternate-edition.pdf#page=9"
        text = "== Checked section ==\nOne qualified statement. " + "".join(
            f'<ref>[{r["url"]} {r["title"]}]</ref>' for r in refs
        )
        (self.root / "Main/Example/Simple.mediawiki").write_text(text)
        links = [{**self.link, "reference_id": r["id"]} for r in refs]
        rows, rejected = collect(self.root, [self.ledger(links, refs)])
        self.assertEqual(counts(rows, rejected), {"exported_rows": 11, "selected_reference_records": 11,
                                                 "selected_works": 1, "rejected": []})
        self.assertEqual({r["source_url"] for r in rows}, {r["url"] for r in refs})
        self.assertEqual({r["reference_title"] for r in rows}, {r["title"] for r in refs})
        self.assertEqual({r["work_id"] for r in rows}, {parent})
        output = ntriples(rows)
        count = output.count(f"<{DCT}isPartOf> <{uri('work', parent)}> .")
        self.assertEqual(count, 11)
        self.assertNotIn(f"<{DCT}references> <{uri('work', parent)}> .", output)
        self.assertIn(refs[0]["alternate_url"], output)

    def test_work_identity_cycles_and_cross_ledger_parent_conflicts_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "part of itself"):
            reference({**self.work, "part_of": "DOI:10.1234/first"})
        a = self.ledger([self.link], [{**self.work, "part_of": "work:edition-one"}])
        b = self.ledger([self.link], [{**self.work, "part_of": "work:edition-two"}], name="second.json")
        with self.assertRaisesRegex(ValueError, "parent-work conflict"):
            collect(self.root, [a, b])
        passage1 = {"id": "url:section1", "url": "https://example.org/a", "part_of": "url:section2"}
        passage2 = {"id": "url:section2", "url": "https://example.org/b", "part_of": "url:section1"}
        c = self.ledger([self.link], [{**self.work, **passage1}, {**self.work, **passage2}], name="cycle.json")
        with self.assertRaisesRegex(ValueError, "not a passage"):
            collect(self.root, [c])

    def test_collection_reuses_source_and_citations_without_cross_scope_leak(self):
        technical = self.root / "Main/Example/Technical.mediawiki"
        technical.write_text('== Checked section ==\nNew text.<ref name="key" />')
        links = [self.link, {**self.link, "claim": "A second scoped proposition."},
                 {**self.link, "presentation": "Example/Technical"},
                 {**self.link, "locator": "Uncited section"},
                 {**self.link, "locator": "Missing heading"}]
        a = self.ledger(links)
        with patch.object(export, "wiki_text", wraps=export.wiki_text) as read, \
             patch.object(export, "section", wraps=export.section) as scan:
            rows, rejected = collect(self.root, [a])
            self.assertEqual([c.args[1] for c in read.call_args_list], ["Example", "Example/Simple", "Example/Technical"])
            self.assertEqual(scan.call_count, 4)
        self.assertEqual(len(rows), 2)
        self.assertEqual([row["reason"] for row in rejected], [
            "reference not found in the scoped source citations",
            "reference not found in the scoped source citations",
            "expected one section for 'Missing heading'; found 0",
        ])
        # Source edits between invocations must not reuse a stale cache entry.
        simple = self.root / "Main/Example/Simple.mediawiki"
        simple.write_text("== Checked section ==\nCitation removed.")
        self.assertEqual(collect(self.root, [a])[0], [])

    def test_resolver_conflict_is_not_silently_merged(self):
        with self.assertRaisesRegex(ValueError, "same work"):
            reference({**self.work, "url": "https://doi.org/10.1234/different"})
        a = self.ledger([self.link])
        b = self.ledger([self.link], [{**self.work, "title": "Conflicting work"}], name="conflict.json")
        with self.assertRaisesRegex(ValueError, "identity or parent-work conflict"):
            collect(self.root, [a, b])
