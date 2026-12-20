"""Indicative CAPEX, JSON-safe ratios, and simple-payback helpers (estimate only)."""
from __future__ import annotations

from typing import Any

from core.jsonio import load_json
from core.paths import PRICES_PATH, TARIFF_PATH

__all__ = ["PRICES_PATH", "TARIFF_PATH", "load_json", "safe_ratio", "estimate_capex_pkr",
           "simple_payback_years", "estimate_capex_range_pkr"]


def safe_ratio(numerator: float, denominator: float) -> float | None:
    """Return None instead of 0 or infinity when the denominator is non-positive."""
    if numerator <= 0 or denominator <= 0:
        return None
    return round(float(numerator) / float(denominator), 3)


def estimate_capex_pkr(
    pv_kw: float,
    battery_kwh: float,
    prices: dict[str, Any] | None = None,
    scenario: str = "base",
) -> float:
    cfg = prices or load_json(PRICES_PATH)
    key = scenario if scenario in ("low", "base", "high") else "base"
    pv_rate = float(cfg["pv_installed_pkr_per_kw_range"][key])
    bat_rate = float(cfg["battery_pkr_per_kwh_range"][key])
    return round(max(0.0, pv_kw) * pv_rate + max(0.0, battery_kwh) * bat_rate, 0)


def simple_payback_years(net_upfront_pkr: float, annual_net_savings_pkr: float) -> float | None:
    if net_upfront_pkr <= 0 or annual_net_savings_pkr <= 0:
        return None
    return round(net_upfront_pkr / annual_net_savings_pkr, 1)


def estimate_capex_range_pkr(
    pv_kw: float,
    battery_kwh: float,
    prices: dict[str, Any] | None = None,
) -> dict[str, float]:
    """Return indicative low/base/high CAPEX estimates in PKR."""
    return {
        scenario: estimate_capex_pkr(pv_kw, battery_kwh, prices, scenario=scenario)
        for scenario in ("low", "base", "high")
    }
