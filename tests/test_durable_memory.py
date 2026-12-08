import tempfile
import unittest
from pathlib import Path

from app import db


class DurableMemoryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.original_db = db.DB
        db.DB = Path(self.temp.name) / "zero_to_profit.sqlite3"
        db.init()

    def tearDown(self):
        db.DB = self.original_db
        self.temp.cleanup()

    def test_memory_survives_reinitialisation(self):
        db.remember("lesson", "Buyers responded to a fixed-price audit offer", importance=9)
        db.init()  # Simulate the app process opening the database after a reboot.
        saved = db.snapshot()["memory"]
        self.assertTrue(any(x["content"] == "Buyers responded to a fixed-price audit offer" for x in saved))

    def test_memory_deduplicates_same_fact(self):
        db.remember("lesson", "Do not repeat an unvalidated idea", importance=6)
        db.remember("lesson", "Do not repeat an unvalidated idea", importance=8)
        saved = [x for x in db.snapshot()["memory"] if x["category"] == "lesson"]
        self.assertEqual(len(saved), 1)
        self.assertEqual(saved[0]["importance"], 8)

    def test_duplicate_opportunities_do_not_fill_pipeline(self):
        idea = {"title": "Local business menu translation", "customer": "Restaurants", "score": 7}
        first = db.add_opp(idea)
        second = db.add_opp(idea)
        self.assertEqual(first, second)
        self.assertEqual(len(db.snapshot()["opportunities"]), 1)


if __name__ == "__main__":
    unittest.main()
