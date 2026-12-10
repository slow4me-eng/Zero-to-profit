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

    def test_rejects_private_ip_hosts(self):
        for url in ("https://127.0.0.1/private", "https://10.2.3.4/x", "https://192.168.1.5/x", "https://169.254.1.2/x", "https://localhost/x"):
            with self.subTest(url=url):
                with self.assertRaisesRegex(ValueError, "Private or local"):
                    execution.verify_opportunity(self.opp_id, url, "Checked active programme and reviewed the published payment terms.")

    def test_plan_extracts_urls_and_uses_real_newlines(self):
        execution.verify_opportunity(self.opp_id, "https://example.org/program", "Checked active programme, Bulgaria eligibility, payout terms, no upfront fee and current deadline.")
        with db.conn() as c:
            c.execute("UPDATE opportunities SET offer=?, first_step=? WHERE id=?", ("Review https://example.org/offer and https://example.net/info", "Start at https://example.com/start", self.opp_id))
        task=execution.prepare_task(self.opp_id)
        self.assertIn("https://example.org/offer", task["plan"]["source_urls"])
        self.assertIn("https://example.net/info", task["plan"]["source_urls"])
        self.assertIn("https://example.com/start", task["plan"]["source_urls"])
        self.assertIn("\n", task["plan"]["draft"]["body"])
        self.assertNotIn(chr(92) + "n", task["plan"]["draft"]["body"])

    def test_status_transitions_are_guarded(self):
        execution.verify_opportunity(self.opp_id,"https://example.org/program","Checked active programme, Bulgaria eligibility, payout terms, no upfront fee and current deadline.")
        task=execution.prepare_task(self.opp_id)
        with self.assertRaisesRegex(ValueError,"Invalid task transition"):
            execution.update_task(task["id"],"paid","")
        changed=execution.update_task(task["id"],"awaiting_user","Owner review required")
        self.assertEqual(changed["status"],"awaiting_user")
        changed=execution.update_task(task["id"],"submitted","Submitted through the official programme portal.")
        self.assertEqual(changed["status"],"submitted")
        changed=execution.update_task(task["id"],"in_progress","Work accepted and started.")
        self.assertEqual(changed["status"],"in_progress")
        changed=execution.update_task(task["id"],"completed","Deliverable sent to the buyer.")
        self.assertEqual(changed["status"],"completed")
        with self.assertRaisesRegex(ValueError,"Payout evidence is required"):
            execution.update_task(task["id"],"paid","")
        with self.assertRaisesRegex(ValueError,"Payout evidence is required"):
            execution.update_task(task["id"],"paid","They said payment is coming.")
        paid=execution.update_task(task["id"],"paid","Bank receipt reference TX-2026-123 confirms EUR 15.00 received.")
        self.assertEqual(paid["status"],"paid")

    def test_owner_edits_draft_before_approval_and_it_is_frozen_afterwards(self):
        execution.verify_opportunity(self.opp_id,"https://example.org/program","Checked active programme, Bulgaria eligibility, payout terms, no upfront fee and current deadline.")
        task=execution.prepare_task(self.opp_id)
        edited=execution.update_task_draft(task["id"],"QA application","I can test the programme and provide a detailed reproducible report.")
        self.assertEqual(edited["plan"]["draft"]["subject"],"QA application")
        self.assertIn("reproducible report",edited["plan"]["draft"]["body"])
        execution.update_task(task["id"],"awaiting_user","Owner approved exact draft")
        with self.assertRaisesRegex(ValueError,"only be edited"):
            execution.update_task_draft(task["id"],"Changed after approval","This should be rejected.")

    def test_draft_rejects_empty_or_oversized_content(self):
        execution.verify_opportunity(self.opp_id,"https://example.org/program","Checked active programme, Bulgaria eligibility, payout terms, no upfront fee and current deadline.")
        task=execution.prepare_task(self.opp_id)
        with self.assertRaisesRegex(ValueError,"required"):
            execution.update_task_draft(task["id"],"","")
        with self.assertRaisesRegex(ValueError,"too long"):
            execution.update_task_draft(task["id"],"x"*201,"body")

if __name__=="__main__":
    unittest.main()
