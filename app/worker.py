import os, threading, time, json
from dotenv import load_dotenv
from . import db
from .brain import orchestrate
from .research import search_opportunities
from . import execution, agents, workpacks

load_dotenv()
_cycle_lock = threading.Lock()

def run_cycle():
    # Keep manual and scheduled runs from overlapping or consuming quota twice.
    if not _cycle_lock.acquire(blocking=False):
        db.event("system", "Cycle skipped", "A research cycle is already running.")
        return {"ok": False, "reason": "cycle_already_running"}
    try:
        started = time.time()
        try:
            db.backup_if_due()
        except Exception as backup_error:
            # Backups must never prevent an otherwise healthy research cycle.
            db.event("system", "Database backup failed", f"{type(backup_error).__name__}: {backup_error}"[:1000])
            db.meta("last_backup_error_at", db.now())
        db.meta("worker_last_started_at", db.now())
        db.meta("worker_heartbeat_at", db.now())
        state = db.snapshot()
        live_research = search_opportunities()
        db.event('research', 'Live opportunity scan', json.dumps(live_research, ensure_ascii=False)[:12000])
        result = orchestrate(state, live_research)
        failed = False
        for role, data in result["reports"]:
            body = data.get("report", "")
            lowered = body.lower()
            if any(token in lowered for token in ("quota/rate limit", "temporarily unavailable", "request failed", "ai is not configured", "gemini is unavailable", "model is unavailable")):
                failed = True
            ideas = data.get("ideas", [])
            db.event(role, "Specialist research", body + "\n" + json.dumps(ideas, ensure_ascii=False))
            for idea in ideas[:int(os.getenv("MAX_OPPORTUNITIES", "5"))]:
                if idea.get("title"):
                    enriched = dict(idea)
                    details = ["Category: " + str(idea.get("category", "other")), "Payout: " + str(idea.get("estimated_payout", "unknown")), "Upfront cost: " + str(idea.get("upfront_cost", "unknown")), "Time to payout: " + str(idea.get("time_to_first_payout", "unknown")), "Eligibility: " + str(idea.get("eligibility", "verify")), "Risk: " + str(idea.get("risk", "unknown")), "Sources: " + ", ".join(idea.get("source_urls", [])[:5])]
                    enriched["offer"] = str(idea.get("offer", "")) + "\n" + " | ".join(details)
                    enriched["first_step"] = str(idea.get("first_step", ""))
                    opp_id = db.add_opp(enriched)
                    db.remember("opportunity", json.dumps({
                        "id": opp_id, "title": idea.get("title"), "buyer": idea.get("customer"),
                        "problem": idea.get("problem"), "offer": idea.get("offer"),
                        "score": idea.get("score")
                    }, ensure_ascii=False), importance=int(idea.get("score", 5)))

        # Preserve useful Tavily discoveries even when Gemini is unavailable.
        # These are deliberately low-scored leads, not verified opportunities:
        # the owner must check the official source, eligibility and payout.
        if failed and live_research.get("enabled"):
            saved_leads = 0
            for item in live_research.get("results", []):
                if saved_leads >= int(os.getenv("MAX_OPPORTUNITIES", "5")):
                    break
                title = str(item.get("title", "")).strip()
                url = str(item.get("url", "")).strip()
                snippet = str(item.get("content", "")).strip()
                if not title or not url.startswith("https://"):
                    continue
                lead = {
                    "title": "Unverified research lead: " + title[:145],
                    "customer": "Not established - identify the actual programme operator or paying buyer.",
                    "problem": snippet[:900] or "Search result found; source content needs manual verification.",
                    "offer": "Preliminary lead only. No payout, eligibility or active status has been verified.",
                    "first_step": "Open the source, confirm it is official and current, then verify Bulgaria/EU eligibility, payout conditions, deadlines and any costs before acting. Source: " + url,
                    "score": 2,
                }
                db.add_opp(lead)
                db.remember("unverified_research_lead", json.dumps({
                    "title": title[:180], "url": url, "query": item.get("query", ""),
                    "note": "Captured without AI validation because the model was unavailable."
                }, ensure_ascii=False), importance=3)
                saved_leads += 1
            if saved_leads:
                db.event("research", "Saved unverified leads without AI",
                         f"Saved {saved_leads} low-confidence leads from live search. Verify official terms manually; no payout or eligibility is confirmed.")

        synthesis = result.get("synthesis", {})
        summary = synthesis.get("summary", "")
        next_action = synthesis.get("next_experiment", "")
        hypothesis = synthesis.get("hypothesis", "")
        metric = synthesis.get("success_metric", "")
        db.event("director", "Cycle synthesis", summary)

        # These notes are durable memory, not just a short rolling event log.
        if summary:
            db.remember("cycle_learning", summary, importance=7)
        if next_action:
            db.remember("next_action", next_action, importance=9)
            db.event("director", "Next experiment proposed",
                     next_action + "\nHypothesis: " + hypothesis + "\nMetric: " + metric)
            # Attach the test to the best-scoring opportunity that has no
            # pending experiment, rather than blindly repeating the latest row.
            with db.conn() as c:
                candidate = c.execute("""
                    SELECT o.id FROM opportunities o
                    WHERE NOT EXISTS (
                      SELECT 1 FROM experiments e
                      WHERE e.opportunity_id=o.id AND e.outcome='pending'
                    )
                    ORDER BY o.score DESC,o.id DESC LIMIT 1
                """).fetchone()
            if candidate and not failed:
                experiment_id = db.add_experiment(
                    candidate["id"],
                    hypothesis or "A reachable buyer will confirm this problem is worth paying to solve.",
                    next_action,
                    metric or "At least one qualified buyer response or paid pilot, recorded honestly."
                )
                db.remember("active_experiment", json.dumps({
                    "id": experiment_id, "opportunity_id": candidate["id"],
                    "hypothesis": hypothesis, "action": next_action, "metric": metric
                }, ensure_ascii=False), importance=10)

        # Every cycle ranks sourced opportunities and captures the strongest safe lead for review.
        # This is automatic discovery and preparation, not external submission or payout verification.
        try:
            task = execution.auto_prepare_best_task()
            if task:
                artifact = workpacks.prepare_for_task(task)
                if artifact:
                    db.event("execution", "Autonomous work product prepared",
                             "Task #{}: created {} draft #{}. No external testing or submission is claimed.".format(task['id'], artifact['kind'], artifact['id']))
                db.event("execution", "Ranked next earning lead",
                         f"Task #{task['id']}: {task['plan']['title']}. Ranking is heuristic; source, eligibility and payout remain unverified.")
        except Exception as execution_error:
            db.event("execution", "Automatic task preparation failed", f"{type(execution_error).__name__}: {execution_error}"[:1000])

        ci = synthesis.get("code_improvement", {})
        if ci.get("title"):
            with db.conn() as c:
                c.execute("INSERT INTO code_proposals(ts,title,rationale,patch) VALUES(?,?,?,?)",
                          (db.now(), ci["title"], ci.get("rationale", ""), ci.get("patch", "")))

        cycle = int(db.snapshot()["meta"].get("cycles", "0")) + 1
        db.meta("cycles", cycle)
        db.meta("status", "ai_limited" if failed else "running")
        db.meta("worker_last_success_at", db.now())
        db.meta("worker_last_error", "")
        db.meta("worker_last_duration_seconds", round(time.time() - started, 2))
        db.meta("worker_heartbeat_at", db.now())
        # Research activity is not revenue and is never counted as verified profit.
        try:
            agents.record_run("root", summary or "Completed earning-strategy cycle; no verified payout recorded.",
                              outcome="completed", revenue_eur=0, cost_eur=0, evidence="")
            gate = agents.reproduction_readiness()
            if gate["eligible"]:
                child = agents.reproduce("paid_work_scout")
                db.event("agents", "Profitable agent reproduced",
                         f"Created virtual child {child['id']} with €{child['startup_budget_eur']:.2f} earmarked budget. No wallet or transfer was created.")
        except Exception as agent_error:
            db.event("agents", "Agent economy update failed", f"{type(agent_error).__name__}: {agent_error}"[:1000])
        db.remember("system_state", f"Last completed research cycle: {cycle}; status: {'ai_limited' if failed else 'running'}.", importance=4)
        return {"ok": True, "cycle": cycle, "ai_limited": failed}
    finally:
        _cycle_lock.release()

def loop():
    db.meta("status", "running")
    while True:
        try:
            run_cycle()
        except Exception as exc:
            detail = f"{type(exc).__name__}: {exc}"[:1200]
            db.event("system", "Worker error", detail)
            db.meta("status", "error")
            db.meta("worker_last_error", detail)
            db.meta("worker_last_error_at", db.now())
            db.meta("worker_heartbeat_at", db.now())
        time.sleep(max(5, int(os.getenv("CYCLE_MINUTES", "30"))) * 60)

def start():
    # Avoid accidentally starting two worker threads in the same process.
    global _worker_started
    if _worker_started:
        return
    _worker_started = True
    threading.Thread(target=loop, daemon=True, name="zero-to-profit-worker").start()

_worker_started = False
