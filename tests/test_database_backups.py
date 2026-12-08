import tempfile
import unittest
import sqlite3
from pathlib import Path

from app import db


class DatabaseBackupTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.original_db = db.DB
        db.DB = Path(self.temp.name) / "zero_to_profit.sqlite3"
        db.init()

    def tearDown(self):
        db.DB = self.original_db
        self.temp.cleanup()

    def test_backup_is_consistent_and_contains_current_data(self):
        db.remember("backup-test", "durable row", importance=8)
        path = Path(db.backup_database())
        self.assertTrue(path.exists())
        with sqlite3.connect(path) as copied:
            self.assertEqual(copied.execute("PRAGMA integrity_check").fetchone()[0], "ok")
            row = copied.execute(
                "SELECT content FROM memory WHERE category='backup-test'"
            ).fetchone()
        self.assertEqual(row[0], "durable row")

    def test_backup_if_due_records_timestamp_and_skips_repeat(self):
        first = db.backup_if_due()
        self.assertTrue(first)
        self.assertIsNone(db.backup_if_due())
        self.assertIn("last_backup_at", db.snapshot()["meta"])


if __name__ == "__main__":
    unittest.main()
