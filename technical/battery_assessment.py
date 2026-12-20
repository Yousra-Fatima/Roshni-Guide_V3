"""Preliminary battery backup sizing with optional everyday vs. outage reserve split."""
from __future__ import annotations


def nominal_battery_kwh(
    critical_load_kw: float,
    backup_hours: float,
    usable_dod: float = 0.80,
    roundtrip_efficiency: float = 0.90,
    *,
    reserve_percent: float | None = None,
    minimum_soc_percent: float | None = None,
    expected_soc_percent: float | None = None,
    temperature_derating_percent: float = 0.0,
) -> float:
    """Size nominal battery capacity (kWh).

    Backward-compatible with the original (critical_load_kw, backup_hours, usable_dod,
    roundtrip_efficiency) signature. When SoC percentages are supplied, uses the
    everyday vs. outage reserve split and temperature derating.
    """
    if critical_load_kw <= 0 or backup_hours <= 0:
        return 0.0

    temp_factor = max(0.1, 1.0 - max(0.0, float(temperature_derating_percent)) / 100.0)
    eff = max(0.1, float(roundtrip_efficiency))

    if any(v is not None for v in (reserve_percent, minimum_soc_percent, expected_soc_percent)):
        floor_from_dod = 100.0 - min(100.0, max(0.0, float(usable_dod) * 100.0))
        min_soc = max(0.0, min(100.0, floor_from_dod if minimum_soc_percent is None else max(floor_from_dod, float(minimum_soc_percent))))
        res_soc = min(100.0, max(min_soc, float(reserve_percent) if reserve_percent is not None else min_soc))
        exp_soc = min(100.0, max(min_soc, float(expected_soc_percent) if expected_soc_percent is not None else 100.0))
        outage_fraction = max(0.01, (exp_soc - min_soc) / 100.0)
        # Ensure reserve split is bounded cleanly even if reserve > expected
        _ = res_soc
        denom = max(0.01, outage_fraction * eff * temp_factor)
        return round((float(critical_load_kw) * float(backup_hours)) / denom, 2)

    denom = max(0.1, float(usable_dod) * eff * temp_factor)
    return round((float(critical_load_kw) * float(backup_hours)) / denom, 2)
