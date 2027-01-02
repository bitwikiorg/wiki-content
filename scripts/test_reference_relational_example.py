"""Run the article's worked SQL against a temporary in-memory fixture.

This tests portable relational logic in SQLite, not MariaDB or Cargo runtime.
"""
import re
import sqlite3
import unittest
from pathlib import Path

ARTICLE = Path(__file__).resolve().parents[1] / "Main" / "Relational model" / "Technical.mediawiki"


class ReferenceRelationalExampleTests(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        self.db.executescript("""
            PRAGMA foreign_keys = ON;
            CREATE TABLE work(id TEXT PRIMARY KEY NOT NULL, title TEXT NOT NULL);
            CREATE TABLE person(id TEXT PRIMARY KEY NOT NULL, name TEXT NOT NULL);
            CREATE TABLE contribution(work_id TEXT NOT NULL REFERENCES work(id),
                person_id TEXT NOT NULL REFERENCES person(id), role TEXT NOT NULL,
                PRIMARY KEY(work_id, person_id, role));
            INSERT INTO work VALUES ('W1','First'),('W2','Second'),('W3','No known credits');
            INSERT INTO person VALUES ('A','A'),('B','B');
            INSERT INTO contribution VALUES ('W1','A','author'),('W1','B','editor'),('W2','A','author');
        """)
        queries = re.findall(r'<syntaxhighlight lang="sql">\s*(.*?)\s*</syntaxhighlight>',
                             ARTICLE.read_text(encoding="utf-8"), re.S)
        self.assertEqual(len(queries), 1)
        self.sql = queries[0]

    def test_unmatched_work_is_retained_without_imaginary_credit(self):
        self.assertEqual(self.db.execute(self.sql).fetchall(), [("W1", 2), ("W2", 1), ("W3", 0)])
        row_count_sql = self.sql.replace("COUNT(c.person_id)", "COUNT(*)")
        self.assertEqual(self.db.execute(row_count_sql).fetchall()[-1], ("W3", 1))

    def test_keys_reject_dangling_or_duplicate_credits_but_keep_two_roles(self):
        for item in [("W1", "missing", "author"), ("W1", None, "author"), ("W1", "A", "author")]:
            with self.subTest(item=item), self.assertRaises(sqlite3.IntegrityError):
                self.db.execute("INSERT INTO contribution VALUES (?, ?, ?)", item)
        self.db.execute("INSERT INTO contribution VALUES ('W1', 'A', 'translator')")
        self.assertEqual(self.db.execute(self.sql).fetchall()[0], ("W1", 3))
