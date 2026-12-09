import tempfile
import unittest
from pathlib import Path
from app import db, execution

class AutonomousExecutionTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.original=db.DB
        db.DB=Path(self.temp.name)/"test.sqlite3"
        db.init()
        execution.init()

    def tearDown(self):
        db.DB=self.original
        self.temp.cleanup()

    def test_worker_can_prepare_best_task_without_owner_pasting_url(self):
        db.add_opp({"title":"Low score","customer":"Buyer","problem":"Problem","offer":"Details","first_step":"Source: https://example.org/low","score":2})
        best=db.add_opp({"title":"Paid testing task","customer":"QA platform","problem":"Paid Bulgarian QA","offer":"No upfront cost; payout terms listed","first_step":"Apply here: https://example.org/paid-qa","score":9})
        task=execution.auto_prepare_best_task()
        self.assertIsNotNone(task)
        self.assertEqual(task["opportunity_id"],best)
        self.assertEqual(task["status"],"discovered")
        self.assertEqual(task["plan"]["official_source_url"],"https://example.org/paid-qa")
        self.assertFalse(task["plan"]["source_verified_by_agent"])
        self.assertEqual(len(execution.list_tasks()),1)

    def test_auto_prepare_skips_opportunities_without_https_sources(self):
        db.add_opp({"title":"No source","customer":"Unknown","problem":"Unknown","offer":"No source URL","first_step":"Find more info","score":10})
        self.assertIsNone(execution.auto_prepare_best_task())

    def test_auto_prepare_does_not_duplicate_active_task(self):
        opp=db.add_opp({"title":"Paid test","customer":"QA","problem":"Testing","offer":"https://example.org/offer","first_step":"Apply","score":8})
        first=execution.auto_prepare_best_task()
        second=execution.auto_prepare_best_task()
        self.assertEqual(first["id"],second["id"])
        self.assertEqual(len(execution.list_tasks()),1)

if __name__=="__main__":
    unittest.main()
