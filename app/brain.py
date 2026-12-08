"""Gemini-backed ZERO TO PROFIT brain.

One Gemini request per research cycle (instead of four specialist calls plus a
synthesis call). This materially reduces free-tier quota pressure.
"""
from __future__ import annotations

import json
import os
import re
from typing import Any

from google import genai
from google.genai import types

ROLES = {
    "market_scout": "Scout every legitimate way to earn: airdrops, testnets, freelance gigs, bug bounties, grants, paid research, contests, cashback, rewards, open-source bounties, arbitrage and services. Find current, verifiable opportunities.",
    "offer_designer": "Evaluate qualification, application, claim or delivery steps; calculate costs, time, payout conditions and realistic net return.",
    "growth_analyst": "Find official application routes, campaign pages, eligibility rules, deadlines, payout methods and legitimate participation steps.",
    "skeptical_reviewer": "Verify official sources; detect scams, fake campaigns, geographic restrictions, hidden costs, sybil rules, wallet risks and payout uncertainty.",
}

RULES = """You are ZERO TO PROFIT, an autonomous business-research agent starting with exactly €0.
Your primary mission is to discover and rank ANY legitimate, realistic way for the owner to generate money. Do not assume the answer must be an online business. Explore freelance contracts, short gigs, AI evaluation, translation, paid studies, user testing, bug bounties, open-source paid issues, crypto airdrops, testnets, ecosystem grants, hackathons, competitions, referral/cashback rewards, unused-asset recovery and other lawful opportunities. Generate ideas independently; do not wait for the owner to suggest categories.
Prefer opportunities open to a person in Bulgaria/EU, with low or zero upfront cost and a credible route to payment. Separate guaranteed pay for accepted work from speculative rewards and possible future token distributions. Never call points, testnet tokens or unconfirmed airdrops cash. Never advise sybil farming, fake identities, wash trading, spam, multi-account abuse, evading eligibility rules, or unlawful exploitation. For crypto, never request seed phrases or recommend blind signatures or unlimited approvals.
Never claim money was earned unless a verified ledger entry exists. Prioritise growing the initial capital. While the protected reserve is below €100, verified available funds are growth capital and may be proposed for owner-approved investments; do not lock away small early earnings. As soon as the combined available verified cash reaches €100, lock exactly €100 as the protected reserve and leave any amount above €100 as reinvestment capital. Once funded, never spend or risk any part of that €100 reserve; only the surplus reinvestment balance is deployable. If available capital has not yet reached €100, never propose spending more than the recorded growth balance. Never treat speculative rewards as cash, and never execute payments or transactions. Spending requires owner approval. Cite URLs from supplied live search results; do not invent sources, deadlines, payouts or eligibility. Clearly label assumptions and unknowns."""


def _api_key() -> str:
    # Keep compatibility with the existing Render environment variable while
    # also supporting the clearer Gemini-specific name.
    return (os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY") or os.getenv("OPENAI_API_KEY") or "").strip()


def _model() -> str:
    return (os.getenv("GEMINI_MODEL") or os.getenv("OPENAI_MODEL") or "gemini-2.5-flash").strip()


def _fallback(reason: str) -> dict[str, Any]:
    reports = []
    for role in ROLES:
        reports.append((role, {"report": reason, "ideas": []}))
    return {
        "reports": reports,
        "synthesis": {
            "summary": reason,
            "next_experiment": "Wait for the model quota/service to recover, then run one consolidated research cycle.",
            "hypothesis": "A narrowly scoped service can solve a real problem for a reachable buyer.",
            "success_metric": "One qualified reply or one paid pilot, verified outside this dashboard.",
        },
    }


def _extract_json(text: str) -> dict[str, Any]:
    text = (text or "").strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text, flags=re.I)
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        start, end = text.find("{"), text.rfind("}")
        if start < 0 or end <= start:
            raise ValueError("Gemini returned no valid JSON object")
        data = json.loads(text[start:end + 1])
    if not isinstance(data, dict):
        raise ValueError("Gemini response was not a JSON object")
    return data


def _normalise(data: dict[str, Any]) -> dict[str, Any]:
    raw_roles = data.get("reports", {})
    reports = []
    for role in ROLES:
        item = raw_roles.get(role, {}) if isinstance(raw_roles, dict) else {}
        if not isinstance(item, dict):
            item = {"report": str(item)}
        ideas = item.get("ideas", [])
        if not isinstance(ideas, list):
            ideas = []
        clean_ideas = []
        for idea in ideas[:5]:
            if not isinstance(idea, dict) or not idea.get("title"):
                continue
            clean_ideas.append({
                "title": str(idea.get("title", ""))[:180],
                "customer": str(idea.get("customer", ""))[:500],
                "problem": str(idea.get("problem", ""))[:1000],
                "offer": str(idea.get("offer", ""))[:1000],
                "first_step": str(idea.get("first_step", ""))[:1000],
                "category": str(idea.get("category", "other"))[:40],
                "earning_mechanism": str(idea.get("earning_mechanism", ""))[:1000],
                "estimated_payout": str(idea.get("estimated_payout", "unknown"))[:300],
                "upfront_cost": str(idea.get("upfront_cost", "unknown"))[:300],
                "time_to_first_payout": str(idea.get("time_to_first_payout", "unknown"))[:300],
                "eligibility": str(idea.get("eligibility", "verify"))[:700],
                "risk": str(idea.get("risk", "unknown"))[:700],
                "source_urls": idea.get("source_urls", [])[:5] if isinstance(idea.get("source_urls", []), list) else [],
                "score": max(1, min(10, int(idea.get("score", 5)))),
            })
        reports.append((role, {"report": str(item.get("report", "No report returned.")), "ideas": clean_ideas}))
    synthesis = data.get("synthesis", {})
    if not isinstance(synthesis, dict):
        synthesis = {}
    result = {
        "reports": reports,
        "synthesis": {
            "summary": str(synthesis.get("summary", "Research cycle completed.")),
            "next_experiment": str(synthesis.get("next_experiment", "Validate the highest-scoring opportunity with real prospects.")),
            "hypothesis": str(synthesis.get("hypothesis", "A specific offer can solve a real buyer problem.")),
            "success_metric": str(synthesis.get("success_metric", "One qualified reply or paid pilot.")),
        },
    }
    ci = synthesis.get("code_improvement")
    if isinstance(ci, dict) and ci.get("title"):
        result["synthesis"]["code_improvement"] = {
            "title": str(ci.get("title", ""))[:180],
            "rationale": str(ci.get("rationale", ""))[:2000],
            "patch": str(ci.get("patch", ""))[:5000],
        }
    return result


def orchestrate(state: dict[str, Any], live_research: dict[str, Any] | None = None) -> dict[str, Any]:
    key = _api_key()
    if not key:
        return _fallback("AI is not configured. Add a Gemini API key in Render environment variables.")

    history = json.dumps(state.get("events", [])[:12], ensure_ascii=False, default=str)
    durable_memory = json.dumps(state.get("memory", [])[:30], ensure_ascii=False, default=str)
    experiments = json.dumps(state.get("experiments", [])[:20], ensure_ascii=False, default=str)
    opportunities = json.dumps(state.get("opportunities", [])[:20], ensure_ascii=False, default=str)
    finance = {"verified_income_eur": state.get("income", 0), "verified_costs_eur": state.get("costs", 0), "verified_net_eur": state.get("net", 0), "protected_reserve_eur": state.get("reserve_balance", 0), "reserve_target_eur": state.get("reserve_target", 100), "available_reinvestment_eur": state.get("reinvestment_balance", 0), "ledger": state.get("ledger", [])[:10]}
    live_sources = json.dumps(live_research or {"enabled": False, "results": []}, ensure_ascii=False, default=str)
    prompt = f"""{RULES}

You must perform the following four specialist perspectives in ONE response:
{json.dumps(ROLES, ensure_ascii=False)}

Recent activity (short-term):
{history[:7000]}

Persistent memory (saved to durable storage):
{durable_memory[:9000]}

Prior experiments and their recorded outcomes:
{experiments[:7000]}

Current opportunity pipeline:
{opportunities[:7000]}

Verified financial reality and capital allocation (EUR; the €100 reserve is untouchable):
{json.dumps(finance, ensure_ascii=False, default=str)}

Live web search results; snippets are leads, verify official terms before recommending action:
{live_sources[:18000]}

Research across all earning methods, not just creating a business. Use live search results when available. Rank candidates from immediate paid freelance/work, AI/data tasks, crypto airdrops/testnets, bug bounties/open-source bounties, grants/competitions, and rewards/cashback/other overlooked opportunities. Do not force weak ideas to fill categories.
Prioritise opportunities open to Bulgaria/EU and requiring little or no upfront capital.\nOptimise for the first real paying customer, not impressive-sounding business concepts. For each opportunity specify a narrow buyer, painful problem, deliverable, plausible starter price in EUR (clearly labelled as an assumption), and a first-customer acquisition route that does not require spam or paid advertising. Prefer services that can be pre-sold or delivered manually before building software, buyers the owner can realistically contact, short sales cycles, repeat demand, and work completable in 1-3 days. Reject ideas with no clear buyer or route to reach them. Avoid near-duplicates. Use prior experiment outcomes: do not repeat failed tests without a meaningful change; if a test worked, propose the next measurable step. Never claim to have contacted customers, opened or independently verified a website, built products, or earned revenue unless that action actually occurred. Treat search snippets as preliminary evidence and clearly state what still needs checking. Your output is research and proposals only; the human must perform external actions and record outcomes. Recommend reinvestment only from available_reinvestment_eur, never from the protected reserve.
Return ONLY valid JSON with this exact structure:
{{
  "reports": {{
    "market_scout": {{"report": "...", "ideas": [{{"title":"...","customer":"...","problem":"...","offer":"...","first_step":"...","score":1,"category":"freelance|airdrop|bug_bounty|grant|reward|other","earning_mechanism":"...","estimated_payout":"...","upfront_cost":"...","time_to_first_payout":"...","eligibility":"...","risk":"...","source_urls":["https://official-source.example"]}}]}},
    "offer_designer": {{"report": "...", "ideas": []}},
    "growth_analyst": {{"report": "...", "ideas": []}},
    "skeptical_reviewer": {{"report": "...", "ideas": []}}
  }},
  "synthesis": {{"summary":"...","next_experiment":"...","hypothesis":"...","success_metric":"...","code_improvement":{{"title":"...","rationale":"...","patch":"..."}}}}
}}
Use no more than 2 ideas per role. Do not repeat the same idea across roles. Omit code_improvement if there is no concrete, safe improvement.
"""
    try:
        # Gemini can return transient 503 capacity errors even when the key and
        # request are valid. Configure bounded exponential retries and a longer
        # timeout so one temporary capacity spike does not waste the whole cycle.
        retry_options = types.HttpRetryOptions(
            initial_delay=2.0,
            attempts=5,
            exp_base=2.0,
            max_delay=30.0,
            jitter=1.0,
            http_status_codes=[408, 429, 500, 502, 503, 504],
        )
        client = genai.Client(
            api_key=key,
            http_options=types.HttpOptions(
                timeout=120_000,
                retry_options=retry_options,
            ),
        )
        response = client.models.generate_content(
            model=_model(),
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                temperature=0.7,
            ),
        )
        return _normalise(_extract_json(response.text or ""))
    except Exception as exc:
        message = f"{type(exc).__name__}: {exc}"
        lowered = message.lower()
        if any(token in lowered for token in ("429", "resource_exhausted", "quota", "rate limit")):
            reason = "Gemini quota/rate limit reached. AI research is paused to avoid repeated failed requests. Check your Google AI Studio quota or wait for its reset. Details: " + message[:900]
        elif any(token in lowered for token in ("503", "unavailable", "overloaded")):
            reason = "Gemini is temporarily unavailable/overloaded. This cycle was safely skipped; the next scheduled cycle can retry. Details: " + message[:900]
        else:
            reason = "Gemini request failed. Check the model name, API key and Render logs. Details: " + message[:900]
        return _fallback(reason)

