"""Safe opportunity-to-execution workflow. External actions always remain owner-controlled."""
import ipaddress
import json
import re
from urllib.parse import urlparse
from . import db

STATUSES = {"discovered","verifying","verified","prepared","awaiting_user","submitted","in_progress","completed","paid","rejected","expired","blocked"}
TRANSITIONS = {
    "prepared": {"awaiting_user","blocked","rejected"},
    "awaiting_user": {"submitted","blocked","rejected"},
    "submitted": {"in_progress","rejected","blocked","expired"},
    "in_progress": {"completed","blocked","rejected","expired"},
    "completed": {"paid","blocked"},
    "verified": {"prepared","blocked","expired","rejected"},
    "discovered": {"verifying","blocked","expired","rejected"},
    "verifying": {"verified","blocked","expired","rejected"},
    "blocked": {"verifying","prepared","rejected"},
    "rejected": set(), "expired": set(), "paid": set(),
}

def init():
    with db.conn() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS opportunity_verifications(
          opportunity_id INTEGER PRIMARY KEY, ts TEXT NOT NULL,
          official_source_url TEXT NOT NULL, notes TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS execution_tasks(
          id INTEGER PRIMARY KEY, opportunity_id INTEGER NOT NULL,
          created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
          status TEXT NOT NULL, plan_json TEXT NOT NULL,
          status_note TEXT NOT NULL DEFAULT '',
          FOREIGN KEY(opportunity_id) REFERENCES opportunities(id));
        CREATE INDEX IF NOT EXISTS idx_execution_status ON execution_tasks(status,updated_at DESC);
        """)

def _safe_https_url(value):
    parsed=urlparse(str(value or "").strip())
    if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
        raise ValueError("Provide an official HTTPS source URL without embedded credentials.")
    host=parsed.hostname.lower().rstrip(".")
    try:
        address=ipaddress.ip_address(host)
    except ValueError:
        address=None
    if ((address is not None and not address.is_global)
        or host == "localhost"
        or host.endswith((".localhost", ".local"))):
        raise ValueError("Private or local source URLs are not accepted.")
    return parsed.geturl()

def verify_opportunity(opportunity_id, official_source_url, notes):
    url=_safe_https_url(official_source_url)
    notes=str(notes or "").strip()
    if len(notes)<20: raise ValueError("Add at least 20 characters explaining what you checked: official status, Bulgaria/EU eligibility, payout, costs and deadline.")
    if len(notes)>3000: raise ValueError("Verification notes are too long.")
    with db.conn() as c:
        opp=c.execute("SELECT id,status FROM opportunities WHERE id=?",(opportunity_id,)).fetchone()
        if not opp: return None
        c.execute("""INSERT INTO opportunity_verifications(opportunity_id,ts,official_source_url,notes)
          VALUES(?,?,?,?) ON CONFLICT(opportunity_id) DO UPDATE SET
          ts=excluded.ts,official_source_url=excluded.official_source_url,notes=excluded.notes""",
          (opportunity_id,db.now(),url,notes))
        c.execute("UPDATE opportunities SET status='verified' WHERE id=?",(opportunity_id,))
    return {"opportunity_id":opportunity_id,"official_source_url":url,"notes":notes,"verified_by_owner":True}

def _make_plan(opp, verification):
    offer=str(opp["offer"] or "")
    first=str(opp["first_step"] or "")
    sources=re.findall(r"https://[^\\s|]+",offer+" "+first)
    return {
      "title":opp["title"], "category":"Review from opportunity details",
      "official_source_url":verification["official_source_url"],
      "verification_notes":verification["notes"],
      "buyer_or_operator":opp["customer"], "problem_or_programme":opp["problem"],
      "proposed_deliverable":opp["offer"], "starting_step":opp["first_step"],
      "source_urls":list(dict.fromkeys(sources+[verification["official_source_url"]]))[:8],
      "checklist":[
        "Re-open the official source and confirm the opportunity is still active",
        "Confirm Bulgaria/EU eligibility and any residency or age restrictions",
        "Confirm exact payout, currency, payment method and payout threshold",
        "Check all fees, deposits, wallet permissions and other upfront costs",
        "Record the deadline and required documents or prerequisites",
        "Prepare the application, proposal, report or work sample for review",
        "Submit only after the owner has reviewed and approved the exact content"
      ],
      "draft":{
        "subject":f"Application / participation enquiry: {opp['title']}",
        "body":f"Hello,\\n\\nI am interested in {opp['title']}.\\n\\nRelevant experience and evidence:\\n[Add accurate experience, links and work samples]\\n\\nI can help with:\\n[Describe the specific deliverable or participation plan]\\n\\nCould you confirm the eligibility and next steps for an applicant based in Bulgaria?\\n\\nKind regards,\\n[Your name]"
      },
      "estimated_time":"Not established - confirm before committing",
      "payout":"Not independently confirmed - check official terms",
      "upfront_cost":"Not independently confirmed - do not pay without explicit approval",
      "external_submission_enabled":False
    }

def prepare_task(opportunity_id):
    with db.conn() as c:
        opp=c.execute("SELECT * FROM opportunities WHERE id=?",(opportunity_id,)).fetchone()
        if not opp: return None
        verification=c.execute("SELECT * FROM opportunity_verifications WHERE opportunity_id=?",(opportunity_id,)).fetchone()
        if not verification: raise ValueError("Verify the official source, Bulgaria/EU eligibility, payout and costs before preparing an execution task.")
        existing=c.execute("SELECT * FROM execution_tasks WHERE opportunity_id=? AND status NOT IN ('paid','rejected','expired') ORDER BY id DESC LIMIT 1",(opportunity_id,)).fetchone()
        if existing: return _task_dict(existing)
        plan=_make_plan(opp,dict(verification))
        now=db.now()
        cur=c.execute("INSERT INTO execution_tasks(opportunity_id,created_at,updated_at,status,plan_json) VALUES(?,?,?,?,?)",
          (opportunity_id,now,now,"prepared",json.dumps(plan,ensure_ascii=False)))
        row=c.execute("SELECT * FROM execution_tasks WHERE id=?",(cur.lastrowid,)).fetchone()
        return _task_dict(row)

def _task_dict(row):
    d=dict(row); d["plan"]=json.loads(d.pop("plan_json")); return d

def list_tasks():
    with db.conn() as c:
        return [_task_dict(r) for r in c.execute("SELECT * FROM execution_tasks ORDER BY updated_at DESC,id DESC LIMIT 100")]

def update_task(task_id,status,note=""):
    status=str(status or "").strip()
    note=str(note or "").strip()
    if status not in STATUSES: raise ValueError("Unknown task status.")
    if len(note)>3000: raise ValueError("Status note is too long.")
    with db.conn() as c:
        row=c.execute("SELECT * FROM execution_tasks WHERE id=?",(task_id,)).fetchone()
        if not row: return None
        if status not in TRANSITIONS.get(row["status"],set()) and status!=row["status"]:
            raise ValueError(f"Invalid task transition: {row['status']} -> {status}.")
        c.execute("UPDATE execution_tasks SET status=?,updated_at=?,status_note=? WHERE id=?",
          (status,db.now(),note,task_id))
        return _task_dict(c.execute("SELECT * FROM execution_tasks WHERE id=?",(task_id,)).fetchone())
