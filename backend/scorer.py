from typing import Tuple

from models import AnalysisResponse, Verdict, ThermalZone

WEIGHTS = {
    "liquidity_lock": 0.30,
    "holder_concentration": 0.25,
    "honeypot": 0.20,
    "contract_renounced": 0.10,
    "dev_activity": 0.10,
    "social_score": 0.05,
}


def compute_score(checks: AnalysisResponse) -> Tuple[int, ThermalZone, Verdict]:
    raw = 0.0

    raw += checks.liquidity_lock.score * WEIGHTS["liquidity_lock"]
    raw += checks.holder_concentration.score * WEIGHTS["holder_concentration"]
    raw += checks.honeypot.score * WEIGHTS["honeypot"]
    raw += checks.contract_renounced.score * WEIGHTS["contract_renounced"]
    raw += checks.dev_activity.score * WEIGHTS["dev_activity"]
    raw += checks.social_score.score * WEIGHTS["social_score"]

    score = int(round(raw * 2.0))
    score = max(0, min(100, score))

    if score <= 20:
        thermal_zone = ThermalZone.teal
        verdict = Verdict.gas
    elif score <= 50:
        thermal_zone = ThermalZone.yellow
        verdict = Verdict.caution
    else:
        thermal_zone = ThermalZone.coral
        verdict = Verdict.ass

    return score, thermal_zone, verdict
