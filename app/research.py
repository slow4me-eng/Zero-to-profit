"""Optional live web research for legitimate earning opportunities."""
import json
import os
import urllib.request
import time

QUERIES = [
    "official crypto airdrop testnet points campaign eligibility deadline 2026",
    "official web3 bug bounty security bounty open submissions rewards",
    "remote freelance AI evaluation data annotation jobs Bulgaria",
    "remote freelance Bulgarian English translation transcription QA testing",
    "official grants hackathons competitions prize pools individual applicants",
    "legitimate cashback referral rewards signup bonuses Bulgaria EU terms",
    "open source paid bounties contributor programs grants",
    "paid research studies user testing platforms Bulgaria eligibility payout"
]

def search_opportunities():
    key = os.getenv("TAVILY_API_KEY", "").strip()
    if not key:
        return {"enabled": False, "note": "Set TAVILY_API_KEY to enable sourced live discovery.", "results": []}
    results, seen = [], set()
    limit = max(1, min(8, int(os.getenv("LIVE_SEARCH_QUERIES", "5"))))
    for query in QUERIES[:limit]:
        try:
            payload = json.dumps({
                "api_key": key, "query": query, "topic": "general",
                "search_depth": "basic", "max_results": 4,
                "include_answer": False, "include_raw_content": False
            }).encode("utf-8")
            request = urllib.request.Request(
                "https://api.tavily.com/search", data=payload,
                headers={"Content-Type": "application/json"}, method="POST"
            )
            data = None
            last_error = None
            for attempt in range(3):
                try:
                    with urllib.request.urlopen(request, timeout=20) as response:
                        data = json.loads(response.read().decode("utf-8"))
                    break
                except Exception as exc:
                    last_error = exc
                    if attempt < 2:
                        time.sleep(1.5 * (2 ** attempt))
            if data is None:
                raise last_error or RuntimeError("Search request failed")
            for item in data.get("results", []):
                url = str(item.get("url", ""))[:1000]
                if not url.startswith("https://") or url in seen:
                    continue
                seen.add(url)
                results.append({
                    "query": query,
                    "title": str(item.get("title", ""))[:250],
                    "url": url,
                    "content": str(item.get("content", ""))[:1600]
                })
        except Exception as exc:
            results.append({"query": query, "error": f"{type(exc).__name__}: {exc}"[:300]})
    return {"enabled": True, "results": results,
            "result_count": sum(1 for item in results if item.get("url")),
            "query_count": limit,
            "failed_queries": sum(1 for item in results if item.get("error"))}
