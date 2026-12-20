"""Small reusable page pieces (brand header, progress bar, footer)."""
from __future__ import annotations

import streamlit as st

from ui import visuals
from ui.strings import t


def render_brand_header(tag: str | None = None) -> None:
    st.markdown(
        f"""
        <div class="brand-row">
          <div class="brand-mark">☀️</div>
          <div>
            <div class="brand-name">Karachi Roshni Guide</div>
            <div class="brand-subtitle">{t("brand.subtitle")}</div>
          </div>
          <div class="brand-spacer"></div>
          <div class="brand-tag">{tag or t("brand.tag")}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_progress(index: int, total: int, stage: str | None = None) -> None:
    """Progress bar; with `stage` (a core.questions.STAGES id) it also shows the four milestone chips."""
    pct = int(((index + 1) / max(1, total)) * 100)
    chips = visuals.stage_chips_html(stage, t) if stage else ""
    st.markdown(
        f"""
        <div class="progress-meta">
          <span>{t("wizard.step", n=index + 1, total=total)}</span>
          <span>{pct}%</span>
        </div>
        <div class="progress-track">
          <div class="progress-fill" style="width:{pct}%;"></div>
        </div>
        {chips}
        """,
        unsafe_allow_html=True,
    )


def render_slab_gauge(units: float) -> None:
    st.markdown(visuals.slab_gauge_html(units, t), unsafe_allow_html=True)


def render_cutoff_timeline(chosen_iso: str | None) -> None:
    st.markdown(visuals.cutoff_timeline_html(t, chosen_iso), unsafe_allow_html=True)


def render_outage_meter(hours: float) -> None:
    st.markdown(visuals.outage_meter_html(hours, t), unsafe_allow_html=True)


def render_kpi_grid(items: list[tuple[str, str, str]], tones: list[str] | None = None) -> None:
    st.markdown(visuals.kpi_grid_html(items, tones), unsafe_allow_html=True)


def render_info_cards(texts: list[str], tone: str = "warn") -> None:
    if texts:
        st.markdown(visuals.info_cards_html(texts, tone), unsafe_allow_html=True)


def render_footer() -> None:
    st.markdown(f'<div class="roshni-footer">{t("footer.body")}</div>', unsafe_allow_html=True)
