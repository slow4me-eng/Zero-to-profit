import unittest
from app.opportunity_scoring import score_opportunity


class OpportunityScoringTests(unittest.TestCase):
    def row(self, **updates):
        value = {
            "score": 7,
            "offer": "Payout: €15 EUR | Upfront cost: 0 EUR | Time to payout: 2 days | Eligibility: Bulgaria and EU | Risk: low",
            "first_step": "Apply at https://official.example/apply",
            "problem": "Paid QA testing"
        }
        value.update(updates)
        return value

    def test_rewards_sourced_low_cost_eu_lead(self):
        result = score_opportunity(self.row())
        self.assertGreater(result["score"], 50)
        self.assertFalse(result["is_excluded"])
        self.assertFalse(result["is_verified"])
        self.assertTrue(any("HTTPS" in reason for reason in result["reasons"]))

    def test_penalises_unknown_eligibility_and_payout(self):
        result = score_opportunity(self.row(offer="Payout: unknown | Upfront cost: unknown"))
        self.assertTrue(any("eligibility" in gap.lower() for gap in result["gaps"]))
        self.assertTrue(any("payout" in gap.lower() for gap in result["gaps"]))

    def test_excludes_explicit_geographic_exclusion(self):
        result = score_opportunity(self.row(offer="Eligibility: Not eligible in Bulgaria | Payout: €20 | Upfront cost: 0"))
        self.assertTrue(result["is_excluded"])

    def test_strongly_penalises_wallet_and_seed_phrase_red_flags(self):
        result = score_opportunity(self.row(first_step="Send your seed phrase to https://claim.example"))
        self.assertTrue(result["is_excluded"])

    def test_missing_source_is_penalised(self):
        result = score_opportunity(self.row(first_step="Search for the website"))
        self.assertIn("no HTTPS source URL", result["gaps"])


if __name__ == "__main__":
    unittest.main()
