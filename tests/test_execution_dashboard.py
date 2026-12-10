import unittest
from app.main import PAGE


class ExecutionDashboardTests(unittest.TestCase):
    def test_discovered_leads_have_owner_verification_controls(self):
        self.assertIn("verifyAndPrepare", PAGE)
        self.assertIn("Save verification and prepare work", PAGE)
        self.assertIn("/api/opportunities/'+id+'/verify", PAGE)

    def test_dashboard_describes_unlocked_capital(self):
        self.assertIn("FIRST EARNINGS MILESTONE", PAGE)
        self.assertIn("nothing is reserved or locked", PAGE)
        self.assertNotIn("FIRST €20 TARGET", PAGE)

    def test_task_controls_follow_valid_lifecycle_states(self):
        self.assertIn("x.status==='discovered'", PAGE)
        self.assertIn("x.status==='prepared'", PAGE)
        self.assertIn("x.status==='completed'", PAGE)


if __name__ == "__main__":
    unittest.main()
