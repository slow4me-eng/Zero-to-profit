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



class ReserveAndReinvestmentTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.original_db = db.DB
        db.DB = Path(self.temp.name) / 'zero_to_profit.sqlite3'
        db.init()
    def tearDown(self):
        db.DB = self.original_db
        self.temp.cleanup()
    def test_income_builds_reserve_before_reinvestment(self):
        db.record_financial_entry('income', 160, 'Verified payout', True)
        state = db.snapshot()
        self.assertEqual(state['reserve_balance'], 100)
        self.assertEqual(state['reinvestment_balance'], 60)
    def test_early_capital_remains_available_to_grow_until_threshold(self):
        db.record_financial_entry('income', 60, 'First payout', True)
        state = db.snapshot()
        self.assertEqual(state['reserve_balance'], 0)
        self.assertEqual(state['reinvestment_balance'], 60)
    def test_reserve_locks_only_when_available_capital_reaches_100(self):
        db.record_financial_entry('income', 60, 'First payout', True)
        db.record_financial_entry('cost', 20, 'Approved growth spend', True)
        db.record_financial_entry('income', 60, 'Second payout', True)
        state = db.snapshot()
        self.assertEqual(state['reserve_balance'], 100)
        self.assertEqual(state['reinvestment_balance'], 0)
    def test_surplus_after_reserve_is_available_for_reinvestment(self):
        db.record_financial_entry('income', 60, 'First payout', True)
        db.record_financial_entry('income', 100, 'Second payout', True)
        state = db.snapshot()
        self.assertEqual(state['reserve_balance'], 100)
        self.assertEqual(state['reinvestment_balance'], 60)
    def test_cost_cannot_touch_reserve(self):
        db.record_financial_entry('income', 160, 'Verified payout', True)
        with self.assertRaises(ValueError):
            db.record_financial_entry('cost', 61, 'Over budget', True)
        state = db.snapshot()
        self.assertEqual(state['reserve_balance'], 100)
        self.assertEqual(state['reinvestment_balance'], 60)
    def test_cost_reduces_only_reinvestment_balance(self):
        db.record_financial_entry('income', 160, 'Verified payout', True)
        db.record_financial_entry('cost', 25, 'Approved spend', True)
        state = db.snapshot()
        self.assertEqual(state['reserve_balance'], 100)
        self.assertEqual(state['reinvestment_balance'], 35)
    def test_unverified_income_is_not_allocated(self):
        db.record_financial_entry('income', 500, 'Unconfirmed reward', False)
        state = db.snapshot()
        self.assertEqual(state['reserve_balance'], 0)
        self.assertEqual(state['reinvestment_balance'], 0)

if __name__ == "__main__":
    unittest.main()
