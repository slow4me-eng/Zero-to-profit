"""ZERO TO PROFIT autonomous agent economy foundation.

Agents have persistent identities, missions, budgets, lineage and measured economics.
Wallet integration is intentionally dormant until an owner funds a wallet.
"""
import json
from . import db

ROOT_ID = "root"
SPAWN_MIN_NET_EUR = 5.0
CHILD_STARTUP_BUDGET_EUR = 2.0
MIN_PARENT_RETAINED_EUR = 2.0
ROLES = {
    "root": "Choose the best earning strategy, allocate work and optimise verified net capital.",
    "paid_work_scout": "Find paid AI evaluation, QA, translation, user testing and freelance work.",
    "security_scout": "Find legitimate bug bounties and paid security testing with clear scope and payout.",
    "crypto_scout": "Find no-deposit crypto rewards only when expected value beats safer paid work.",
    "delivery_builder": "Prepare accurate deliverables, proposals, code and work products.",
    "quality_auditor": "Check evidence, terms, eligibility, costs and deliverable quality."
}


def init():
    with db.conn() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS agents(
          id TEXT PRIMARY KEY, parent_id TEXT, role TEXT NOT NULL, mission TEXT NOT NULL,
          strategy_json TEXT NOT NULL DEFAULT '{}', status TEXT NOT NULL DEFAULT 'active',
          created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
          startup_budget_eur REAL NOT NULL DEFAULT 0, wallet_provider TEXT NOT NULL DEFAULT 'none',
          wallet_address TEXT, reproduction_generation INTEGER NOT NULL DEFAULT 0,
          FOREIGN KEY(parent_id) REFERENCES agents(id));
        CREATE TABLE IF NOT EXISTS agent_runs(
          id INTEGER PRIMARY KEY, agent_id TEXT NOT NULL, started_at TEXT NOT NULL,
          finished_at TEXT, outcome TEXT NOT NULL DEFAULT 'running',
          revenue_eur REAL NOT NULL DEFAULT 0, cost_eur REAL NOT NULL DEFAULT 0,
          net_eur REAL NOT NULL DEFAULT 0, evidence TEXT NOT NULL DEFAULT '',
          summary TEXT NOT NULL DEFAULT '',
          FOREIGN KEY(agent_id) REFERENCES agents(id));
        CREATE TABLE IF NOT EXISTS agent_lineage_events(
          id INTEGER PRIMARY KEY, ts TEXT NOT NULL, parent_id TEXT NOT NULL,
          child_id TEXT, event_type TEXT NOT NULL, detail TEXT NOT NULL);
        """)
        root = c.execute("SELECT id FROM agents WHERE id=?", (ROOT_ID,)).fetchone()
        if not root:
            c.execute("""INSERT INTO agents(id,parent_id,role,mission,strategy_json,status,created_at,updated_at)
              VALUES(?,NULL,'root',?,?, 'active',?,?)""",
              (ROOT_ID, "Earn the first €20 in verified net capital, then compound it through repeatable profitable work.",
               json.dumps({"priority":["paid_ai_evaluation","user_testing","translation_qa","bug_bounties","other_paid_work","crypto_rewards"],
                           "wallet_mode":"not_connected","external_spending":"disabled"}),
               db.now(), db.now()))
            c.execute("INSERT INTO agent_lineage_events(ts,parent_id,child_id,event_type,detail) VALUES(?,?,?,?,?)",
                      (db.now(), ROOT_ID, None, "created", "Root agent initialised. No wallet is connected."))


def list_agents():
    with db.conn() as c:
        rows = c.execute("""SELECT a.*,
          (SELECT COUNT(*) FROM agents ch WHERE ch.parent_id=a.id) AS children,
          (SELECT COALESCE(SUM(net_eur),0) FROM agent_runs r WHERE r.agent_id=a.id AND r.outcome='verified') AS verified_net_eur
          FROM agents a ORDER BY reproduction_generation,id""").fetchall()
        return [dict(r) for r in rows]


def record_run(agent_id, summary, outcome="completed", revenue_eur=0, cost_eur=0, evidence=""):
    """Record run metrics. Only verified runs may count as realised economics."""
    if outcome not in {"completed", "verified", "failed", "blocked"}:
        raise ValueError("Invalid run outcome.")
    revenue_eur = round(float(revenue_eur or 0), 2)
    cost_eur = round(float(cost_eur or 0), 2)
    if revenue_eur < 0 or cost_eur < 0:
        raise ValueError("Revenue and costs cannot be negative.")
    if outcome == "verified" and (not str(evidence or "").strip() or revenue_eur <= 0):
        raise ValueError("Verified revenue requires positive revenue and payout evidence.")
    if outcome != "verified":
        revenue_eur = 0.0
    with db.conn() as c:
        if not c.execute("SELECT id FROM agents WHERE id=?", (agent_id,)).fetchone():
            raise ValueError("Agent not found.")
        cur = c.execute("""INSERT INTO agent_runs(agent_id,started_at,finished_at,outcome,revenue_eur,cost_eur,net_eur,evidence,summary)
          VALUES(?,?,?,?,?,?,?,?,?)""",
          (agent_id, db.now(), db.now(), outcome, revenue_eur, cost_eur,
           round(revenue_eur-cost_eur,2), str(evidence or "")[:2000], str(summary or "")[:4000]))
        c.execute("UPDATE agents SET updated_at=? WHERE id=?", (db.now(), agent_id))
        return cur.lastrowid


def reproduction_readiness():
    """Compute whether the root has earned enough to spawn a separately budgeted child."""
    state = db.snapshot()
    realised = float(state.get("reinvestment_balance", 0) or 0)
    with db.conn() as c:
        existing_children = c.execute("SELECT COUNT(*) n FROM agents WHERE parent_id=?", (ROOT_ID,)).fetchone()["n"]
    required = SPAWN_MIN_NET_EUR + CHILD_STARTUP_BUDGET_EUR + MIN_PARENT_RETAINED_EUR
    return {
        "eligible": realised >= required and existing_children == 0,
        "verified_growth_capital_eur": round(realised, 2),
        "minimum_required_eur": required,
        "child_startup_budget_eur": CHILD_STARTUP_BUDGET_EUR,
        "parent_retained_minimum_eur": MIN_PARENT_RETAINED_EUR,
        "children": existing_children,
        "reason": "A child can be funded only from verified net capital, while preserving the parent's minimum operating balance."
    }


def reproduce(role="paid_work_scout", mission=None):
    """Create a virtual child from realised profits. Does not create or fund a crypto wallet."""
    role = str(role or "").strip()
    if role not in ROLES or role == "root":
        raise ValueError("Choose a supported specialist role.")
    readiness = reproduction_readiness()
    if not readiness["eligible"]:
        raise ValueError("Not enough verified net capital to reproduce safely.")
    with db.conn() as c:
        current = float(c.execute("SELECT COALESCE(SUM(reinvestment_delta),0) n FROM ledger").fetchone()["n"])
        if current < CHILD_STARTUP_BUDGET_EUR + MIN_PARENT_RETAINED_EUR:
            raise ValueError("Insufficient unallocated capital for child and parent runway.")
        generation = int(c.execute("SELECT COALESCE(MAX(reproduction_generation),0) n FROM agents").fetchone()["n"]) + 1
        child_id = f"agent-{generation}-{c.execute('SELECT COUNT(*) n FROM agents').fetchone()['n']+1}"
        now = db.now()
        strategy = {"inherited_from": ROOT_ID, "role": role, "wallet_mode": "not_connected",
                    "wallet_provider": "none", "spending_enabled": False}
        c.execute("""INSERT INTO agents(id,parent_id,role,mission,strategy_json,status,created_at,updated_at,
          startup_budget_eur,wallet_provider,reproduction_generation)
          VALUES(?,?,?,?,?,'active',?,?,?,'none',?)""",
          (child_id, ROOT_ID, role, str(mission or ROLES[role])[:1000], json.dumps(strategy), now, now,
           CHILD_STARTUP_BUDGET_EUR, generation))
        c.execute("INSERT INTO agent_lineage_events(ts,parent_id,child_id,event_type,detail) VALUES(?,?,?,?,?)",
          (now, ROOT_ID, child_id, "spawned", f"Virtual child allocated €{CHILD_STARTUP_BUDGET_EUR:.2f} from verified growth capital. No wallet or transfer created."))
        return {"id": child_id, "parent_id": ROOT_ID, "role": role,
                "startup_budget_eur": CHILD_STARTUP_BUDGET_EUR,
                "wallet_provider": "none", "wallet_address": None}


def dashboard_state():
    return {"agents": list_agents(), "reproduction": reproduction_readiness(),
            "wallet": {"connected": False, "provider": None, "address": None,
                       "message": "Wallet integration is not configured. Fund and connect one later; never share a seed phrase."}}
