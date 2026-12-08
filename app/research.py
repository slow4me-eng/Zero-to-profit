"""Optional live web research for legitimate earning opportunities.

Set TAVILY_API_KEY in the deployment environment to enable this module.
Search results are leads, not proof of legitimacy or guaranteed payouts.
"""
import json
import os
import urllib.request
import urllib.error

QUERIES = [
    "official crypto airdrop campaigns testnets points programs eligibility deadlines 2026",
    "official web3 bug bounty security bounty programs open submissions rewards",
    "official open source paid bounties issue rewards developer contributor",
    "remote freelance AI evaluation data annotation jobs accepting workers Bulgaria",
    "remote freelance gigs Bulgarian English translation transcription QA testing",
    "official grants hackathons competitions prize pools open applications individuals",
    "legitimate cashback referral rewards sign up bonuses terms Bulgaria EU",
    "public bug bounty vulnerability disclosure programs rewards scope rules",
    "remote paid research studies user testing platforms Bulgaria eligibility payout",
    "legitimate crypto ecosystem contributor programs ambassador grants paid tasks"
]

def search_opportunities():
    key = os.getenv("TAVILY_API_KEY", "").strip()
    if not key:
        return {"enabled": False, "note": "Live search is not configured. Add TAVILY_API_KEY to enable sourced opportunity discovery.", "results": []}
    try:
        payload = json.dumps({
            "api_key": key,
            "query": " OR ".join(QUERIES[:int(os.getenv("LIVE_SEARCH_QUERIES", "5"))]),
            "topic": "general",
            "search_depth": "advanced",
            "max_results": 12,
            "include_answer": False,
            "include_raw_content": False
        }).encode("utf-8")
        request = urllib.request.Request(
            "https://api.tavily.com/search",
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST"
        )
        with urllib.request.urlopen(request, timeout=25) as response:
            data = json.loads(response.read().decode("utf-8"))
        results = []
        for item in data.get("results", [])[:12]:
            results.append({
                "title": str(item.get("title", ""))[:250],
                "url": str(item.get("url", ""))[:1000],
                "content": str(item.get("content", ""))[:1800],
                "score": item.get("score")
            })
        return {"enabled": True, "results": results}
    except Exception as exc:
        return {"enabled": True, "error": f"{type(exc).__name__}: {exc}"[:500], "results": []}
