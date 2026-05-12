"""Named scenario stress tests — apply hypothetical shocks to portfolio composition (Phase 2 stub)."""

from __future__ import annotations

from typing import Any


SCENARIOS = {
    "ai_infra_minus_40": {"sector_shocks": {"Information Technology": -0.40}},
    "rates_plus_200bps": {"sector_shocks": {"Real Estate": -0.15, "Utilities": -0.10, "Financials": +0.05}},
    "energy_supply_shock": {"sector_shocks": {"Energy": +0.30, "Industrials": -0.05}},
}


def run(scenario_name: str, *, holdings: list[dict[str, Any]]) -> dict[str, Any]:
    scenario = SCENARIOS.get(scenario_name)
    if not scenario:
        raise ValueError(f"unknown scenario: {scenario_name}")
    shocks = scenario.get("sector_shocks", {})
    impacts = []
    total_value = sum(float(h.get("market_value", 0)) for h in holdings)
    total_impact = 0.0
    for h in holdings:
        sector = h.get("sector")
        shock = float(shocks.get(sector, 0.0))
        mv = float(h.get("market_value", 0))
        impact = mv * shock
        total_impact += impact
        impacts.append({"ticker": h.get("ticker"), "sector": sector, "shock_pct": shock, "impact_usd": impact})
    return {
        "scenario": scenario_name,
        "total_value_pre": total_value,
        "total_impact_usd": total_impact,
        "total_impact_pct": (total_impact / total_value) if total_value else 0.0,
        "per_position": impacts,
    }
