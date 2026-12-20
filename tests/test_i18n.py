"""Guards for the bilingual UI: no missing, mismatched or untranslated text."""
import itertools
import re

import pytest

import i18n
from commercial.financial_analysis import estimate_capex_pkr, load_json, TARIFF_PATH
from commercial.net_billing import model_net_billing
from core.answers import default_answers
from core.enums import BillingRegime, Category, Confidence, Language, Pathway, SolarStatus
from core.messages import msg
from core.questions import QUESTIONS, visible_questions
from technical.decision_rules import evaluate_household_pathway
from technical.load_calculations import appliance_label, load_appliance_database

PLACEHOLDER = re.compile(r"\{(\w+)(?::[^}]*)?\}")
BASE = default_answers()
EN, UR = Language.EN.value, Language.UR.value


def test_every_language_has_exactly_the_same_keys():
    reference = set(i18n.CATALOGS[EN])
    for lang, catalog in i18n.CATALOGS.items():
        assert set(catalog) == reference, f"{lang}: missing {reference - set(catalog)}, extra {set(catalog) - reference}"


def test_no_empty_text_and_placeholders_match_english():
    for lang, catalog in i18n.CATALOGS.items():
        for key, text in catalog.items():
            assert text.strip(), f"{lang}:{key} is empty"
            assert set(PLACEHOLDER.findall(text)) == set(PLACEHOLDER.findall(i18n.CATALOGS[EN][key])), f"{lang}:{key}"


def test_every_question_has_title_help_and_option_labels():
    for q in QUESTIONS:
        assert i18n.has(f"q.{q.id}.title") and i18n.has(f"q.{q.id}.help"), q.id
        for _, label_key in q.options:
            assert i18n.has(label_key), label_key
        if q.label_key:
            assert i18n.has(q.label_key), q.label_key
        if q.unit_key:
            assert i18n.has(q.unit_key), q.unit_key


def test_every_enum_member_has_a_label():
    for member in (*Pathway, *Confidence):
        for lang in i18n.CATALOGS:
            assert i18n.label(member, lang) != member.value, (member, lang)


def test_language_is_the_first_question():
    assert visible_questions(BASE)[0] == "language"


def test_translate_formats_and_falls_back():
    assert i18n.translate("wizard.step", EN, n=2, total=9) == "STEP 2 OF 9"
    assert i18n.translate("wizard.step", UR, n=2, total=9) == "QADAM 2 / 9"
    assert i18n.translate("no.such.key", EN) == "no.such.key"  # visible, never a crash
    assert i18n.translate("wizard.step", "xx", n=1, total=2) == "STEP 1 OF 2"  # unknown language -> English
    assert i18n.translate("wizard.step", EN) == "STEP {n} OF {total}"  # missing params never raise


def test_appliance_labels_come_from_the_data_file():
    assert appliance_label("Ceiling Fan", UR) == "Chhat ka pankha"
    assert appliance_label("Ceiling Fan", EN) == "Ceiling Fan"
    assert appliance_label("Some New Appliance", UR) == "Some New Appliance"
    for item in load_appliance_database()["appliances"]:
        assert item["labels"]["ur"].strip(), item["name"]


def _scenarios():
    return [
        {},
        {"is_ke_consumer": False},
        {"roof_suitable": False},
        {"roof_suitable": False, "wants_backup": False},
        {"wants_backup": False, "monthly_units": 150},
        {"wants_backup": False, "monthly_units": 600, "sanctioned_load_kw": 10},
        {"night_outage": True, "outage_hours": 5},
        {"roof_area_m2": 10.0},
        {"sanctioned_load_kw": 1.0},
        {"actual_monthly_bill_pkr": 20000},
        {"actual_monthly_bill_pkr": 1000},
        {"solar_status": SolarStatus.BEFORE, "solar_approval_date": "2026-02-09"},
        {"solar_status": SolarStatus.BEFORE, "solar_approval_date": None},
        {"monthly_units": None},
        {"category": Category.COMMERCIAL},
        {"actual_monthly_bill_pkr": 30000, "modelled_monthly_bill_pkr": 10000},
    ]


def _engine_messages():
    cfg = load_json(TARIFF_PATH)
    found = set()
    for extra in _scenarios():
        d = evaluate_household_pathway({**BASE, **extra})
        for field in (d.why_this_path, d.counterfactuals, d.warnings, d.do_now, d.verify_next, [d.headline]):
            found.update(field)
        if d.indicative_pv_kw > 0:
            capex = estimate_capex_pkr(d.indicative_pv_kw, d.indicative_battery_kwh)
            nb = model_net_billing(d.indicative_pv_kw, 250.0, d.direct_use_ratio, capex, cfg,
                                   regime=d.billing_regime, retail_override=d.effective_rate_pkr)
            found.update(nb.notes)
    for regime in BillingRegime:
        found.update(model_net_billing(2.0, 250, 0.6, 400000, cfg, regime=regime, retail_override=50.0).notes)
    return found


def test_every_engine_message_is_translated_and_renders_with_its_numbers():
    messages = _engine_messages()
    assert len(messages) > 20
    for m in messages:
        for lang in i18n.CATALOGS:
            assert i18n.has(f"msg.{m.code}", lang), f"{lang}: msg.{m.code}"
            text = i18n.render(m, lang)
            assert "{" not in text, f"{lang}: {m.code} did not format: {text}"


def test_rewording_english_cannot_break_other_languages():
    m = msg("warn.sanctioned_cap", pv=1.0, raw=1.9)
    assert "1.00" in i18n.render(m, UR) and "1.90" in i18n.render(m, UR)


def test_pairs_of_languages_render_different_text():
    m = msg("warn.islanding")
    assert i18n.render(m, EN) != i18n.render(m, UR)
