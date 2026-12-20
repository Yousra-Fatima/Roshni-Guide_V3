"""Residential billing: slab rules, adjustments, surcharge, duty and sales tax (S.R.O. 279(I)/2026, Annex-C).

The protected tests reproduce real K-Electric bills (A1-R, non-ToU) line by line.
"""
import copy

import pytest

from commercial.tariff import (
    bill_for_tier, displaced_rate_range, energy_charge, estimated_monthly_bill, monthly_bill, slab_for,
)
from core.jsonio import load_json
from core.paths import TARIFF_PATH

CFG = load_json(TARIFF_PATH)
SLABS = CFG["residential_slabs"]
UNPROT = SLABS["unprotected"]
PROT = SLABS["protected"]


def test_slab_boundaries():
    assert slab_for(100, UNPROT)["rate_pkr_per_kwh"] == 22.44
    assert slab_for(101, UNPROT)["rate_pkr_per_kwh"] == 28.91
    assert slab_for(701, UNPROT)["rate_pkr_per_kwh"] == 47.20


def test_unprotected_whole_month_billed_at_one_rate():
    # 301 units: ALL units at 36.46 (not 100 at 22.44, ...), plus 400 Rs/kW fixed
    assert monthly_bill(301, UNPROT, 5) == pytest.approx(301 * 36.46 + 5 * 400)
    # crossing a boundary re-prices everything: 301 units costs more than 300 by far more than one unit's rate
    assert monthly_bill(301, UNPROT, 0) - monthly_bill(300, UNPROT, 0) > 3 * 36.46


def test_protected_units_are_billed_incrementally():
    assert energy_charge(138, PROT, "incremental") == pytest.approx(100 * 10.54 + 38 * 13.01)
    assert energy_charge(80, PROT, "incremental") == pytest.approx(80 * 10.54)
    assert energy_charge(200, PROT, "incremental") == pytest.approx(100 * 10.54 + 100 * 13.01)
    # no jump when crossing a bracket
    assert energy_charge(101, PROT, "incremental") - energy_charge(100, PROT, "incremental") == pytest.approx(13.01)


# ------------------------------------------------------------------ real KE bills (protected)

def _check(b, charges, duty, sales_tax, total):
    assert b.electricity_charges_pkr == pytest.approx(charges, abs=0.011)
    assert b.duty_pkr == pytest.approx(duty, abs=0.011)
    assert b.sales_tax_pkr == pytest.approx(sales_tax, abs=0.011)
    assert b.total_pkr == pytest.approx(total, abs=0.011)


def test_real_bill_dec_2026_72_units_3kw():
    # QTA was split by days: 16.26 units at 1.1948 and 55.74 units at 0.5194
    b = bill_for_tier(72, "protected", CFG, 3.0, qta_pkr=16.26 * 1.1948 + 55.74 * 0.5194, tv_fee_pkr=0.0)
    assert b.fixed_pkr == 600.00 and b.energy_pkr == 758.88
    assert b.fuel_adjustment_pkr == 205.92 and b.surcharge_pkr == 30.96
    _check(b, 1644.14, 15.66, 298.76, 1958.56)


def test_real_bill_dec_2026_81_units_1kw():
    b = bill_for_tier(81, "protected", CFG, 1.0, qta_pkr=18.29 * 1.1948 + 62.71 * 0.5194, tv_fee_pkr=0.0)
    _check(b, 1374.65, 17.62, 250.61, 1642.88)


def test_real_bill_oct_2026_138_units_3kw_old_fca_and_muct():
    # These bills show no TV line, so tv_fee_pkr=0. Oct bill: old monthly FCA (Aug-26: 126 units x 1.1086), QTA 0.5194 on all units, MUCT Rs 20
    b = bill_for_tier(138, "protected", CFG, 3.0, fuel_rate=1.1086, fuel_units=126, qta_rate=0.5194, muct_pkr=20.0, tv_fee_pkr=0.0)
    assert b.fixed_pkr == 900.00 and b.energy_pkr == pytest.approx(1548.38)
    _check(b, 2719.08, 27.29, 494.35, 3260.72)
    assert b.other_pkr == 20.0  # MUCT sits outside sales tax


def test_unprotected_tax_structure_matches_ke_online_calculator():
    # KE's online calculator (old SRO 1035 rates, 400 units, 1 kW): variable 15,660, surcharges 608 + 1,292,
    # fixed 200, duty 263.40, sales tax 3,244.21, TV licence 35, net 21,302.61. Rates are old; the structure is current.
    cfg = copy.deepcopy(CFG)
    cfg["residential_slabs"]["unprotected"] = [{"upto_units": None, "rate_pkr_per_kwh": 39.15, "fixed_pkr_per_kw_month": 200}]
    cfg["bill_charges"]["surcharge_pkr_per_kwh"]["unprotected"] = (608 + 1292) / 400
    cfg["bill_charges"]["tv_fee_pkr"] = 35.0
    b = bill_for_tier(400, "unprotected", cfg, 1.0, fuel_rate=0.0, qta_rate=0.0)
    assert b.energy_pkr == 15660 and b.duty_pkr == pytest.approx(263.40) and b.sales_tax_pkr == pytest.approx(3244.21)
    assert b.total_pkr == pytest.approx(21302.61, abs=0.011)


def test_tv_licence_is_added_after_sales_tax_and_can_be_overridden():
    on = bill_for_tier(100, "protected", CFG, 1.0)
    off = bill_for_tier(100, "protected", CFG, 1.0, tv_fee_pkr=0.0)
    assert CFG["bill_charges"]["tv_fee_pkr"] == 35.0 and on.other_pkr == 35.0 and off.other_pkr == 0.0
    assert on.total_pkr == pytest.approx(off.total_pkr + 35.0)  # flat: no duty or sales tax on it
    assert on.sales_tax_pkr == off.sales_tax_pkr and on.duty_pkr == off.duty_pkr
    assert on.taxes_pkr == pytest.approx(off.taxes_pkr + 35.0)


def test_tv_licence_does_not_change_solar_saving_per_unit():
    on, _ = displaced_rate_range(350, 100, CFG, 5.0)
    cfg = copy.deepcopy(CFG)
    cfg["bill_charges"]["tv_fee_pkr"] = 0.0
    off, _ = displaced_rate_range(350, 100, cfg, 5.0)
    assert on["base"] == pytest.approx(off["base"])  # a flat fee is the same before and after solar


def test_lifeline_pays_no_fuel_adjustment():
    b = bill_for_tier(80, "lifeline", CFG, 1.0)
    assert b.fuel_adjustment_pkr == 0.0
    assert bill_for_tier(80, "protected", CFG, 1.0).fuel_adjustment_pkr == pytest.approx(80 * 2.86)


def test_negative_fuel_adjustment_not_passed_to_domestic_up_to_300_units():
    # NEPRA 2021 rule: credits reach only households above 300 units (and never lifeline)
    assert bill_for_tier(250, "unprotected", CFG, 1.0, fuel_rate=-0.55).fuel_adjustment_pkr == 0.0
    assert bill_for_tier(150, "protected", CFG, 1.0, fuel_rate=-0.55).fuel_adjustment_pkr == 0.0
    assert bill_for_tier(350, "unprotected", CFG, 1.0, fuel_rate=-0.55).fuel_adjustment_pkr == pytest.approx(-0.55 * 350)
    assert bill_for_tier(80, "lifeline", CFG, 1.0, fuel_rate=-0.55).fuel_adjustment_pkr == 0.0


# ------------------------------------------------------------------ solar saving per displaced unit

def test_avoided_rate_now_includes_adjustments_and_taxes():
    # protected, inside one bracket: saving per kWh = bracket rate + FFCA + QTA + surcharge, plus duty and GST on them
    r, tier = displaced_rate_range(150, 20, CFG, None, True)
    assert tier == "protected"
    per_unit = 13.01 + 2.86 + 1.1948 + 0.43
    assert r["base"] == pytest.approx(per_unit * 1.015 * 1.18, rel=1e-3)


def test_saving_jumps_when_solar_drops_a_bracket():
    # 350 units, solar removes 100 -> 250 (bracket 33.10): saving per unit well above the 350-unit slab rate
    r, tier = displaced_rate_range(350, 100, CFG, None)
    assert tier == "unprotected"
    manual = (bill_for_tier(350, "unprotected", CFG, None).total_pkr
              - bill_for_tier(250, "unprotected", CFG, None).total_pkr) / 100
    assert r["base"] == pytest.approx(manual)
    assert r["base"] > 1.2 * 36.46 * 1.18  # above the plain slab rate with GST
    # staying inside the bracket: saving per unit equals that bracket's per-unit charges with duty and GST
    r2, _ = displaced_rate_range(390, 20, CFG, None)
    assert r2["base"] == pytest.approx((36.46 + 2.86 + 1.1948 + 3.23) * 1.015 * 1.18, rel=1e-3)


def test_fixed_charge_counts_in_base_not_low():
    r, _tier = displaced_rate_range(350, 100, CFG, 5.0)
    assert r["low"] < r["base"] == r["high"]
    # base includes the drop of fixed charge 400 -> 350 Rs/kW on 5 kW over 100 kWh, with sales tax on it
    assert r["base"] - r["low"] == pytest.approx(5 * (400 - 350) * 1.18 / 100, rel=0.02)


def test_tiers_follow_units_load_and_history():
    r, tier = displaced_rate_range(150, 100, CFG, 5.0, True)  # user confirms 6 months <= 200
    assert tier == "protected" and r["low"] == r["base"] == r["high"]
    prot_rate = r["base"]
    r, tier = displaced_rate_range(150, 100, CFG, 5.0, False)  # some month was higher
    assert tier == "unprotected" and r["base"] > 1.5 * prot_rate
    r, tier = displaced_rate_range(150, 100, CFG, 5.0, None)  # unanswered: honest range
    assert tier == "uncertain" and r["low"] == r["base"] == prot_rate < r["high"]
    r, tier = displaced_rate_range(80, 40, CFG, 1.0, None)  # lifeline needs only units and load
    assert tier == "lifeline"
    r, tier = displaced_rate_range(250, 100, CFG, 5.0, True)  # >200 units: never protected
    assert tier == "unprotected"


def test_estimated_bill_uses_tier_rates():
    e = estimated_monthly_bill(150, CFG, 5.0, True)
    assert e.tier == "protected" and e.energy_pkr == pytest.approx(100 * 10.54 + 50 * 13.01)
    assert e.fixed_pkr == pytest.approx(5 * 300)
    assert e.total_pkr == pytest.approx(e.electricity_charges_pkr + e.duty_pkr + e.sales_tax_pkr + e.other_pkr)
    assert e.total_pkr > e.energy_pkr + e.fixed_pkr  # adjustments, surcharge and taxes are in
    e = estimated_monthly_bill(150, CFG, 5.0, None)
    assert e.tier == "unprotected" and e.energy_pkr == pytest.approx(150 * 28.91) and e.fixed_pkr == pytest.approx(5 * 300)
    e = estimated_monthly_bill(80, CFG, 1.0, None)
    assert e.tier == "lifeline" and e.energy_pkr == pytest.approx(50 * 3.95 + 30 * 7.74)


def test_bill_check_uses_tier_rates_and_tolerates_small_differences():
    from technical.decision_rules import evaluate_household_pathway
    base = {"category": "home", "monthly_units": 150, "sanctioned_load_kw": 5.0, "outage_hours": 0,
            "roof_suitable": True, "wants_backup": False}
    unprot = estimated_monthly_bill(150, CFG, 5.0, None).total_pkr
    prot = estimated_monthly_bill(150, CFG, 5.0, True).total_pkr
    # within a few percent of the model (adjustments move month to month) is fine
    ok = evaluate_household_pathway({**base, "actual_monthly_bill_pkr": unprot * 1.05}).bill_reconciliation
    assert ok.material_gap is False
    # a protected household's real bill is far below the standard model -> flagged, with the "below" message
    low = evaluate_household_pathway({**base, "actual_monthly_bill_pkr": prot}).bill_reconciliation
    assert low.material_gap and low.warning.code == "warn.bill_below_model"
    # ...but once the user says they are protected, the same bill is consistent
    same = evaluate_household_pathway({**base, "protected_6mo": True, "actual_monthly_bill_pkr": prot * 1.05}).bill_reconciliation
    assert same.material_gap is False
    # blank sanctioned load -> no fixed charge to model -> the check is skipped, not falsely flagged
    blank = {**base, "sanctioned_load_kw": None, "actual_monthly_bill_pkr": unprot * 1.05}
    assert evaluate_household_pathway(blank).bill_reconciliation is None
    # far above the model -> the old "gap" warning
    hi = evaluate_household_pathway({**base, "actual_monthly_bill_pkr": unprot * 2}).bill_reconciliation
    assert hi.material_gap and hi.warning.code == "warn.bill_gap"


def test_net_billing_uses_slab_rates_and_explains_them():
    from commercial.net_billing import model_net_billing
    res = model_net_billing(4.5, 600, 0.6, 900000, CFG, sanctioned_kw=5.0)
    codes = [n.code for n in res.notes]
    assert "nb.slab_rate" in codes and "nb.protected" not in codes
    low = model_net_billing(1.0, 150, 0.6, 200000, CFG, sanctioned_kw=5.0)
    assert "nb.protected" in [n.code for n in low.notes]  # history unanswered
    yes = model_net_billing(1.0, 150, 0.6, 200000, CFG, sanctioned_kw=5.0, protected_history=True)
    no = model_net_billing(1.0, 150, 0.6, 200000, CFG, sanctioned_kw=5.0, protected_history=False)
    assert "nb.tier_protected" in [n.code for n in yes.notes]
    assert no.annual_savings_pkr > 1.3 * yes.annual_savings_pkr
