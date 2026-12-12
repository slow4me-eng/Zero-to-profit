"""Autonomous local-first work product generation for earning leads."""
from . import db

def init():
    with db.conn() as c:
        c.execute("""CREATE TABLE IF NOT EXISTS work_artifacts(
          id INTEGER PRIMARY KEY, task_id INTEGER NOT NULL UNIQUE, created_at TEXT NOT NULL,
          kind TEXT NOT NULL, title TEXT NOT NULL, content TEXT NOT NULL,
          state TEXT NOT NULL DEFAULT 'draft',
          FOREIGN KEY(task_id) REFERENCES execution_tasks(id))""")

def _qa_workpack(plan):
    title=str(plan.get("title") or "Software QA opportunity")
    scope=str(plan.get("proposed_deliverable") or plan.get("problem_or_programme") or "Not specified")
    source=str(plan.get("official_source_url") or "")
    checks=[
      ("Access and onboarding","Confirm test account and environment are explicitly authorised; record prerequisites."),
      ("Core user journey","Exercise the documented user journey with valid input; record expected and actual results."),
      ("Input validation","Check required, malformed, boundary and overlong inputs; avoid destructive payloads."),
      ("Error handling","Check errors do not expose secrets or internal stack traces."),
      ("Session and permissions","Use only documented roles and test accounts; never access another user's data."),
      ("Responsive behaviour","Check mobile and desktop layouts for clipping, inaccessible controls and broken navigation."),
      ("Accessibility basics","Check keyboard navigation, visible focus, labels and meaningful error messages."),
      ("Reliability","Repeat the documented happy path and note inconsistent outcomes."),
      ("Regression","Re-run affected happy paths after any proposed fix."),
      ("Evidence quality","Capture timestamp, environment, exact steps, expected/actual result and redacted evidence.")
    ]
    lines=[f"# QA workpack: {title}",""," > Status: automatically prepared draft. No tests have been run and no bug is asserted.","",
      "## Opportunity context",f"- Deliverable / scope supplied by research: {scope}",f"- Source lead: {source or 'No source URL supplied'}",
      f"- Verification: {plan.get('verification_state','not independently verified')}","","## Safety gate",
      "- Confirm official programme, exact in-scope assets, allowed methods, account requirements and disclosure rules before interacting.",
      "- Use only programme-provided accounts and explicitly authorised targets.",
      "- Do not access other users' data, disrupt services, exfiltrate data, persist access or test outside written scope.",
      "- If permission is unclear, stop and request clarification.","","## Test matrix"]
    for area,action in checks:
        lines += [f"### {area}",f"- Action: {action}","- Result: NOT RUN","- Evidence: pending",""]
    lines += ["## Finding report template","### Summary","[One-sentence description - leave blank until a reproducible issue exists.]",
      "### Affected in-scope asset","[Exact asset and programme scope reference]","### Preconditions","[Authorised test account, role, environment and setup]",
      "### Reproduction steps","1. [Exact action]","2. [Exact action]","3. [Exact action]","### Expected result","[Documented expected behaviour]",
      "### Actual result","[Observed result - do not infer]","### Impact","[Demonstrable impact, bounded to evidence]",
      "### Evidence","[Redacted screenshots/logs; remove tokens, personal data and secrets]","### Suggested remediation","[Minimal defensive fix]",
      "","## Completion checklist","- [ ] Official programme and scope rechecked","- [ ] All actions permitted by programme rules",
      "- [ ] Results recorded accurately, including failures to reproduce","- [ ] Evidence redacted and reproducible",
      "- [ ] Report checked against disclosure and submission rules","","## Honest status",
      "Prepared work product only. Not proof of testing, a submitted report, an accepted finding or income."]
    return "\n".join(lines)

def _general_workpack(plan):
    return "\n".join([f"# Execution workpack: {plan.get('title') or 'Earning opportunity'}","",
      "> Automatically prepared draft; source and payout conditions may remain unverified.","","## Context",
      f"- Buyer / operator: {plan.get('buyer_or_operator') or 'Not established'}",
      f"- Problem / programme: {plan.get('problem_or_programme') or 'Not established'}",
      f"- Proposed deliverable: {plan.get('proposed_deliverable') or 'Not specified'}",
      f"- Official source lead: {plan.get('official_source_url') or 'Not supplied'}","","## Required verification",
      "- Confirm official operator and current availability.","- Confirm applicants in Bulgaria are eligible.",
      "- Confirm deliverable, acceptance criteria, deadline and submission route.",
      "- Confirm payout amount, currency, method, threshold and timing.",
      "- Confirm no deposit, paid upgrade or mandatory purchase is required.","","## Delivery plan",
      "1. Convert published requirements into a checklist.","2. Produce the smallest complete deliverable meeting those requirements.",
      "3. Validate factual claims, links, formatting and acceptance criteria.","4. Package the deliverable with a concise completion note.",
      "5. Submit only through an explicitly permitted route and record the actual submission reference.","","## Deliverable outline",
      "[Populate only from the buyer's actual requirements. Do not invent qualifications, completed work or personal claims.]",
      "","## Completion evidence","- Deliverable location: pending","- Validation performed: pending",
      "- Submission reference: pending","- Acceptance decision: pending","- Payout evidence: pending","","## Honest status",
      "Work plan only. No customer contact, submission, acceptance or payment is claimed."])

def prepare_for_task(task):
    """Create one reusable draft work product for a task; idempotent."""
    if not task: return None
    plan=task.get("plan") or {}
    blob=" ".join(str(plan.get(k) or "") for k in ("title","category","proposed_deliverable","problem_or_programme","buyer_or_operator")).lower()
    is_qa=any(w in blob for w in ("qa","quality assurance","software test","bug bounty","security test","crowdtest","testing"))
    kind="qa_test_workpack" if is_qa else "earning_delivery_workpack"
    content=_qa_workpack(plan) if is_qa else _general_workpack(plan)
    with db.conn() as c:
        row=c.execute("SELECT * FROM work_artifacts WHERE task_id=?",(int(task["id"]),)).fetchone()
        if row: return dict(row)
        cur=c.execute("""INSERT INTO work_artifacts(task_id,created_at,kind,title,content,state)
                         VALUES(?,?,?,?,?,'draft')""",
                      (int(task["id"]),db.now(),kind,str(plan.get("title") or "Earning workpack")[:200],content))
        return dict(c.execute("SELECT * FROM work_artifacts WHERE id=?",(cur.lastrowid,)).fetchone())

def get_artifact(task_id):
    with db.conn() as c:
        row=c.execute("SELECT * FROM work_artifacts WHERE task_id=?",(int(task_id),)).fetchone()
        return dict(row) if row else None

def list_artifacts():
    with db.conn() as c:
        return [dict(r) for r in c.execute("SELECT id,task_id,created_at,kind,title,state FROM work_artifacts ORDER BY id DESC LIMIT 100")]
