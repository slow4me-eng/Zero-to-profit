# ZERO TO PROFIT — autonomous earning agent foundation

A deployable FastAPI application that runs a scheduled AI research worker, stores
opportunities and experiments in SQLite, and exposes a mobile-friendly dashboard.

## What it does
- Runs four specialist perspectives (market scout, offer designer, growth analyst,
  skeptical reviewer) in one Gemini request per research cycle.
- Saves proposed opportunities, experiment hypotheses/actions/outcomes, agent
  activity, code-improvement proposals, and a manual revenue/cost ledger.
- Counts only ledger entries explicitly marked verified as actual income/cost.
- Supports manual cycle triggering with `POST /api/run-cycle`.

## Important limits
- It cannot guarantee income. AI-generated opportunities are hypotheses, not proof
  of demand, customer conversations, or sales.
- The worker does not browse the live web, contact prospects, send messages, spend
  money, invest funds, or execute transactions.
- Code-improvement suggestions are stored for human review. They are not executed
  or applied to the running application.
- A persistent Render disk requires a paid Render service plan. The included
  `starter` configuration provisions a 1 GB disk at `/app/data`.
- Hosting and Gemini API usage may incur charges. Set spending limits with providers.

## Quick start
Python 3.11+
1. Copy `.env.example` to `.env`.
2. Set `GEMINI_API_KEY` from Google AI Studio. Never commit `.env`.
3. Install dependencies: `pip install -r requirements.txt`.
4. Start: `python run.py`.
5. Visit `http://localhost:8000`.

Without a Gemini key, the worker records a clear configuration warning and does not
invent sample opportunities. Set `GEMINI_MODEL` to a model available to your API key;
the default is `gemini-2.5-flash`.

## Deploy to Render
1. Connect this repository to Render and use the included `render.yaml` Blueprint.
2. Enter `GEMINI_API_KEY` and a strong unique `DASHBOARD_PASSWORD` when prompted.
3. Review the selected service plan and persistent disk costs before confirming.
4. After deployment, check `/health` and then sign in to the dashboard.

The dashboard is protected by HTTP Basic Auth whenever `DASHBOARD_PASSWORD` is set.
The health endpoint remains public for the hosting provider's health check. Do not
deploy publicly without setting a strong dashboard password.

## API
- `GET /` — dashboard
- `GET /health` — health check
- `GET /api/state` — dashboard state\n- `GET /api/agents` — agent identities, lineage and reproduction readiness
- `POST /api/run-cycle` — trigger a research cycle
- `POST /api/experiments` — create an experiment for an opportunity
- `POST /api/experiments/{id}/outcome` — record an experiment outcome
- `POST /api/ledger` — record income or costs

## Data and secrets
SQLite data is stored in `/app/data/zero_to_profit.sqlite3` in Docker/Render.
Mount persistent storage at `/app/data` on other hosts too. Keep API keys,
dashboard passwords, database files, and `.env` out of Git.

## Agent-economy design and execution boundaries

The project borrows architectural patterns from established agent runtimes rather than copying an entire runtime into the production service. The current implementation remains a lightweight FastAPI/SQLite worker. The intended mapping is:

- **Conway Automaton:** study its durable heartbeat, explicit policy decisions, spend tracking, audit trail and separation of identity from wallet custody. Do not import its self-funding or replication assumptions as proof of profitability.
- **OpenHands:** evaluate its task execution and deliverable workflow for software/QA work; use isolated execution and human review rather than giving a research model unrestricted shell access.
- **Olas:** investigate agent-service discovery and marketplace workflows only after a service can demonstrate reliable delivery and payment.
- **x402 / ERC-8004 / AgentKit:** optional future payment and identity adapters. They are not required to earn the first euro and must remain disabled until a separately reviewed wallet and policy boundary exists.

### Opportunity ranking

\`app/opportunity_scoring.py\` applies a deterministic, explainable heuristic to research leads using source presence, Bulgaria/EU eligibility, stated upfront cost, payout clarity, payout timing and risk indicators. It is a prioritisation aid only: a high score never means a source, payout, eligibility or opportunity has been independently verified. Captured leads remain in the \`discovered\` state with explicit evidence gaps.

### Financial truth

Only verified ledger entries backed by payout evidence count as realised income. Agent runs, opportunity estimates, tokens, points, testnet balances and simulated wallets are not revenue. There is no protected reserve target. Wallet signing, spending, paid infrastructure, external contracts and financial transfers remain disabled pending explicit owner approval and an independently enforced policy layer.
