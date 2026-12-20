"""Results page. All visible text comes from the i18n catalogs; engine output goes through tr()."""
from __future__ import annotations

import html
from typing import Any, Callable

import streamlit as st

from core.export import badge_unit, badge_value, build_export_text
from core.report import Report
from services.ai_summary import build_facts, get_recap
from ui.components import render_brand_header, render_info_cards, render_kpi_grid
from ui.strings import current_language, t, tr
from ui.voice import listen_button, voice_enabled


def _bullet_card(items: list[Any]) -> str:
    li = "".join(f"<li>{html.escape(tr(item))}</li>" for item in items)
    return f'<div class="roshni-card summary-card"><ul>{li}</ul></div>'


def _kicker(key: str) -> None:
    st.markdown(f'<div class="result-kicker">{t(key)}</div>', unsafe_allow_html=True)


def _render_badges(report: Report) -> None:
    badges = report.badges
    for row in range(0, len(badges), 3):
        for col, b in zip(st.columns(3), badges[row:row + 3]):
            with col:
                st.metric(t(b.label), f"{badge_value(b, current_language())} {badge_unit(b, current_language())}".strip())
                st.caption(t(f"kind.{b.kind}") + (f" · {b.source_date}" if b.source_date else ""))


def _render_net_billing(report: Report) -> None:
    nb = report.net_billing
    _kicker("res.nb_title")
    render_kpi_grid(
        [
            (t("res.m.savings"), t("res.m.pkr", v=f"{nb.annual_savings_pkr:,}"), t("kpi.sub.savings")),
            (t("res.m.self"), t("res.m.kwh_year", v=f"{nb.self_consumed_kwh:,}"), t("kpi.sub.self")),
            (t("res.m.export"), t("res.m.kwh_year", v=f"{nb.exported_kwh:,}"), t("kpi.sub.export")),
        ],
        tones=["safe", "", "gold"],
    )
    na = t("res.na")
    sc = nb.scenarios
    st.caption(t(
        "res.payback",
        base=sc.get("base", {}).get("payback_years") or na,
        low=sc["optimistic"]["payback_years"] or na,  # shortest payback first: "3.6 to 7.2 years"
        high=sc["pessimistic"]["payback_years"] or na,
    ))
    if nb.legacy_equivalent_pkr > nb.annual_savings_pkr:
        st.caption(t("res.legacy", v=f"{nb.legacy_equivalent_pkr:,}"))
    for note in nb.notes:
        st.caption("• " + tr(note))
    st.caption(t("res.nb_source"))
    if report.tariff_cfg.get("net_billing", {}).get("is_sample_assumption"):
        st.caption(t("res.nb_sample"))


def render_results(
    report: Report,
    *,
    is_stale_draft: bool = False,
    language: str | None = None,
    on_restart: Callable[[], None] | None = None,
) -> None:
    decision = report.decision
    language = language or current_language()
    render_brand_header(t("brand.tag.results"))

    if is_stale_draft:
        st.warning(t("res.stale"))

    st.markdown(
        f"""
        <div class="roshni-card result-card">
          <div class="roshni-badge">{html.escape(tr(decision.pathway).upper())} · {html.escape(tr(decision.confidence).upper())}</div>
          <h2>{html.escape(tr(decision.headline))}</h2>
        </div>
        """,
        unsafe_allow_html=True,
    )

    _render_badges(report)

    _kicker("res.why")
    st.markdown(_bullet_card(decision.why_this_path), unsafe_allow_html=True)
    render_info_cards([tr(w) for w in decision.warnings], "warn")
    if decision.counterfactuals:
        _kicker("res.what_changes")
        st.markdown(_bullet_card(decision.counterfactuals), unsafe_allow_html=True)
    if report.net_billing is not None:
        _render_net_billing(report)

    # Plain-language recap: Groq if a key is configured, otherwise a built-in sentence.
    offline_text = t("recap.offline", headline=tr(decision.headline))
    with st.expander(t("res.recap"), expanded=True):
        with st.spinner(t("res.recap_spinner")):
            recap = get_recap(build_facts(decision, report.net_billing, report.capex_pkr), language, offline_text)
        st.write(recap.text)
        if voice_enabled():
            listen_button(recap.text, key="vl_recap", label_key="voice.read_recap")
        st.caption(t({"ai": "res.recap_ai", "offline": "res.recap_offline", "fallback": "res.recap_fallback"}[recap.source]))

    st.markdown('<div class="bottom-actions">', unsafe_allow_html=True)
    st.download_button(
        t("res.download"),
        data=build_export_text(decision, report.badges, ai_summary=recap.text, lang=language),
        file_name="roshni_action_plan.txt",
        mime="text/plain",
        use_container_width=True,
    )
    if callable(on_restart) and st.button(t("btn.restart"), use_container_width=True):
        on_restart()
        st.rerun()  # without this the old results stay on screen until the next click
    st.markdown("</div>", unsafe_allow_html=True)
