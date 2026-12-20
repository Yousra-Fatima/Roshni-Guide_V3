"""One call turns quiz answers into everything the results page needs (no Streamlit)."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from commercial.badges import MetricBadge, format_metric_badge
from commercial.financial_analysis import estimate_capex_pkr, estimate_capex_range_pkr
from commercial.net_billing import NetBillingResult, model_net_billing
from core.jsonio import load_json
from core.paths import PRICES_PATH, TARIFF_PATH
from technical.decision_rules import DecisionOutput, evaluate_household_pathway


def _to_float(value: Any) -> float | None:
    return None if value in (None, "") else float(value)


def _to_bool_or_none(value: Any) -> bool | None:
    """Quiz stores True / False / \"unsure\" (or None before it is asked); only real booleans count."""
    return value if isinstance(value, bool) else None


@dataclass(frozen=True)
class Report:
    decision: DecisionOutput
    badges: list[MetricBadge]  # badge.label is a catalog key; translate it when displaying
    capex_pkr: float
    net_billing: NetBillingResult | None
    tariff_cfg: dict[str, Any]


def build_report(
    answers: dict[str, Any],
    tariff_cfg: dict[str, Any] | None = None,
    price_cfg: dict[str, Any] | None = None,
) -> Report:
    tariff_cfg = tariff_cfg or load_json(TARIFF_PATH)
    price_cfg = price_cfg or load_json(PRICES_PATH)
    decision = evaluate_household_pathway(answers, tariff_cfg)
    capex = estimate_capex_pkr(decision.indicative_pv_kw, decision.indicative_battery_kwh, price_cfg)

    badges = [
        format_metric_badge("badge.daily_usage", decision.daily_kwh, "kWh/day",
                            is_missing="monthly_units" in decision.missing_inputs, from_user=True),
        format_metric_badge("badge.pv", decision.indicative_pv_kw, "kW", is_calculated=True),
        format_metric_badge("badge.capex", capex, "PKR",
                            is_quote=bool(price_cfg.get("is_verified_quote")),
                            is_sample=bool(price_cfg.get("is_sample_assumption")),
                            source_date=price_cfg.get("as_of_date")),
    ]
    if decision.essential_load_kw > 0:
        badges.append(format_metric_badge("badge.essential", decision.essential_load_kw, "kW", is_calculated=True))
    if decision.effective_rate_pkr:
        badges.append(format_metric_badge("badge.rate", decision.effective_rate_pkr, "PKR/kWh", from_user=True))

    net_billing = None
    if decision.indicative_pv_kw > 0:
        net_billing = model_net_billing(
            decision.indicative_pv_kw,
            float(answers.get("monthly_units") or 0),
            decision.direct_use_ratio,
            capex,
            tariff_cfg,
            regime=decision.billing_regime,
            capex_range=estimate_capex_range_pkr(decision.indicative_pv_kw, decision.indicative_battery_kwh, price_cfg),
            retail_override=decision.effective_rate_pkr,
            sanctioned_kw=_to_float(answers.get("sanctioned_load_kw")),
            protected_history=_to_bool_or_none(answers.get("protected_6mo")),
        )
    return Report(decision, badges, capex, net_billing, tariff_cfg)
