# Module: analytics/maritime/disruption_detection.py
# Purpose: Pure-Python economic & logistical maritime disruption classifier (no Streamlit imports).
#          Distinguishes Category 1 (Isolated Incidents: single vessel seizure, detention, collision),
#          Category 2 (Moderate Disruptions: draft/slot limits, congestion, localized warnings), and
#          Category 3 (Major Trade Disruptions: blockade, closure, transit halt, widespread rerouting).
#          Separates actual trade-flow disruption from geopolitical/security risk.
# Used by: analytics/maritime/chokepoint_status.py.

from datetime import datetime, timezone

from data_sources.maritime.maritime_advisories import AUTHORITY_TERMS

# EXPLICATION: Three-tier keyword taxonomy separating catastrophic shipping halts (Category 3)
# from operational friction (Category 2) and single-vessel enforcement events (Category 1).
# Category 3: Material operational or trade-flow interruption
MAJOR_TRADE_DISRUPTION_TERMS = (
    "blockade", "blocked", "closed", "closure", "halt", "halted", "suspend", "suspended",
    "no transit", "widespread rerouting", "diverting", "rerout", "reroute", "transits plunge",
    "transit collapse", "naval mine", "hit mine", "multiple tankers", "shipping halt",
    "effectively closed", "impassable",
)

# Category 2: Moderate operational friction / capacity limits / security watch
MODERATE_DISRUPTION_TERMS = (
    "draft restriction", "slot cut", "congestion", "delay", "queue", "waiting time",
    "restriction", "restricted", "slowdown", "reduced capacity", "backtrack",
    "advisory", "warning", "security alert", "missile", "drone", "attack", "strike",
)

# Category 1: Isolated vessel / enforcement incident (does NOT imply wider trade disruption)
ISOLATED_INCIDENT_TERMS = (
    "seized", "seizure", "detained", "shadow fleet", "arrested", "inspected",
    "collision", "mechanical", "technical", "single tanker", "one tanker",
)

# Recovery / normalization signals
RECOVERY_TERMS = (
    "reopen", "reopened", "resumed", "resume transit", "normal transit",
    "lifted", "cleared", "restored", "full capacity", "refloated",
)

# Trade/energy flow corroboration terms
TRADE_FLOW_TERMS = (
    "commercial shipping", "oil tanker", "tanker traffic", "lng", "crude",
    "shipping companies", "major carriers", "maersk", "msc", "hapag", "transits",
    "trade flow", "vlcc",
)


def _recency_weight(published_dt, ref_dt):
    """Decays article weight by age relative to ref_dt; incidents > 14 days old expire (0.0)."""
    if published_dt is None:
        return 0.45
    age_hours = max(0.0, (ref_dt - published_dt).total_seconds() / 3600.0)
    if age_hours <= 48.0:
        return 1.0
    if age_hours <= 168.0:
        return 0.65
    if age_hours <= 336.0:
        return 0.30
    return 0.0


def score_chokepoint_articles(cp, articles, ref_dt=None):
    """
    Classifies matched articles into Category 1 (ISOLATED), Category 2 (MODERATE),
    Category 3 (MAJOR_TRADE), or RECOVERY, returning separate scores for
    trade_disruption_score vs geopolitical_risk_score.
    """
    ref = ref_dt or datetime.now(timezone.utc)
    kws = [k.lower() for k in cp.get("keywords", [])]
    evidence = []
    major_sources = set()
    moderate_sources = set()
    trade_score = 0.0
    risk_score = 0.0
    recovery_signals = 0

    # EXPLICATION: Loop over fetched maritime headlines, match chokepoint keywords, apply 14-day recency
    # decay, and route Category 1/2/3/Recovery matches into independent trade vs risk scores.
    for art in articles or []:
        title = str(art.get("title", ""))
        summary = str(art.get("summary", ""))
        text = f"{title} {summary}".lower()
        if not any(k in text for k in kws):
            continue

        pub_dt = art.get("published_dt")
        weight = _recency_weight(pub_dt, ref)
        if weight <= 0.0:
            continue

        age_hours = round((ref - pub_dt).total_seconds() / 3600.0, 1) if pub_dt else None
        has_authority = any(term in text for term in AUTHORITY_TERMS)
        has_trade_flow = any(term in text for term in TRADE_FLOW_TERMS)
        is_recovery = any(term in text for term in RECOVERY_TERMS)
        is_major = any(term in text for term in MAJOR_TRADE_DISRUPTION_TERMS)
        is_moderate = any(term in text for term in MODERATE_DISRUPTION_TERMS)
        is_isolated = any(term in text for term in ISOLATED_INCIDENT_TERMS)

        if is_recovery and not any(w in text for w in ("blockade", "closed", "closure", "halted", "naval mine")):
            recovery_signals += 1
            trade_score -= 1.8 * weight
            category = "RECOVERY"
        elif is_major:
            # Isolated single-vessel seizure mentioned alongside generic words stays Category 1 unless trade-flow/blockade is confirmed
            if is_isolated and not any(w in text for w in ("blockade", "closed", "closure", "halted", "rerout", "diverting", "no transit", "naval mine")):
                risk_score += 1.2 * weight
                category = "ISOLATED"
            else:
                pts = 2.2 + (0.8 if has_authority else 0.0) + (0.6 if has_trade_flow else 0.0)
                trade_score += pts * weight
                risk_score += 2.0 * weight
                major_sources.add(art.get("source", art.get("feed_origin", "RSS")))
                category = "MAJOR_TRADE"
        elif is_moderate:
            trade_score += 0.85 * weight
            risk_score += (1.5 if has_authority else 1.1) * weight
            moderate_sources.add(art.get("source", art.get("feed_origin", "RSS")))
            category = "MODERATE"
        elif is_isolated:
            # Category 1: Isolated vessel seizure / detention / collision -> risk only, minimal trade weight
            risk_score += 1.0 * weight
            category = "ISOLATED"
        else:
            risk_score += 0.3 * weight
            category = "MENTION"

        evidence.append({
            "title": title,
            "source": art.get("source", "RSS"),
            "feed_origin": art.get("feed_origin", "RSS"),
            "published": pub_dt.strftime("%Y-%m-%d %H:%M UTC") if pub_dt else "Recent",
            "age_hours": age_hours,
            "severity": category,
            "link": art.get("link", ""),
        })

    return {
        "trade_score": round(max(0.0, trade_score), 2),
        "risk_score": round(max(0.0, risk_score), 2),
        "major_sources": sorted(major_sources),
        "moderate_sources": sorted(moderate_sources),
        "recovery_signals": recovery_signals,
        "evidence": evidence,
    }
