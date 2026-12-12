import tempfile
import unittest
from pathlib import Path
from app import db, execution, workpacks

class WorkpackTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.original=db.DB
        db.DB=Path(self.temp.name)/"test.sqlite3"
        db.init()
        execution.init()
        workpacks.init()

    def tearDown(self):
        db.DB=self.original
        self.temp.cleanup()

    def test_qa_workpack_is_created_and_explicitly_not_claimed_as_executed(self):
        opp_id=db.add_opp({
            "title":"Paid software QA testing",
            "customer":"Authorised QA programme",
            "problem":"Needs regression testing",
            "offer":"Test the programme's mobile application",
            "first_step":"Review official scope at https://example.org/scope",
            "score":8
        })
        execution.verify_opportunity(opp_id,"https://example.org/scope",
            "Reviewed active programme, permitted scope, Bulgaria eligibility, payout, costs and deadline.")
        task=execution.prepare_task(opp_id)
        artifact=workpacks.prepare_for_task(task)
        self.assertEqual(artifact["kind"],"qa_test_workpack")
        self.assertIn("Result: NOT RUN",artifact["content"])
        self.assertIn("No tests have been run",artifact["content"])
        self.assertIn("authorised",artifact["content"].lower())
        self.assertEqual(workpacks.get_artifact(task["id"])["id"],artifact["id"])

    def test_generic_workpack_is_idempotent_and_does_not_claim_submission(self):
        task={"id":999,"plan":{"title":"Paid translation task","buyer_or_operator":"Buyer",
            "problem_or_programme":"Translate product copy","proposed_deliverable":"Bulgarian translation",
            "official_source_url":"https://example.org"}}
        first=workpacks.prepare_for_task(task)
        second=workpacks.prepare_for_task(task)
        self.assertEqual(first["id"],second["id"])
        self.assertEqual(first["kind"],"earning_delivery_workpack")
        self.assertIn("No customer contact, submission, acceptance or payment is claimed",first["content"])

if __name__=="__main__":
    unittest.main()
