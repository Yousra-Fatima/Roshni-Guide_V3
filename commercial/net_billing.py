"""K-Electric / NEPRA net-billing model (Prosumer Regulations 2026) — estimate only.

New applicants after the cutoff date are billed for imports at retail and paid a
much lower buyback rate for exports, so self-consumption drives the savings.
Import rates come from the NEPRA residential slabs in tariff_data.json; buyback rates are
sample assumptions until verified.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import Any

from commercial.financial_analysis import simple_payback_years
from commercial.tariff import displaced_rate_range
from core.enums import BillingRegime, SolarStatus
from core.messages import Msg, msg

DAYS = 365


@dataclass(frozen=True)
class NetBillingResult:
    regime: str
    annual_generation_kwh: float
    self_consumed_kwh: float
    exported_kwh: float
    avoided_import_pkr: float
    export_credit_pkr: float
    annual_savings_pkr: float
    legacy_equivalent_pkr: float
    payback_years: float | None
    scenarios: dict[str, dict[str, float | None]] = field(default_factory=dict)
    notes: list[Msg] = field(default_factory=list)


def billing_regime(
    solar_status: str | None,
    agreement_date: date | str | None,
    cutoff_iso: str,
) -> BillingRegime:
    """NET_BILLING (new) or GRANDFATHERED (valid agreement on/before cutoff)."""
    if solar_status in (None, "", SolarStatus.NONE):
        return BillingRegime.NET_BILLING
    if not agreement_date:
        return BillingRegime.UNKNOWN_EXISTING
    parsed = agreement_date if isinstance(agreement_date, date) else date.fromisoformat(str(agreement_date))
    return BillingRegime.GRANDFATHERED if parsed <= date.fromisoformat(cutoff_iso) else BillingRegime.NET_BILLING


def cap_to_sanctioned_load(pv_kw: float, sanctioned_load_kw: float | None) -> tuple[float, bool]:
    """Net-billing systems may not exceed the sanctioned load."""
    if not sanctioned_load_kw or sanctioned_load_kw <= 0 or pv_kw <= sanctioned_load_kw:
        return pv_kw, False
    return round(float(sanctioned_load_kw), 2), True


def model_net_billing(
    pv_kw: float,
    monthly_units: float,
    direct_use_ratio: float,
    capex_pkr: float,
    cfg: dict[str, Any],
    *,
    peak_sun_hours: float = 4.5,
    derate: float = 0.78,
    regime: str = BillingRegime.NET_BILLING,
    capex_range: dict[str, float] | None = None,
    retail_override: float | None = None,
    sanctioned_kw: float | None = None,
    protected_history: bool | None = None,
) -> NetBillingResult:
    nb = cfg["net_billing"]
    gen = max(0.0, pv_kw) * peak_sun_hours * derate * DAYS
    annual_load = max(0.0, monthly_units) * 12.0
    self_use = min(gen * max(0.0, min(1.0, direct_use_ratio)), annual_load)
    export = max(0.0, gen - self_use)

    def savings(retail: float, buyback: float) -> tuple[float, float]:
        return self_use * retail, export * buyback

    b = nb["buyback_pkr_per_kwh"]
    if retail_override and retail_override > 0:
        r = {"low": retail_override * 0.82, "base": retail_override, "high": retail_override * 1.22}
        tier = "override"
    else:
        r, tier = displaced_rate_range(monthly_units, self_use / 12.0, cfg, sanctioned_kw, protected_history)
    avoided, credit = savings(r["base"], b["base"])
    total = avoided + credit
    # Illustrative old 1:1 world: generation offsets imports one-for-one (capped at load).
    legacy = min(gen, annual_load) * nb["legacy_net_metering_credit_pkr_per_kwh"]

    caps = capex_range or {"low": capex_pkr, "base": capex_pkr, "high": capex_pkr}
    scen: dict[str, dict[str, float | None]] = {}
    for name, (rk, bk, ck) in {
        "pessimistic": ("low", "low", "high"),
        "base": ("base", "base", "base"),
        "optimistic": ("high", "high", "low"),
    }.items():
        a, c = savings(r[rk], b[bk])
        scen[name] = {"annual_savings_pkr": round(a + c), "payback_years": simple_payback_years(caps[ck], a + c)}

    notes: list[Msg] = [
        msg("nb.buyback", base=b["base"], low=b["low"], high=b["high"]),
        msg("nb.self_use"),
        msg("nb.no_battery"),
    ]
    if retail_override and retail_override > 0:
        notes.append(msg("nb.effective_rate", rate=retail_override))
    else:
        notes.append(msg("nb.slab_rate", low=r["low"], base=r["base"], high=r["high"]))
        if tier == "uncertain":
            notes.append(msg("nb.protected"))
        elif tier in ("protected", "lifeline"):
            notes.append(msg(f"nb.tier_{tier}"))
    if sanctioned_kw is None:
        notes.append(msg("nb.no_sanctioned"))
    if regime == BillingRegime.GRANDFATHERED:
        notes.append(msg("nb.grandfathered"))
    elif regime == BillingRegime.UNKNOWN_EXISTING:
        notes.append(msg("nb.unknown_existing"))
    return NetBillingResult(
        regime=regime,
        annual_generation_kwh=round(gen),
        self_consumed_kwh=round(self_use),
        exported_kwh=round(export),
        avoided_import_pkr=round(avoided),
        export_credit_pkr=round(credit),
        annual_savings_pkr=round(total),
        legacy_equivalent_pkr=round(legacy),
        payback_years=simple_payback_years(capex_pkr, total),
        scenarios=scen,
        notes=notes,
    )
