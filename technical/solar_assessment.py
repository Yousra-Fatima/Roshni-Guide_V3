"""Preliminary solar PV sizing, roof limits, JSON-safe ratios, and cutoff checks."""
from __future__ import annotations

from datetime import date

DEFAULT_PANEL_AREA_M2_PER_KW = 5.5


def safe_ratio(numerator: float, denominator: float) -> float | None:
    """Return None instead of 0 or infinity when the denominator is non-positive."""
    if numerator <= 0 or denominator <= 0:
        return None
    return round(float(numerator) / float(denominator), 3)


def dc_ac_ratio(solar_dc_kw: float, inverter_ac_kw: float) -> float | None:
    """JSON-safe DC/AC ratio helper."""
    return safe_ratio(solar_dc_kw, inverter_ac_kw)


def roof_capacity_limit_kw(
    roof_area_m2: float | None,
    usable_roof_percent: float | None = 100.0,
    panel_area_m2_per_kw: float = DEFAULT_PANEL_AREA_M2_PER_KW,
) -> float | None:
    """Return a screening PV limit (kW) from usable roof area, or None if unknown/zero."""
    if roof_area_m2 is None or usable_roof_percent is None:
        return None
    if roof_area_m2 <= 0 or usable_roof_percent <= 0 or panel_area_m2_per_kw <= 0:
        return None
    usable_area_m2 = float(roof_area_m2) * min(100.0, float(usable_roof_percent)) / 100.0
    return round(usable_area_m2 / float(panel_area_m2_per_kw), 2)


def preliminary_pv_kw(
    daily_kwh: float,
    peak_sun_hours: float = 4.5,
    derate_factor: float = 0.78,
    offset_ratio: float = 0.8,
) -> float:
    effective_yield = max(0.1, peak_sun_hours * derate_factor)
    target_kwh = max(0.0, daily_kwh) * max(0.0, min(1.0, offset_ratio))
    return round(target_kwh / effective_yield, 2)


def is_after_cutoff(approval_date: date | str | None, cutoff_iso: str) -> bool | None:
    if not approval_date:
        return None
    parsed = approval_date if isinstance(approval_date, date) else date.fromisoformat(str(approval_date))
    cutoff = date.fromisoformat(cutoff_iso)
    return parsed >= cutoff
