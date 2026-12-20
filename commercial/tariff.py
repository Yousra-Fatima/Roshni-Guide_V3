"""Residential bill model for K-Electric (A-1R, non-ToU), reproduced from real KE bills.

Bill = variable (slab) charges + fixed charge (Rs per kW of sanctioned load)
       + fuel adjustment + quarterly adjustment + additional surcharge (PHL)
       = "Electricity Charges"
     + electricity duty   (1.5% of everything except the fixed charge)
     + sales tax          (18% of everything above, including the duty)
     + TV licence / MUCT  (flat, outside sales tax; TV licence Rs 35 on, MUCT off by default)

Slab rules (NEPRA S.R.O. 279(I)/2026, Annex-C) differ by tier, see `slab_application_by_tier`
in tariff_data.json: protected (and lifeline) units are billed incrementally, unprotected units
all at the rate of the bracket the month's total falls in. So solar's saving is
bill(units) - bill(units - displaced), which can jump when the household drops a bracket.
The protected tier matches real KE bills to the paisa (see tests/test_tariff.py); unprotected and
lifeline are not yet checked against a 2026 bill (`bill_charges.verification` in the data file).
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

Slabs = list[dict[str, Any]]

_DEFAULT_APPLICATION = {"lifeline": "incremental", "protected": "incremental", "unprotected": "single_rate"}


def _r2(x: float) -> float:
    """KE prints every line rounded to the paisa."""
    return round(x + 1e-9, 2)


def slab_for(units: float, slabs: Slabs) -> dict[str, Any]:
    """The bracket containing `units` (units <= 0 -> first bracket)."""
    for s in slabs:
        if s["upto_units"] is None or units <= s["upto_units"]:
            return s
    return slabs[-1]


def energy_charge(units: float, slabs: Slabs, application: str = "single_rate") -> float:
    """Variable charge for `units`: one rate for all units, or each bracket's units at its own rate."""
    units = max(0.0, units)
    if application != "incremental":
        return units * slab_for(units, slabs)["rate_pkr_per_kwh"]
    total, lower = 0.0, 0.0
    for s in slabs:
        upto = s["upto_units"]
        top = units if upto is None else min(units, upto)
        if top > lower:
            total += (top - lower) * s["rate_pkr_per_kwh"]
        if upto is None or units <= upto:
            break
        lower = upto
    return total


def monthly_bill(units: float, slabs: Slabs, sanctioned_kw: float | None, application: str = "single_rate") -> float:
    """Variable + fixed charges only (no adjustments, surcharge or taxes)."""
    units = max(0.0, units)
    fixed = (sanctioned_kw or 0.0) * slab_for(units, slabs).get("fixed_pkr_per_kw_month", 0.0)
    return energy_charge(units, slabs, application) + fixed


def _application(cfg: dict[str, Any], tier: str) -> str:
    return cfg["residential_slabs"].get("slab_application_by_tier", {}).get(tier, _DEFAULT_APPLICATION[tier])


@dataclass(frozen=True)
class BillEstimate:
    """A modelled monthly bill. `energy_pkr` is the variable (slab) charge only."""
    total_pkr: float
    energy_pkr: float
    fixed_pkr: float
    tier: str  # "lifeline" | "protected" | "unprotected"
    units: float
    fuel_adjustment_pkr: float = 0.0
    quarterly_adjustment_pkr: float = 0.0
    surcharge_pkr: float = 0.0
    electricity_charges_pkr: float = 0.0  # the pre-tax subtotal KE prints as "Electricity Charges"
    duty_pkr: float = 0.0
    sales_tax_pkr: float = 0.0
    other_pkr: float = 0.0  # TV licence + MUCT, when enabled

    @property
    def adjustments_pkr(self) -> float:
        """Fuel + quarterly adjustments + additional surcharge."""
        return round(self.fuel_adjustment_pkr + self.quarterly_adjustment_pkr + self.surcharge_pkr, 2)

    @property
    def taxes_pkr(self) -> float:
        """Electricity duty + sales tax + flat TV licence/municipal charges."""
        return round(self.duty_pkr + self.sales_tax_pkr + self.other_pkr, 2)


def bill_for_tier(
    units: float,
    tier: str,
    tariff_cfg: dict[str, Any],
    sanctioned_kw: float | None,
    *,
    include_fixed: bool = True,
    fuel_rate: float | None = None,
    fuel_units: float | None = None,
    qta_rate: float | None = None,
    qta_pkr: float | None = None,
    muct_pkr: float | None = None,
    tv_fee_pkr: float | None = None,
) -> BillEstimate:
    """Full bill for one tier. Keyword overrides let a past bill be reproduced exactly:
    `fuel_rate`/`fuel_units` (old monthly FCA used the fuel month's units), `qta_rate`, `qta_pkr`
    (absolute amount, for bills where KE split the units across two QTA rates), `muct_pkr` and `tv_fee_pkr`."""
    cfg = tariff_cfg["residential_slabs"]
    ch = tariff_cfg["bill_charges"]
    units = max(0.0, units)
    slabs = cfg[tier]

    variable = _r2(energy_charge(units, slabs, _application(tariff_cfg, tier)))
    fixed = _r2((sanctioned_kw or 0.0) * slab_for(units, slabs).get("fixed_pkr_per_kw_month", 0.0)) if include_fixed else 0.0
    rate = ch["fuel_adjustment_pkr_per_kwh"] if fuel_rate is None else fuel_rate
    rules = ch.get("fuel_adjustment_rules", {})
    if tier == "lifeline" and rules.get("lifeline_exempt"):
        rate = 0.0  # lifeline pays no positive FCA and gets no negative one (NEPRA, 2021 rule)
    elif rate < 0 and units <= rules.get("negative_not_passed_up_to_units", 0):
        rate = 0.0  # a credit is not passed on to domestic consumers up to 300 units (NEPRA, 2021 rule)
    fuel = _r2((units if fuel_units is None else fuel_units) * rate)
    qta = _r2(qta_pkr) if qta_pkr is not None else _r2(
        units * (ch["quarterly_adjustment_pkr_per_kwh"] if qta_rate is None else qta_rate))
    surcharge = _r2(units * ch["surcharge_pkr_per_kwh"][tier])

    charges = _r2(variable + fixed + fuel + qta + surcharge)
    duty = _r2(ch["electricity_duty_percent"] / 100.0 * (charges - fixed))
    sales_tax = _r2(ch["sales_tax_percent"] / 100.0 * (charges + duty))
    other = _r2((ch["muct_kmc_pkr"] if muct_pkr is None else muct_pkr)
                + (ch["tv_fee_pkr"] if tv_fee_pkr is None else tv_fee_pkr))
    return BillEstimate(
        total_pkr=_r2(charges + duty + sales_tax + other), energy_pkr=variable, fixed_pkr=fixed, tier=tier, units=units,
        fuel_adjustment_pkr=fuel, quarterly_adjustment_pkr=qta, surcharge_pkr=surcharge,
        electricity_charges_pkr=charges, duty_pkr=duty, sales_tax_pkr=sales_tax, other_pkr=other,
    )


def _avoided_rate(units: float, displaced: float, tier: str, cfg: dict[str, Any], kw: float | None,
                  *, fixed: bool = True) -> float:
    """Rs saved per displaced kWh, counting every per-unit charge and the taxes on them."""
    def total(u: float) -> float:
        return bill_for_tier(u, tier, cfg, kw, include_fixed=fixed).total_pkr
    if displaced <= 0:  # marginal rate of the next unit
        return total(units + 1.0) - total(units)
    return (total(units) - total(units - displaced)) / displaced


def displaced_rate_range(
    monthly_units: float,
    displaced_units: float,
    tariff_cfg: dict[str, Any],
    sanctioned_kw: float | None = None,
    protected_history: bool | None = None,
) -> tuple[dict[str, float], str]:
    """({'low','base','high'} Rs saved per displaced kWh, tier). Rates include adjustments, surcharge and taxes.

    tier is "lifeline", "protected", "unprotected" or "uncertain".
    - lifeline: <=1 kW sanctioned load and <=100 units.
    - protected: <=200 units this month and the user says all of the last 6 months were too.
    - unprotected: more than 200 units, or the user says some month was above 200.
    - uncertain: <=200 units and the 6-month history is unanswered: low = base = protected
      saving, high = unprotected saving.
    Unprotected: low = variable-side charges only, base = those plus the fixed charge.
    """
    cfg = tariff_cfg["residential_slabs"]
    rules = cfg["rules"]
    units = max(0.0, monthly_units)
    d = min(max(0.0, displaced_units), units)
    unprot_rate = _avoided_rate(units, d, "unprotected", tariff_cfg, sanctioned_kw)

    life = rules["lifeline"]
    if sanctioned_kw is not None and sanctioned_kw <= life["max_sanctioned_kw"] and units <= life["max_monthly_units"]:
        c = _avoided_rate(units, d, "lifeline", tariff_cfg, sanctioned_kw)
        return {"low": c, "base": c, "high": c}, "lifeline"

    if units <= rules["protected"]["max_monthly_units"] and protected_history is not False:
        c = _avoided_rate(units, d, "protected", tariff_cfg, sanctioned_kw)
        if protected_history is True:
            return {"low": c, "base": c, "high": c}, "protected"
        return {"low": c, "base": c, "high": unprot_rate}, "uncertain"

    return {"low": _avoided_rate(units, d, "unprotected", tariff_cfg, sanctioned_kw, fixed=False),
            "base": unprot_rate, "high": unprot_rate}, "unprotected"


def estimated_monthly_bill(
    monthly_units: float, tariff_cfg: dict[str, Any], sanctioned_kw: float | None, protected_history: bool | None
) -> BillEstimate:
    """Modelled bill as KE would print it: energy, fixed, adjustments, surcharge, duty and sales tax."""
    rules = tariff_cfg["residential_slabs"]["rules"]
    units = max(0.0, monthly_units)
    life = rules["lifeline"]
    if sanctioned_kw is not None and sanctioned_kw <= life["max_sanctioned_kw"] and units <= life["max_monthly_units"]:
        tier = "lifeline"
    elif units <= rules["protected"]["max_monthly_units"] and protected_history is True:
        tier = "protected"
    else:
        tier = "unprotected"
    return bill_for_tier(units, tier, tariff_cfg, sanctioned_kw)
