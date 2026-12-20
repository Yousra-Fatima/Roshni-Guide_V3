from core.answers import default_answers
from core.enums import Language
from core.export import build_export_text
from core.report import build_report


def test_report_is_complete_and_language_neutral():
    r = build_report(default_answers())
    assert r.decision.indicative_pv_kw > 0 and r.net_billing is not None and r.capex_pkr > 0
    assert [b.label for b in r.badges][:3] == ["badge.daily_usage", "badge.pv", "badge.capex"]


def test_report_without_solar_has_no_net_billing():
    r = build_report({**default_answers(), "roof_suitable": False})
    assert r.net_billing is None and r.decision.indicative_pv_kw == 0


def test_export_text_in_both_languages_has_no_leftover_keys():
    r = build_report(default_answers())
    for lang in Language:
        text = build_export_text(r.decision, r.badges, ai_summary="recap", lang=lang.value)
        assert "badge." not in text and "msg." not in text and "kind." not in text
        assert "recap" in text
    assert "Pathway:" in build_export_text(r.decision, r.badges, lang="en")
    assert "Raasta:" in build_export_text(r.decision, r.badges, lang="ur")
