"""Deterministic household recommendation engine.

Pipeline (each step is a small pure function):
    parse_inputs -> size_solar -> size_backup -> choose_pathway -> collect warnings -> DecisionOutput

The engine is language-neutral: every sentence is a `Msg` code, every label an enum.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from commercial.tariff import estimated_monthly_bill
from core.jsonio import load_json
from core.paths import TARIFF_PATH
from commercial.bill_reconciliation import BillReconciliationResult, reconcile_actual_bill
from commercial.net_billing import billing_regime as regime_for, cap_to_sanctioned_load
from core.constants import NET_BILLING_CUTOFF_ISO
from core.enums import BillingRegime, Category, Confidence, Pathway, SolarStatus
from core.messages import Msg, msg
from technical.battery_assessment import nominal_battery_kwh
from technical.load_calculations import (
    CriticalAppliance,
    aggregate_critical_load,
    average_daily_kwh,
    direct_use_fraction,
    load_appliance_database,
)
from technical.solar_assessment import preliminary_pv_kw, roof_capacity_limit_kw

UNUSUAL_RATE_RANGE_PKR = (15, 100)  # bill ÷ units outside this looks like a data-entry slip
LOW_USE_UNITS = 220  # below this, with no backup need, solar economics are weak
LONG_OUTAGE_HOURS = 3.0


@dataclass
class DecisionOutput:
    pathway: Pathway
    headline: Msg
    confidence: Confidence
    daily_kwh: float = 0.0
    indicative_pv_kw: float = 0.0
    indicative_battery_kwh: float = 0.0
    roof_limit_kw: float | None = None
    pv_capped_by_sanctioned_load: bool = False
    essential_load_kw: float = 0.0
    effective_rate_pkr: float | None = None
    billing_regime: BillingRegime = BillingRegime.NET_BILLING
    direct_use_ratio: float = 0.60
    essential_surge_kw: float = 0.0
    bill_reconciliation: BillReconciliationResult | None = None
    why_this_path: list[Msg] = field(default_factory=list)
    counterfactuals: list[Msg] = field(default_factory=list)
    missing_inputs: list[str] = field(default_factory=list)
    warnings: list[Msg] = field(default_factory=list)
    do_now: list[Msg] = field(default_factory=list)
    verify_next: list[Msg] = field(default_factory=list)


# ---------------------------------------------------------------- inputs

def _num(value: Any) -> float | None:
    return None if value in (None, "") else float(value)


@dataclass(frozen=True)
class HouseholdInputs:
    answers: dict[str, Any]
    category: str
    units: Any
    outage_hours: float
    night_outage: bool
    roof_ok: bool
    wants_backup: bool
    is_ke: bool
    sanctioned_kw: float | None
    missing: tuple[str, ...]

    @property
    def units_val(self) -> float:
        return float(self.units or 0)


def parse_inputs(answers: dict[str, Any]) -> HouseholdInputs:
    units = answers.get("monthly_units")
    outage_hours = max(0.0, float(answers.get("outage_hours") or 0.0))
    missing = []
    if units in (None, ""):
        missing.append("monthly_units")
    if answers.get("roof_suitable") is None:
        missing.append("roof_suitable")
    return HouseholdInputs(
        answers=answers,
        category=answers.get("category", Category.HOME),
        units=units,
        outage_hours=outage_hours,
        night_outage=bool(answers.get("night_outage", outage_hours >= LONG_OUTAGE_HOURS)),
        roof_ok=bool(answers.get("roof_suitable", False)),
        wants_backup=bool(answers.get("wants_backup", outage_hours > 0)),
        is_ke=bool(answers.get("is_ke_consumer", True)),
        sanctioned_kw=_num(answers.get("sanctioned_load_kw")),
        missing=tuple(missing),
    )


# ---------------------------------------------------------------- solar sizing

@dataclass(frozen=True)
class SolarSizing:
    daily_kwh: float
    raw_pv_kw: float
    pv_kw: float
    roof_limit_kw: float | None
    capped_by_load: bool
    direct_use_ratio: float

    @property
    def capped_by_roof(self) -> bool:
        return self.roof_limit_kw is not None and self.raw_pv_kw > self.roof_limit_kw


def size_solar(inp: HouseholdInputs) -> SolarSizing:
    a = inp.answers
    daily_kwh = round(average_daily_kwh(inp.units), 2)
    direct_ratio = direct_use_fraction(
        str(a.get("load_profile") or "Mixed daytime and evening use"),
        _num(a.get("custom_direct_use_percent")),
    )
    roof_limit_kw = roof_capacity_limit_kw(_num(a.get("roof_area_m2")), _num(a.get("usable_roof_percent", 80.0)))

    raw_pv_kw = preliminary_pv_kw(daily_kwh) if inp.roof_ok else 0.0
    pv_kw = round(roof_limit_kw, 2) if (roof_limit_kw is not None and raw_pv_kw > roof_limit_kw) else raw_pv_kw
    pv_kw, capped_by_load = cap_to_sanctioned_load(pv_kw, inp.sanctioned_kw)
    return SolarSizing(daily_kwh, raw_pv_kw, pv_kw, roof_limit_kw, capped_by_load, direct_ratio)


# ---------------------------------------------------------------- backup sizing

@dataclass(frozen=True)
class BackupSizing:
    essential_kw: float
    surge_kw: float
    battery_kwh: float


def _backup_hours(inp: HouseholdInputs) -> float:
    return inp.outage_hours if inp.night_outage else min(inp.outage_hours, 2.0)


def _critical_appliances_from_answers(inp: HouseholdInputs) -> list[dict[str, Any]]:
    """Turn the wizard's appliance picks and custom loads into CriticalAppliance kwargs."""
    a = inp.answers
    db_items = {x["name"]: x for x in load_appliance_database()["appliances"]}
    need_hours = _backup_hours(inp)
    built: list[dict[str, Any]] = []
    for name, qty in (a.get("essential_appliances") or {}).items():
        item = db_items.get(name)
        if not item or int(qty) <= 0:
            continue
        built.append(dict(
            name=name, running_watts=item["watts"], quantity=int(qty),
            surge_watts=item.get("surge_watts", item["watts"]),
            simultaneous_use_percent=item.get("simultaneous_use_percent", 100), required_hours=need_hours,
        ))
    for item in a.get("custom_loads") or []:
        watts = max(0.0, min(5000.0, float(item.get("watts") or 0)))
        qty = max(0, min(20, int(item.get("qty") or 0)))
        if watts <= 0 or qty <= 0:
            continue
        built.append(dict(
            name=str(item.get("name") or "Custom load")[:40], running_watts=watts, quantity=qty,
            surge_watts=watts * (3.0 if item.get("motor") else 1.0),
            simultaneous_use_percent=100.0, required_hours=need_hours,
        ))
    return built


def size_backup(inp: HouseholdInputs) -> BackupSizing:
    a = inp.answers
    appliances_raw = a.get("critical_appliances")
    if not appliances_raw and (a.get("essential_appliances") or a.get("custom_loads")) and inp.wants_backup:
        appliances_raw = _critical_appliances_from_answers(inp) or None

    if appliances_raw:
        appliances = [x if isinstance(x, CriticalAppliance) else CriticalAppliance(**x) for x in appliances_raw]
        cont_kw, surge_kw, req_hours = aggregate_critical_load(appliances)
        essential_kw = cont_kw if cont_kw > 0 else (0.45 if inp.wants_backup else 0.0)
        backup_hrs = req_hours if req_hours > 0 else _backup_hours(inp)
    else:
        surge_kw = 0.90 if inp.wants_backup else 0.0
        essential_kw = 0.45 if inp.wants_backup else 0.0
        backup_hrs = _backup_hours(inp)

    battery_kwh = (
        nominal_battery_kwh(
            essential_kw,
            backup_hrs,
            reserve_percent=a.get("battery_reserve_percent"),
            minimum_soc_percent=a.get("battery_min_soc_percent"),
            expected_soc_percent=a.get("battery_expected_soc_percent"),
            temperature_derating_percent=float(a.get("battery_temp_derating_percent") or 0.0),
        )
        if inp.wants_backup
        else 0.0
    )
    return BackupSizing(essential_kw, surge_kw, battery_kwh)


# ---------------------------------------------------------------- pathway

@dataclass(frozen=True)
class PathwayChoice:
    pathway: Pathway
    headline: Msg
    why: list[Msg]
    counterfactuals: list[Msg]
    warnings: list[Msg] = field(default_factory=list)
    verify_next: list[Msg] = field(default_factory=list)


def choose_pathway(inp: HouseholdInputs) -> PathwayChoice:
    if not inp.roof_ok:
        cfs = [msg("cf.no_roof_unlock")]
        if inp.wants_backup:
            cfs.append(msg("cf.no_roof_backup"))
        return PathwayChoice(Pathway.EFFICIENCY_FIRST, msg("headline.no_roof"), [msg("why.no_roof")], cfs)
    if inp.units_val < LOW_USE_UNITS and not inp.wants_backup:
        return PathwayChoice(Pathway.EFFICIENCY_FIRST, msg("headline.low_use"), [msg("why.low_use")], [msg("cf.low_use")])
    if inp.wants_backup and (inp.night_outage or inp.outage_hours >= LONG_OUTAGE_HOURS):
        return PathwayChoice(
            Pathway.SOLAR_BATTERY, msg("headline.solar_battery"),
            [msg("why.solar_battery"), msg("why.no_night_solar")], [msg("cf.solar_battery")],
            warnings=[msg("warn.islanding")], verify_next=[msg("verify.battery")],
        )
    return PathwayChoice(
        Pathway.SOLAR_ASSESSMENT, msg("headline.solar_assess"), [msg("why.solar_assess")], [msg("cf.solar_assess")],
        warnings=[msg("warn.no_backup_guarantee")], verify_next=[msg("verify.interconnection")],
    )


# ---------------------------------------------------------------- bill checks

def _effective_rate(inp: HouseholdInputs) -> float | None:
    bill = inp.answers.get("actual_monthly_bill_pkr")
    if bill not in (None, "", 0) and inp.units not in (None, "", 0):
        return round(float(bill) / float(inp.units), 1)
    return None


def _reconcile(inp: HouseholdInputs, tariff_cfg: dict[str, Any]) -> BillReconciliationResult | None:
    actual = inp.answers.get("actual_monthly_bill_pkr")
    if actual in (None, "", 0):
        return None
    modelled = inp.answers.get("modelled_monthly_bill_pkr")  # explicit override (tests, future inputs)
    if modelled in (None, ""):
        if not inp.units_val or inp.sanctioned_kw is None:
            return None  # without the sanctioned load there is no fixed charge, so no fair comparison
        history = inp.answers.get("protected_6mo")
        modelled = estimated_monthly_bill(
            inp.units_val, tariff_cfg, inp.sanctioned_kw, history if isinstance(history, bool) else None
        ).total_pkr
    check = tariff_cfg.get("bill_check", {})
    return reconcile_actual_bill(
        float(actual), float(modelled),
        warning_threshold_percent=check.get("actual_below_model_percent", 15.0),
        above_threshold_percent=check.get("actual_above_model_percent"),
    )


# ---------------------------------------------------------------- entry point

def _out_of_scope() -> DecisionOutput:
    return DecisionOutput(
        pathway=Pathway.FUTURE_SCOPE,
        headline=msg("scope.headline"),
        confidence=Confidence.LOW_SCOPE,
        why_this_path=[msg("scope.why")],
        counterfactuals=[msg("scope.cf")],
        warnings=[msg("scope.warn")],
        do_now=[msg("scope.do")],
        verify_next=[msg("scope.verify")],
    )


def evaluate_household_pathway(answers: dict[str, Any], tariff_cfg: dict[str, Any] | None = None) -> DecisionOutput:
    tariff_cfg = tariff_cfg or load_json(TARIFF_PATH)
    inp = parse_inputs(answers)
    if inp.category != Category.HOME:
        return _out_of_scope()

    solar = size_solar(inp)
    backup = size_backup(inp)
    recon = _reconcile(inp, tariff_cfg)
    choice = choose_pathway(inp)

    confidence = Confidence.LOW_MISSING if inp.missing else Confidence.INDICATIVE
    if recon and recon.material_gap and not inp.missing:
        confidence = Confidence.LOW_BILL_GAP

    warnings: list[Msg] = []
    if not inp.is_ke:
        warnings.append(msg("warn.non_ke"))
    if solar.capped_by_roof:
        warnings.append(msg("warn.pv_roof_cap", raw=solar.raw_pv_kw, limit=solar.roof_limit_kw))
    if recon and recon.material_gap:
        warnings.append(recon.warning)
    warnings.extend(choice.warnings)

    effective_rate = _effective_rate(inp)
    if effective_rate is not None and not (UNUSUAL_RATE_RANGE_PKR[0] <= effective_rate <= UNUSUAL_RATE_RANGE_PKR[1]):
        warnings.append(msg("warn.unusual_rate", rate=effective_rate))
        effective_rate = None

    if solar.capped_by_load:
        warnings.append(msg("warn.sanctioned_cap", pv=solar.pv_kw, raw=solar.raw_pv_kw))

    regime = regime_for(
        answers.get("solar_status") or SolarStatus.NONE, answers.get("solar_approval_date"), NET_BILLING_CUTOFF_ISO
    )
    if regime == BillingRegime.GRANDFATHERED:
        warnings.append(msg("warn.grandfathered"))
    if inp.missing:
        warnings.append(msg("warn.missing_inputs", fields=", ".join(inp.missing)))

    battery_kwh = backup.battery_kwh if inp.roof_ok else 0.0  # no rooftop plan, so no battery sizing/CAPEX

    return DecisionOutput(
        pathway=choice.pathway,
        headline=choice.headline,
        confidence=confidence,
        daily_kwh=solar.daily_kwh,
        indicative_pv_kw=solar.pv_kw,
        indicative_battery_kwh=battery_kwh,
        roof_limit_kw=solar.roof_limit_kw,
        pv_capped_by_sanctioned_load=solar.capped_by_load,
        essential_load_kw=round(backup.essential_kw, 3) if inp.wants_backup else 0.0,
        effective_rate_pkr=effective_rate,
        billing_regime=regime,
        direct_use_ratio=solar.direct_use_ratio,
        essential_surge_kw=round(backup.surge_kw, 3),
        bill_reconciliation=recon,
        why_this_path=list(choice.why),
        counterfactuals=list(choice.counterfactuals),
        missing_inputs=list(inp.missing),
        warnings=warnings,
        do_now=[msg("action.audit"), msg("action.track_units")],
        verify_next=[msg("verify.site"), *choice.verify_next],
    )
