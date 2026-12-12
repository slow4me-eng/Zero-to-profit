import os,base64
from fastapi import FastAPI,Request,HTTPException
from fastapi.responses import HTMLResponse,JSONResponse
from pydantic import BaseModel
import uvicorn
from dotenv import load_dotenv
from . import db
from .worker import start,run_cycle
from . import execution, agents, workpacks
load_dotenv()
app=FastAPI(title="ZERO TO PROFIT")
class LedgerEntry(BaseModel):
    kind:str
    amount:float
    note:str
    verified:bool=False
class Outcome(BaseModel):
    outcome:str
class OpportunityVerification(BaseModel):
    official_source_url:str
    verification_notes:str
class TaskStatus(BaseModel):
    status:str
    note:str=""
class TaskDraft(BaseModel):
    subject:str
    body:str
class ExperimentEntry(BaseModel):
    opportunity_id:int
    hypothesis:str
    action:str
    success_metric:str
PAGE=r"""<!doctype html><html><head><meta name="viewport" content="width=device-width,initial-scale=1"><title>ZERO TO PROFIT</title>
<style>
:root{color-scheme:dark}*{box-sizing:border-box}body{margin:0;background:#0b1020;color:#eef2ff;font:15px system-ui}main{max-width:1100px;margin:auto;padding:22px}
h1{font-size:27px;margin:4px 0}.sub,.muted{color:#98a6c5}.grid{display:grid;grid-template-columns:repeat(3,1fr);gap:12px}
.card{background:#151e33;border:1px solid #263653;border-radius:14px;padding:16px;margin:12px 0;overflow-wrap:anywhere}
.metric{font-size:27px;font-weight:700;margin-top:8px}.section{font-size:19px;margin:0 0 10px}
.row{padding:12px 0;border-top:1px solid #293752}.tag{font-size:12px;color:#8fe0b3}.btn{background:#6d8cff;color:white;border:0;border-radius:9px;padding:10px 13px;font-weight:600}
input,select,textarea{background:#0c1427;color:white;border:1px solid #394968;border-radius:8px;padding:9px;max-width:100%}textarea{width:100%;min-height:110px}details{margin-top:10px}details summary{color:#a9bcff;cursor:pointer}.inline-form{display:grid;gap:8px;margin-top:10px}.feedback{color:#ffcf80;margin-top:8px}
form{display:flex;gap:8px;flex-wrap:wrap}.two{display:grid;grid-template-columns:1fr 1fr;gap:12px}
@media(max-width:700px){main{padding:14px}.grid{grid-template-columns:1fr 1fr}.two{grid-template-columns:1fr}.metric{font-size:22px}}
</style></head><body><main>
<h1>ZERO TO PROFIT</h1><div class="sub">SINGLE GOAL: earn the first €20, then compound verified profits · refreshes every 10 seconds</div>
<div class="grid">
<div class="card"><div class="muted">STATUS</div><div class="metric" id="status">…</div></div>
<div class="card"><div class="muted">RESEARCH CYCLES</div><div class="metric" id="cycles">0</div></div>
<div class="card"><div class="muted">VERIFIED INCOME</div><div class="metric" id="income">€0</div></div>
<div class="card"><div class="muted">VERIFIED NET</div><div class="metric" id="net">€0</div></div>
<div class="card"><div class="muted">FIRST EARNINGS MILESTONE</div><div class="metric" id="reserve">€0 / €20</div></div>
<div class="card"><div class="muted">AVAILABLE TO REINVEST</div><div class="metric" id="reinvest">€0</div></div>
</div>
<div class="two"><section class="card"><h2 class="section">Opportunity pipeline</h2><div id="opps"></div></section>
<section class="card"><h2 class="section">Agent activity / memory</h2><div id="events"></div></section></div>
<section class="card"><h2 class="section">Experiments & learning</h2><div id="experiments"></div></section>
<section class="card"><h2 class="section">Agent organism</h2><p class="muted">Persistent agent identity, specialist lineage and profit-gated reproduction. Wallet is intentionally unconnected until you choose to fund one.</p><div id="agents"></div></section>
<section class="card"><h2 class="section">Execution desk</h2><p class="muted">One mission: earn verified money and grow total net capital. No protected reserve or locked balance. Prefer fast, legitimate paid work; crypto rewards are optional and speculative. The agent prepares work; you approve external actions.</p><div id="tasks"></div></section>
<section class="card"><h2 class="section">Long-term memory</h2><div id="memory"></div></section>
<section class="card"><h2 class="section">Verified money ledger</h2><p class="muted">The first milestone is €20 in verified net earnings. All verified net earnings remain available capital - nothing is reserved or locked. Never record speculative token points as income.</p>
<form id="ledger"><select name="kind"><option value="income">Income</option><option value="cost">Cost</option></select><input name="amount" type="number" min="0.01" step="0.01" placeholder="EUR" required><input name="note" placeholder="What was it?" required><label><input type="checkbox" name="verified"> Verified</label><button class="btn">Record</button></form><div id="entries"></div><p class="muted">Only record money actually received. Keep evidence of payouts and fees.</p></section>
<section class="card"><h2 class="section">Self-improvement lab</h2><p class="muted">The agent records code improvement proposals for review. Live arbitrary code replacement is deliberately not enabled.</p><div id="code"></div></section>
<div class="muted">No earnings are implied by research reports. Hosting uptime and model API availability depend on your provider and plan.</div>
</main><script>
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
async function refresh(){let d=await(await fetch('/api/state')).json();let m=d.meta;
status.textContent=m.status||'unknown';cycles.textContent=m.cycles||'0';income.textContent='€'+Number(d.income).toFixed(2);net.textContent='€'+Number(d.net).toFixed(2);reserve.textContent='€'+Number(d.net).toFixed(2)+' / €20';reinvest.textContent='€'+Number(d.reinvestment_balance).toFixed(2);reinvest.textContent='€'+Number(d.reinvestment_balance).toFixed(2);
opps.innerHTML=d.opportunities.map(x=>`<div class="row"><b>${esc(x.title)}</b> <span class="tag">score ${x.score}/10</span><p>${esc(x.problem)}</p><p><b>Buyer:</b> ${esc(x.customer)}</p><p><b>Offer:</b> ${esc(x.offer)}</p><p><b>First step:</b> ${esc(x.first_step)}</p><p class="muted">The agent will automatically select and prepare the best sourced opportunity. No link needs to be pasted.</p></div>`).join('')||'Waiting for first cycle.';
events.innerHTML=d.events.map(x=>`<div class="row"><b>${esc(x.role)} · ${esc(x.title)}</b><p>${esc(x.body)}</p><small class="muted">${esc(x.ts)}</small></div>`).join('')||'No activity yet.';
experiments.innerHTML=d.experiments.map(x=>`<div class="row"><b>${esc(x.hypothesis)}</b><p>${esc(x.action)} · Metric: ${esc(x.success_metric)}</p>${esc(x.outcome)}</div>`).join('')||'Next experiments appear in activity feed.';
await refreshTasks();
await refreshAgents();
memory.textContent=(d.memory||[]).map(x=>x.category+': '+x.content).join(' | ')||'No saved memory yet.';
entries.innerHTML=d.ledger.map(x=>`<div class="row">${esc(x.kind)} €${Number(x.amount).toFixed(2)} · ${esc(x.note)} · ${x.verified?'verified':'unverified'}</div>`).join('');
code.innerHTML=d.code_proposals.map(x=>`<div class="row"><b>${esc(x.title)}</b><p>${esc(x.rationale)}</p><span class="tag">${esc(x.status)} · ${esc(x.test_result)}</span></div>`).join('')||'No code proposals yet.'}
document.getElementById('ledger').addEventListener('submit',async e=>{e.preventDefault();let f=new FormData(e.target);let r=await fetch('/api/ledger',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({kind:f.get('kind'),amount:Number(f.get('amount')),note:f.get('note'),verified:f.has('verified')})});let result=await r.json();if(!r.ok)alert(result.detail||'Ledger error');else e.target.reset();refresh()});
async function refreshAgents(){const r=await fetch("/api/agents");const d=await r.json();const a=d.agents||[];const gate=d.reproduction||{};document.getElementById("agents").innerHTML="<div class=\"row\"><b>Wallet:</b> Not connected - no funds at risk. <b>Reproduction:</b> "+(gate.eligible?"Eligible":"Not yet eligible")+"<p class=\"muted\">Verified growth capital: €"+Number(gate.verified_growth_capital_eur||0).toFixed(2)+" / €"+Number(gate.minimum_required_eur||0).toFixed(2)+" required before creating a child. Parent retains at least €"+Number(gate.parent_retained_minimum_eur||0).toFixed(2)+".</p></div>"+a.map(x=>"<div class=\"row\"><b>"+esc(x.id)+" · "+esc(x.role)+"</b><p>"+esc(x.mission)+"</p><small class=\"muted\">Generation "+x.reproduction_generation+" · Children "+x.children+" · Verified agent net €"+Number(x.verified_net_eur||0).toFixed(2)+" · Wallet "+esc(x.wallet_provider)+"</small></div>").join("");}
async function refreshTasks(){
 const r=await fetch('/api/execution/tasks');const t=(await r.json()).tasks||[];
 document.getElementById('tasks').innerHTML=t.map(x=>{
  const p=x.plan||{};let controls='';
  if(x.status==='discovered'){
   controls='<p><b>Verify this lead before preparation</b></p><label>Official source URL<input id="verifyurl'+x.id+'" value="'+esc(p.official_source_url||'')+'" placeholder="https://official-site.example" style="width:100%"></label><label>What you checked - active programme, Bulgaria eligibility, payout, costs and deadline<textarea id="verifynote'+x.id+'" placeholder="Describe what the official source confirms. At least 20 characters."></textarea></label><button class="btn" onclick="verifyAndPrepare('+x.id+')">Save verification and prepare work</button>';
  }else if(x.status==='prepared'){controls='<button class="btn" onclick="taskStatus('+x.id+',\'awaiting_user\')">Approve plan for submission</button>';}
  else if(x.status==='awaiting_user'){controls='<button class="btn" onclick="taskStatus('+x.id+',\'submitted\')">Mark submitted</button>';}
  else if(x.status==='submitted'){controls='<button class="btn" onclick="taskStatus('+x.id+',\'in_progress\')">Mark in progress</button>';}
  else if(x.status==='in_progress'){controls='<button class="btn" onclick="taskStatus('+x.id+',\'completed\')">Mark completed</button>';}
  else if(x.status==='completed'){controls='<button class="btn" onclick="taskStatus('+x.id+',\'paid\')">Mark paid - evidence required</button>';}
  return '<div class="row"><b>#'+x.id+' · '+esc(p.title)+'</b><p>Status: '+esc(x.status)+' · '+esc(x.status_note)+'</p><p><a href="'+esc(p.official_source_url)+'" target="_blank" rel="noopener">Open source selected by agent</a></p><p>'+esc(p.next_action||'Review the source and terms.')+'</p><ul>'+((p.checklist||[]).map(s=>'<li>'+esc(s)+'</li>').join(''))+'</ul>'+(p.draft?'<p><b>'+esc(p.draft.subject)+'</b></p><textarea id="draft'+x.id+'">'+esc(p.draft.body)+'</textarea>':'')+'<label>Evidence / status note<input id="note'+x.id+'" placeholder="Add proof or progress"></label><p>'+controls+'</p><div class="feedback" id="taskfeedback'+x.id+'"></div></div>';
 }).join('')||'The agent has not found a sourced earning lead yet. It will capture one automatically after research.';
}
async function verifyAndPrepare(id){
 const feedback=document.getElementById('taskfeedback'+id);feedback.textContent='Saving verification…';
 const official_source_url=document.getElementById('verifyurl'+id).value.trim();
 const verification_notes=document.getElementById('verifynote'+id).value.trim();
 let r=await fetch('/api/opportunities/'+id+'/verify',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({official_source_url,verification_notes})});
 let d=await r.json();if(!r.ok){feedback.textContent=d.detail||'Verification failed';return}
 r=await fetch('/api/opportunities/'+id+'/prepare',{method:'POST'});d=await r.json();
 if(!r.ok){feedback.textContent=d.detail||'Preparation failed';return}
 feedback.textContent='Verified and prepared for review.';await refreshTasks();
}
async function taskStatus(id,status){const note=document.getElementById('note'+id).value.trim();const feedback=document.getElementById('taskfeedback'+id);feedback.textContent='Saving…';if(status==='awaiting_user'){const draft=document.getElementById('draft'+id);const subject=draft?.previousElementSibling?.textContent||'Application / participation enquiry';const body=draft?.value||'';const saved=await fetch('/api/execution/tasks/'+id+'/draft',{method:'PATCH',headers:{'Content-Type':'application/json'},body:JSON.stringify({subject:subject,body:body})});const savedData=await saved.json();if(!saved.ok){feedback.textContent=savedData.detail||'Draft save failed';return}}const r=await fetch('/api/execution/tasks/'+id,{method:'PATCH',headers:{'Content-Type':'application/json'},body:JSON.stringify({status:status,note:note})});const d=await r.json();if(!r.ok){feedback.textContent=d.detail||'Update failed';return}feedback.textContent='Status saved.';await refresh()}
refresh();setInterval(refresh,10000);
</script></body></html>"""
@app.middleware("http")
async def auth(request:Request,call_next):
    password=os.getenv("DASHBOARD_PASSWORD","").strip()
    if os.getenv("RENDER") and not password and request.url.path != "/health":
        return JSONResponse({"detail":"Set DASHBOARD_PASSWORD before exposing this service"},503)
    if password and request.url.path not in ("/health",):
        h=request.headers.get("authorization","")
        good=False
        if h.startswith("Basic "):
            try: good=base64.b64decode(h[6:]).decode().split(":",1)[1]==password
            except Exception: pass
        if not good: return JSONResponse({"detail":"Dashboard password required"},401,headers={"WWW-Authenticate":'Basic realm="ZERO TO PROFIT"'})
    return await call_next(request)
@app.on_event("startup")
def startup(): db.init(); execution.init(); agents.init(); workpacks.init(); start()
@app.get("/",response_class=HTMLResponse)
def home(): return PAGE
@app.get("/health")
def health(): return {"ok":True}
@app.get("/api/state")
def state(): return db.snapshot()
@app.post("/api/ledger")
def ledger(x:LedgerEntry):
    if x.kind not in ("income","cost") or x.amount<=0: raise HTTPException(400,"Invalid ledger entry")
    try:
        result=db.record_financial_entry(x.kind,x.amount,x.note,x.verified)
    except ValueError as exc:
        raise HTTPException(400,str(exc))
    db.event('finance','Ledger entry',str(result))
    return {'ok':True,**result}
@app.post("/api/experiments")
def create_experiment(x:ExperimentEntry):
    state=db.snapshot()
    if not any(int(o["id"])==x.opportunity_id for o in state["opportunities"]):
        raise HTTPException(404,"Opportunity not found")
    if not all(v.strip() for v in (x.hypothesis,x.action,x.success_metric)):
        raise HTTPException(400,"All experiment fields are required")
    experiment_id=db.add_experiment(x.opportunity_id,x.hypothesis.strip(),x.action.strip(),x.success_metric.strip())
    db.event("experiment","Experiment created",f"#{experiment_id}: {x.hypothesis}")
    return {"ok":True,"id":experiment_id}
@app.post("/api/experiments/{experiment_id}/outcome")
def record_outcome(experiment_id:int,x:Outcome):
    outcome=x.outcome.strip()
    if not outcome: raise HTTPException(400,"Outcome cannot be empty")
    if len(outcome)>4000: raise HTTPException(400,"Outcome is too long")
    if not db.update_experiment_outcome(experiment_id,outcome):
        raise HTTPException(404,"Experiment not found")
    db.event("experiment","Experiment outcome recorded",f"#{experiment_id}: {outcome}")
    return {"ok":True}
@app.post("/api/run-cycle")
def trigger():
    result=run_cycle()
    if not result.get("ok"): raise HTTPException(409,result.get("reason","Cycle unavailable"))
    return result
def run(): uvicorn.run("app.main:app",host="0.0.0.0",port=int(os.getenv("PORT","8000")))


@app.get("/api/execution/tasks")
def execution_tasks():
    return {"tasks": execution.list_tasks()}

@app.post("/api/opportunities/{opportunity_id}/verify")
def verify_opportunity(opportunity_id:int,x:OpportunityVerification):
    try:
        result=execution.verify_opportunity(opportunity_id,x.official_source_url,x.verification_notes)
    except ValueError as exc:
        raise HTTPException(400,str(exc))
    if result is None: raise HTTPException(404,"Opportunity not found")
    db.event("execution","Opportunity marked verified",f"#{opportunity_id}: source and eligibility checked by owner")
    return {"ok":True,"verification":result}

@app.post("/api/opportunities/{opportunity_id}/prepare")
def prepare_opportunity(opportunity_id:int):
    try:
        result=execution.prepare_task(opportunity_id)
    except ValueError as exc:
        raise HTTPException(400,str(exc))
    if result is None: raise HTTPException(404,"Opportunity not found")
    db.event("execution","Execution task prepared",f"Task #{result['id']} prepared for opportunity #{opportunity_id}; awaiting owner review")
    return {"ok":True,"task":result}


@app.patch("/api/execution/tasks/{task_id}/draft")
def update_execution_draft(task_id:int,x:TaskDraft):
    try:
        result=execution.update_task_draft(task_id,x.subject,x.body)
    except ValueError as exc:
        raise HTTPException(400,str(exc))
    if result is None: raise HTTPException(404,"Execution task not found")
    db.event("execution","Task draft edited",f"Task #{task_id}: owner edited draft before approval")
    return {"ok":True,"task":result}

@app.patch("/api/execution/tasks/{task_id}")
def update_execution_task(task_id:int,x:TaskStatus):
    try:
        result=execution.update_task(task_id,x.status,x.note)
    except ValueError as exc:
        raise HTTPException(400,str(exc))
    if result is None: raise HTTPException(404,"Execution task not found")
    db.event("execution","Execution task updated",f"Task #{task_id} -> {x.status}: {x.note[:500]}")
    return {"ok":True,"task":result}


@app.get("/api/agents")
def agent_dashboard():
    return agents.dashboard_state()


@app.get("/api/execution/tasks/{task_id}/workpack")
def execution_workpack(task_id:int):
    artifact=workpacks.get_artifact(task_id)
    if artifact is None: raise HTTPException(404,"No work product has been prepared for this task")
    return {"ok":True,"artifact":artifact}
