import tempfile
import unittest
from pathlib import Path
from app import db, agents

class AgentEconomyTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.original=db.DB
        db.DB=Path(self.temp.name)/'agents.sqlite3'
        db.init()
        agents.init()
    def tearDown(self):
        db.DB=self.original
        self.temp.cleanup()
    def test_root_agent_is_persistent_and_walletless_by_default(self):
        rows=agents.list_agents()
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0]['id'],'root')
        self.assertEqual(rows[0]['wallet_provider'],'none')
        self.assertIsNone(rows[0]['wallet_address'])
    def test_research_run_never_counts_as_revenue(self):
        agents.record_run('root','Research completed',outcome='completed',revenue_eur=50,cost_eur=0)
        rows=agents.list_agents()
        self.assertEqual(rows[0]['verified_net_eur'],0)
    def test_verified_run_requires_payout_evidence(self):
        with self.assertRaisesRegex(ValueError,'payout evidence'):
            agents.record_run('root','Got paid',outcome='verified',revenue_eur=10,evidence='')
    def test_reproduction_is_blocked_without_verified_capital(self):
        with self.assertRaisesRegex(ValueError,'Not enough verified net capital'):
            agents.reproduce('paid_work_scout')
    def test_reproduction_only_after_profit_gate_and_creates_virtual_child(self):
        db.record_financial_entry('income',9,'Verified payout with receipt',True)
        self.assertTrue(agents.reproduction_readiness()['eligible'])
        child=agents.reproduce('paid_work_scout')
        self.assertEqual(child['parent_id'],'root')
        self.assertEqual(child['startup_budget_eur'],2.0)
        self.assertIsNone(child['wallet_address'])
        self.assertFalse(agents.reproduction_readiness()['eligible'])
    def test_invalid_role_cannot_be_spawned(self):
        db.record_financial_entry('income',9,'Verified payout',True)
        with self.assertRaisesRegex(ValueError,'supported specialist'):
            agents.reproduce('root')

if __name__=='__main__':
    unittest.main()