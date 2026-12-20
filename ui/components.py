"""Small reusable page pieces (brand header, progress bar, footer)."""
from __future__ import annotations

import streamlit as st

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


def render_progress(index: int, total: int) -> None:
    pct = int(((index + 1) / max(1, total)) * 100)
    st.markdown(
        f"""
        <div class="progress-meta">
          <span>{t("wizard.step", n=index + 1, total=total)}</span>
          <span>{pct}%</span>
        </div>
        <div class="progress-track">
          <div class="progress-fill" style="width:{pct}%;"></div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_footer() -> None:
    st.markdown(f'<div class="roshni-footer">{t("footer.body")}</div>', unsafe_allow_html=True)
