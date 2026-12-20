from core.answers import default_answers
from core.enums import Category, SolarStatus
from core.questions import QUESTIONS, get_question, visible_questions


def test_visibility_rules():
    home = default_answers()
    assert visible_questions(home)[-1] == "essential_appliances"
    assert "essential_appliances" not in visible_questions({**home, "wants_backup": False})
    assert visible_questions({**home, "category": Category.COMMERCIAL}) == ["language", "ke", "category"]


def test_question_ids_and_widget_keys_are_unique_and_known_kinds():
    assert len({q.id for q in QUESTIONS}) == len(QUESTIONS)
    assert {q.kind for q in QUESTIONS} <= {"choice", "number", "slider", "toggle", "appliances"}
    for q in QUESTIONS:
        if q.kind == "choice":
            assert q.options, q.id
        if q.kind in ("number", "slider"):
            assert q.min is not None and q.max is not None and q.step and q.label_key, q.id


def test_solar_status_derives_agreement_date():
    derive = get_question("solar_status").derive
    assert derive(SolarStatus.NONE) == {"solar_approval_date": None}
    assert derive(SolarStatus.BEFORE) == {"solar_approval_date": "2026-02-09"}
    assert derive(SolarStatus.AFTER)["solar_approval_date"] > "2026-02-09"


def test_default_answers_are_never_shared_between_sessions():
    a, b = default_answers(), default_answers()
    a["essential_appliances"]["Ceiling Fan"] = 99
    a["custom_loads"].append({"name": "x"})
    assert b["essential_appliances"]["Ceiling Fan"] == 3 and b["custom_loads"] == []


def test_protected_question_only_asked_at_or_below_200_units():
    base = default_answers()
    assert "protected_history" not in visible_questions({**base, "monthly_units": 250})
    assert "protected_history" not in visible_questions({**base, "monthly_units": 0})
    assert "protected_history" in visible_questions({**base, "monthly_units": 200})
    assert "protected_history" not in visible_questions({**base, "monthly_units": 150, "category": Category.COMMERCIAL})
    order = visible_questions({**base, "monthly_units": 150})
    assert order.index("protected_history") == order.index("monthly_units") + 1


def test_protected_answer_flows_into_the_report():
    from core.report import build_report
    a = {**default_answers(), "monthly_units": 150}
    yes = build_report({**a, "protected_6mo": True}).net_billing
    no = build_report({**a, "protected_6mo": False}).net_billing
    assert no.annual_savings_pkr > 1.3 * yes.annual_savings_pkr


def test_unsure_answer_is_treated_as_unknown():
    from core.report import build_report
    a = {**default_answers(), "monthly_units": 150}
    unsure = build_report({**a, "protected_6mo": "unsure"}).net_billing
    unset = build_report({**a, "protected_6mo": None}).net_billing
    assert unsure.annual_savings_pkr == unset.annual_savings_pkr
    assert "nb.protected" in [n.code for n in unsure.notes]


def test_sanctioned_load_has_no_default_and_blank_means_unknown():
    assert default_answers()["sanctioned_load_kw"] is None
    q = get_question("sanctioned_load")
    assert q.allow_empty and q.default is None


def test_blank_sanctioned_load_skips_fixed_charge_lifeline_and_cap():
    from core.report import build_report
    a = {**default_answers(), "monthly_units": 80, "sanctioned_load_kw": None}
    r = build_report(a)
    codes = [n.code for n in r.net_billing.notes]
    assert "nb.no_sanctioned" in codes and "nb.tier_lifeline" not in codes
    assert not r.decision.pv_capped_by_sanctioned_load
    with_kw = build_report({**a, "sanctioned_load_kw": 1.0})
    assert "nb.tier_lifeline" in [n.code for n in with_kw.net_billing.notes]
    assert "nb.no_sanctioned" not in [n.code for n in with_kw.net_billing.notes]
