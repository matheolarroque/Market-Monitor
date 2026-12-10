# Module: analytics/maritime/chokepoint_status.py
# Purpose: Central Maritime Chokepoint Status Engine (pure Python, zero Streamlit imports).
#          Separates actual trade-flow disruption (GREEN vs RED) from geopolitical risk
#          (Low / Moderate / Elevated / High / Critical). Never invents traffic percentages
#          or vessel counts when AIS is unavailable.
# Used by: windows/commodities/oil_intelligence.py, windows/home/home.py.

from datetime import datetime, timezone

from analytics.maritime.disruption_detection import score_chokepoint_articles
from data_sources.maritime.maritime_advisories import CHOKEPOINT_REGISTRY

# Baseline geopolitical sensitivity for corridors with persistent historical tensions
_CORRIDOR_RISK_FLOOR = {
    "Strait of Hormuz": "Elevated",
    "Bab el-Mandeb": "High",
    "Suez Canal": "Elevated",
    "Turkish Straits": "Moderate",
    "Danish Straits": "Moderate",
}


def _classify_geopolitical_risk(cp_name, risk_score, is_red):
    """Independently classifies geopolitical/security risk without conflating it with trade status."""
    if is_red and risk_score >= 4.0:
        return "Critical"
    if is_red or risk_score >= 2.5:
        return "High"
    if risk_score >= 1.2:
        return "Elevated"
    floor = _CORRIDOR_RISK_FLOOR.get(cp_name, "Low")
    if risk_score >= 0.6 and floor == "Low":
        return "Moderate"
    return floor


def evaluate_chokepoint(cp, articles, active_sources, failed_sources=None, ref_dt=None):
    """
    Evaluates a single chokepoint dict from CHOKEPOINT_REGISTRY and returns a structured
    status object (strictly 'GREEN' or 'RED', separating traffic status from geopolitical risk).
    """
    now_dt = ref_dt or datetime.now(timezone.utc)
    now_str = now_dt.strftime("%Y-%m-%d %H:%M UTC")
    now_hm = now_dt.strftime("%H:%M UTC")
    active = list(active_sources or [])
    failed = list(failed_sources or [])

    scored = score_chokepoint_articles(cp, articles, ref_dt=now_dt)
    trade_score = scored["trade_score"]
    risk_score = scored["risk_score"]
    major_sources = scored["major_sources"]
    moderate_sources = scored["moderate_sources"]
    evidence = scored["evidence"]

    # Qualitative feed-coverage confidence (never fabricated numeric precision)
    if len(active) >= 3:
        conf_label = "High"
    elif len(active) >= 1:
        conf_label = "Moderate"
    else:
        conf_label = "Low"

    # EXPLICATION: Strict separation between trade disruption (RED requires major Category 3 collapse
    # >= 4.0 or >= 2 independent sources) and geopolitical risk floor (e.g. Hormuz stays GREEN for normal
    # commercial transit while retaining Elevated geopolitical risk).
    is_major_red = bool(active) and (trade_score >= 4.0 or len(major_sources) >= 2)

    if not active:
        status = "GREEN"
        traffic_status = "Normal"
        trade_impact = "Unavailable"
        traffic_trend = "Unavailable (Feeds offline)"
        geopolitical_risk = _CORRIDOR_RISK_FLOOR.get(cp["name"], "Moderate")
        reason = f"Live maritime feeds offline ({', '.join(failed) or 'network error'}); no confirmed trade interruption."
        primary_src = f"Fallback ({cp.get('authority', 'EIA baseline')})"
    elif is_major_red:
        status = "RED"
        traffic_status = "Disrupted"
        trade_impact = "Major"
        traffic_trend = "Severely reduced"
        geopolitical_risk = _classify_geopolitical_risk(cp["name"], risk_score, is_red=True)
        top_title = next((e["title"] for e in evidence if e["severity"] == "MAJOR_TRADE"), evidence[0]["title"] if evidence else "Major transit disruption")
        reason = f"Major trade disruption ({len(major_sources)} source(s)): {top_title[:105]}."
        primary_src = ", ".join(major_sources[:3]) or ", ".join(active)
    elif trade_score >= 1.2 or len(moderate_sources) >= 1:
        status = "GREEN"
        traffic_status = "Normal"
        trade_impact = "Moderate"
        traffic_trend = "Restricted / Monitor"
        geopolitical_risk = _classify_geopolitical_risk(cp["name"], risk_score, is_red=False)
        reason = "Moderate operational friction or security alerts reported, but no confirmed major collapse in commercial traffic."
        primary_src = ", ".join((moderate_sources or active)[:3])
    else:
        status = "GREEN"
        traffic_status = "Normal"
        trade_impact = "None"
        traffic_trend = "Unavailable (No AIS)"
        geopolitical_risk = _classify_geopolitical_risk(cp["name"], risk_score, is_red=False)
        if any(e["severity"] == "ISOLATED" for e in evidence):
            reason = "Isolated vessel/enforcement incident reported; normal international trade flows continue."
        elif scored["recovery_signals"] > 0:
            reason = "Recent normalization reports confirm normal commercial transit."
        else:
            reason = "No significant navigation restrictions or commercial trade disruptions reported."
        primary_src = ", ".join(active)

    last_verified = evidence[0]["published"] if evidence else now_str

    return {
        "chokepoint": cp["name"],
        "status": status,
        "traffic_level": traffic_status.upper(),
        "traffic_status": traffic_status,
        "trade_impact": trade_impact,
        "geopolitical_risk": geopolitical_risk,
        "traffic_trend": traffic_trend,
        "confidence": conf_label,
        "data_source": primary_src,
        "last_updated": now_hm,
        "last_verified": last_verified,
        "reason": reason,
        "evidence": evidence,
        "score": trade_score,
        "risk_score": risk_score,
    }


def assess_all_chokepoints(articles, active_sources, failed_sources=None, registry=None, ref_dt=None):
    """Evaluates all chokepoints in CHOKEPOINT_REGISTRY and returns a list of status dicts."""
    reg = registry or CHOKEPOINT_REGISTRY
    results = []
    for cp in reg:
        st_obj = evaluate_chokepoint(
            cp,
            articles=articles,
            active_sources=active_sources,
            failed_sources=failed_sources,
            ref_dt=ref_dt,
        )
        merged = dict(cp)
        merged.update(st_obj)
        results.append(merged)
    return results
