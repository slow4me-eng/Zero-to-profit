import tempfile
import unittest
from pathlib import Path
from app import db, execution

class ExecutionWorkflowTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.original=db.DB
        db.DB=Path(self.temp.name)/"test.sqlite3"
        db.init()
        execution.init()
        self.opp_id=db.add_opp({"title":"Paid QA test","customer":"QA platform","problem":"Needs Bulgarian QA","offer":"Test website","first_step":"Read terms","score":8})

    def tearDown(self):
        db.DB=self.original
        self.temp.cleanup()

    def test_requires_owner_verification_before_preparation(self):
        with self.assertRaisesRegex(ValueError,"Verify the official source"):
            execution.prepare_task(self.opp_id)

    def test_verification_and_preparation_create_reviewable_draft(self):
        result=execution.verify_opportunity(self.opp_id,"https://example.org/program","Checked active programme, Bulgaria eligibility, payout terms, no upfront fee and current deadline.")
        self.assertTrue(result["verified_by_owner"])
        task=execution.prepare_task(self.opp_id)
        self.assertEqual(task["status"],"prepared")
        self.assertIn("draft",task["plan"])
        self.assertFalse(task["plan"]["external_submission_enabled"])
        self.assertEqual(len(execution.list_tasks()),1)

    def test_rejects_non_https_and_short_verification(self):
        with self.assertRaisesRegex(ValueError,"HTTPS"):
            execution.verify_opportunity(self.opp_id,"http://example.org","This is a sufficiently detailed verification note.")
        with self.assertRaisesRegex(ValueError,"at least 20"):
            execution.verify_opportunity(self.opp_id,"https://example.org","short")

    def test_status_transitions_are_guarded(self):
        execution.verify_opportunity(self.opp_id,"https://example.org/program","Checked active programme, Bulgaria eligibility, payout terms, no upfront fee and current deadline.")
        task=execution.prepare_task(self.opp_id)
        with self.assertRaisesRegex(ValueError,"Invalid task transition"):
            execution.update_task(task["id"],"paid","")
        changed=execution.update_task(task["id"],"awaiting_user","Owner review required")
        self.assertEqual(changed["status"],"awaiting_user")

if __name__=="__main__":
    unittest.main()
