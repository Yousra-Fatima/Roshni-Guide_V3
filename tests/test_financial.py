from datetime import date

from core.enums import BillingRegime, SolarStatus
from commercial.badges import format_metric_badge, is_stale
from commercial.bill_reconciliation import reconcile_actual_bill
from commercial.financial_analysis import estimate_capex_pkr, safe_ratio, simple_payback_years


def test_staleness_and_badges():
    assert is_stale("2026-12-01", max_age_days=90, today=date(2026, 12, 19)) is False
    assert is_stale("2026-01-01", max_age_days=90, today=date(2026, 12, 19)) is True
    b = format_metric_badge("CAPEX", 500000, "PKR", is_quote=True, source_date="2026-12-01", today=date(2026, 12, 19))
    assert b.kind == "verified_quote"


def test_payback_guards_zero_and_safe_ratio():
    assert simple_payback_years(0, 50000) is None
    assert simple_payback_years(500000, 0) is None
    assert safe_ratio(100, 0) is None
    assert safe_ratio(100, 200) == 0.5
    assert estimate_capex_pkr(5, 3, {"pv_installed_pkr_per_kw_range": {"base": 100000}, "battery_pkr_per_kwh_range": {"base": 50000}}) == 650000


def test_bill_reconciliation_flags_material_gap():
    ok = reconcile_actual_bill(10000, 9500, warning_threshold_percent=15.0)
    assert ok.material_gap is False
    assert ok.financial_confidence == "Indicative"

    bad = reconcile_actual_bill(15000, 10000, warning_threshold_percent=15.0)
    assert bad.material_gap is True
    assert bad.financial_confidence == "Low"


def test_net_billing_new_vs_grandfathered_and_cap():
    from commercial.financial_analysis import load_json, TARIFF_PATH
    from commercial.net_billing import billing_regime, cap_to_sanctioned_load, model_net_billing
    cfg = load_json(TARIFF_PATH)
    assert billing_regime(SolarStatus.NONE, None, "2026-02-09") == BillingRegime.NET_BILLING
    assert billing_regime("Yes", "2026-02-09", "2026-02-09") == BillingRegime.GRANDFATHERED
    assert billing_regime("Yes", "2026-03-01", "2026-02-09") == BillingRegime.NET_BILLING
    assert billing_regime("Yes", None, "2026-02-09") == BillingRegime.UNKNOWN_EXISTING
    assert cap_to_sanctioned_load(6.8, 5.0) == (5.0, True)
    assert cap_to_sanctioned_load(4.0, 5.0) == (4.0, False)
    r = model_net_billing(4.56, 600, 0.6, 952400, cfg)
    assert r.exported_kwh > 0 and r.self_consumed_kwh > r.exported_kwh * 0 
    assert r.annual_savings_pkr == r.avoided_import_pkr + r.export_credit_pkr
    assert r.scenarios["pessimistic"]["annual_savings_pkr"] < r.scenarios["optimistic"]["annual_savings_pkr"]
    assert r.legacy_equivalent_pkr > 0


def test_sample_and_user_badges():
    from commercial.badges import format_metric_badge
    sample = format_metric_badge("CAPEX", 500000, "PKR", is_sample=True, source_date="2026-12-18")
    assert sample.kind == "sample_data" and "Sample data" in sample.inline_text()
    user = format_metric_badge("Daily usage", 8.3, "kWh/day", from_user=True)
    assert user.kind == "user_input" and user.source_date is None
    calc = format_metric_badge("PV", 4.5, "kW", is_calculated=True)
    assert calc.kind == "estimate" and calc.source_date is None


def test_effective_rate_override_changes_savings():
    from commercial.financial_analysis import load_json, TARIFF_PATH
    from commercial.net_billing import model_net_billing
    cfg = load_json(TARIFF_PATH)
    a = model_net_billing(4.5, 600, 0.6, 900000, cfg)
    b = model_net_billing(4.5, 600, 0.6, 900000, cfg, retail_override=90.0)
    c = model_net_billing(4.5, 600, 0.6, 900000, cfg, retail_override=30.0)
    assert c.annual_savings_pkr < a.annual_savings_pkr < b.annual_savings_pkr
