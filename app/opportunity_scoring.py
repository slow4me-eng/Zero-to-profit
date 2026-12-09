"""Deterministic, explainable prioritisation for researched earning leads.

This is a ranking heuristic, not proof of eligibility, payout, legitimacy or demand.
All external terms must still be checked against the official source.
"""
import re
from urllib.parse import urlparse


def _field(text, label):
    match = re.search(r"(?:^|\|)\s*" + re.escape(label) + r"\s*:\s*([^|\n]+)", str(text or ""), re.I)
    return match.group(1).strip() if match else ""


def _has_url(text):
    for candidate in re.findall(r"https://[^\s|]+", str(text or ""), re.I):
        try:
            parsed = urlparse(candidate.rstrip(".,);]<>"))
            if parsed.hostname and not parsed.username and not parsed.password:
                return True
        except ValueError:
            pass
    return False


def score_opportunity(opportunity):
    """Return a bounded score, reasons and evidence gaps for an opportunity row."""
    offer = str(opportunity.get("offer") or "")
    first_step = str(opportunity.get("first_step") or "")
    combined = " ".join((offer, first_step, str(opportunity.get("problem") or ""))).lower()
    score = max(0, min(10, int(opportunity.get("score") or 0))) * 3
    reasons, gaps = [], []
    hard_exclusion = False

    if _has_url(combined):
        score += 12
        reasons.append("contains an HTTPS source lead")
    else:
        score -= 25
        gaps.append("no HTTPS source URL")

    eligibility = _field(offer, "Eligibility").lower()
    if any(term in eligibility for term in ("bulgaria", "european union", "eu-wide", "worldwide", "global")):
        score += 18
        reasons.append("research text mentions Bulgaria/EU or broad eligibility")
    elif any(term in eligibility for term in ("not eligible", "excluded", "unavailable in bulgaria")):
        score -= 80
        hard_exclusion = True
        gaps.append("research text indicates geographic exclusion")
    else:
        score -= 8
        gaps.append("Bulgaria/EU eligibility not established")

    upfront = _field(offer, "Upfront cost").lower()
    if re.search(r"\\b(?:0+(?:[.,]0+)?|zero|none|no fee|free)\\b", upfront):
        score += 15
        reasons.append("research text suggests no upfront cost")
    elif upfront:
        amounts = re.findall(r"(?:€|eur\s*)(\d+(?:[.,]\d+)?)", upfront)
        if amounts:
            amount = float(amounts[0].replace(",", "."))
            score -= min(45, 15 + amount * 3)
            gaps.append("upfront cost disclosed; owner approval required")
        else:
            score -= 12
            gaps.append("upfront cost needs clarification")
    else:
        score -= 8
        gaps.append("upfront cost unknown")

    payout = _field(offer, "Payout").lower()
    if payout and any(term in payout for term in ("unknown", "not confirmed", "variable", "token", "points")):
        score -= 12
        gaps.append("cash payout or conversion is uncertain")
    elif payout and re.search(r"(?:€|eur)", payout):
        score += 8
        reasons.append("payout amount is described in EUR (not independently verified)")
    else:
        score -= 5
        gaps.append("payout amount/currency unclear")

    timing = _field(offer, "Time to payout").lower()
    if any(term in timing for term in ("same day", "24 hour", "1 day", "2 days", "3 days", "immediate")):
        score += 10
        reasons.append("research text suggests a short payout window")
    elif any(term in timing for term in ("month", "90 day", "60 day", "long")):
        score -= 8
        gaps.append("long payout timeline")
    else:
        score -= 3
        gaps.append("time to payout unknown")

    risk = _field(offer, "Risk").lower()
    if any(term in risk for term in ("high", "wallet", "deposit", "speculative", "sybil", "scam")):
        score -= 18
        gaps.append("risk indicators need careful review")
    elif any(term in risk for term in ("low", "minimal")):
        score += 5
        reasons.append("research text describes low risk (not independently verified)")
    else:
        gaps.append("risk level unknown")

    if any(term in combined for term in ("pay to unlock", "guaranteed profit", "send your seed phrase", "connect wallet to claim")):
        score -= 100
        hard_exclusion = True
        gaps.append("contains a high-risk payment or wallet red flag")

    return {
        "score": max(-100, min(100, int(score))),
        "reasons": reasons,
        "gaps": gaps,
        "is_excluded": hard_exclusion or score <= -50,
        "is_verified": False,
    }
