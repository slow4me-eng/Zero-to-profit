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



class GrowthPoolTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.original_db = db.DB
        db.DB = Path(self.temp.name) / 'zero_to_profit.sqlite3'
        db.init()
    def tearDown(self):
        db.DB = self.original_db
        self.temp.cleanup()
    def test_first_20_eur_remains_growth_capital_until_reserve_is_full(self):
        db.record_financial_entry('income', 20, 'First payout', True)
        state = db.snapshot()
        self.assertEqual(state['reserve_balance'], 0)
        self.assertEqual(state['reinvestment_balance'], 20)

    def test_100_eur_reserve_is_protected_and_surplus_remains_growth(self):
        db.record_financial_entry('income', 20, 'First payout', True)
        db.record_financial_entry('income', 140, 'Second payout', True)
        state = db.snapshot()
        self.assertEqual(state['reserve_balance'], 100)
        self.assertEqual(state['reinvestment_balance'], 60)
    def test_cost_reduces_growth_pool_only(self):
        db.record_financial_entry('income', 20, 'First payout', True)
        db.record_financial_entry('cost', 5, 'Approved spend', True)
        state = db.snapshot()
        self.assertEqual(state['reserve_balance'], 0)
        self.assertEqual(state['reinvestment_balance'], 15)
    def test_cost_cannot_exceed_available_growth_pool(self):
        db.record_financial_entry('income', 20, 'First payout', True)
        with self.assertRaises(ValueError):
            db.record_financial_entry('cost', 21, 'Over budget', True)
    def test_unverified_income_is_not_available_capital(self):
        db.record_financial_entry('income', 500, 'Unconfirmed reward', False)
        state = db.snapshot()
        self.assertEqual(state['reserve_balance'], 0)
        self.assertEqual(state['reinvestment_balance'], 0)


class LegacyLedgerMigrationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.original_db = db.DB
        db.DB = Path(self.temp.name) / "legacy.sqlite3"
        db.init()
        with db.conn() as c:
            c.execute("DELETE FROM meta WHERE key='legacy_finance_migrated'")
            c.execute("INSERT INTO ledger(ts,kind,amount,note,verified) VALUES(?,?,?,?,?)",
                      ("2026-01-01T00:00:00+00:00", "income", 60, "Old payout", 1))
            c.execute("INSERT INTO ledger(ts,kind,amount,note,verified) VALUES(?,?,?,?,?)",
                      ("2026-01-02T00:00:00+00:00", "cost", 20, "Old growth spend", 1))
            c.execute("INSERT INTO ledger(ts,kind,amount,note,verified) VALUES(?,?,?,?,?)",
                      ("2026-01-03T00:00:00+00:00", "income", 60, "Old second payout", 1))
    def tearDown(self):
        db.DB = self.original_db
        self.temp.cleanup()
    def test_legacy_rows_are_replayed_growth_first_once(self):
        db.init()
        state = db.snapshot()
        self.assertEqual(state["reserve_balance"], 100)
        self.assertEqual(state["reinvestment_balance"], 0)
        db.init()
        state_again = db.snapshot()
        self.assertEqual(state_again["reserve_balance"], 100)
        self.assertEqual(state_again["reinvestment_balance"], 0)
    def test_unverified_legacy_income_is_not_allocated(self):
        with db.conn() as c:
            c.execute("INSERT INTO ledger(ts,kind,amount,note,verified) VALUES(?,?,?,?,?)",
                      ("2026-01-04T00:00:00+00:00", "income", 500, "Unverified", 0))
        db.init()
        self.assertEqual(db.snapshot()["reserve_balance"], 100)
        self.assertEqual(db.snapshot()["reinvestment_balance"], 0)

if __name__ == "__main__":
    unittest.main()
