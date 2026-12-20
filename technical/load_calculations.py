"""Household load, daily energy, screening profiles, and outage-demand helpers."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable

from core.jsonio import load_json
from core.paths import APPLIANCES_PATH

APPLIANCE_DB_PATH = APPLIANCES_PATH

DIRECT_USE_PROFILES: dict[str, float] = {
    "Mostly evening and night use": 0.40,
    "Mixed daytime and evening use": 0.60,
    "Mostly daytime use": 0.78,
}


@dataclass(frozen=True)
class CriticalAppliance:
    name: str
    running_watts: float
    quantity: int = 1
    surge_watts: float = 0.0
    simultaneous_use_percent: float = 100.0
    required_hours: float = 0.0
    mandatory: bool = True


def load_appliance_database(path: str | Path = APPLIANCE_DB_PATH) -> dict[str, Any]:
    return load_json(path)


def appliance_label(name: str, lang: str | None = None) -> str:
    """Display name of an appliance. Translations live in the JSON ("labels": {"ur": ...});
    a missing translation falls back to the English name, so adding an appliance needs no code."""
    for item in load_appliance_database()["appliances"]:
        if item["name"] == name:
            return (item.get("labels") or {}).get(str(lang), name)
    return name


def average_daily_kwh(monthly_units: float | int | None, days: int = 30) -> float:
    if monthly_units is None or days <= 0:
        return 0.0
    return max(0.0, float(monthly_units)) / float(days)


def appliance_daily_kwh(watts: float, quantity: int, hours_per_day: float) -> float:
    return max(0.0, watts) * max(0, int(quantity)) * max(0.0, hours_per_day) / 1000.0


def coincident_peak_kw(loads_watts: list[float], diversity_factor: float = 0.8) -> float:
    total_kw = sum(max(0.0, w) for w in loads_watts) / 1000.0
    return round(total_kw * diversity_factor, 3)


def direct_use_fraction(
    profile_name: str = "Mixed daytime and evening use",
    custom_percent: float | None = None,
) -> float:
    if custom_percent is not None:
        return max(0.0, min(1.0, float(custom_percent) / 100.0))
    return DIRECT_USE_PROFILES.get(profile_name, DIRECT_USE_PROFILES["Mixed daytime and evening use"])


def aggregate_critical_load(
    appliances: Iterable[CriticalAppliance],
) -> tuple[float, float, float]:
    """Aggregate essential loads using the single-largest incremental surge rule.

    Returns (continuous_kw, surge_kw, required_hours).
    """
    continuous_watts = 0.0
    largest_incremental_surge = 0.0
    required_hours = 0.0
    for appliance in appliances:
        if not appliance.mandatory:
            continue
        coincidence = min(1.0, max(0.0, appliance.simultaneous_use_percent / 100.0))
        running = max(0, int(appliance.quantity)) * max(0.0, float(appliance.running_watts)) * coincidence
        continuous_watts += running
        incremental_surge = max(0.0, float(appliance.surge_watts) - float(appliance.running_watts))
        largest_incremental_surge = max(largest_incremental_surge, incremental_surge)
        required_hours = max(required_hours, max(0.0, float(appliance.required_hours)))
    surge_watts = continuous_watts + largest_incremental_surge
    return round(continuous_watts / 1000.0, 3), round(surge_watts / 1000.0, 3), round(required_hours, 2)
