"""Applies the visual theme. All styling lives in ui/theme.css (edit it like a normal CSS file)."""
from pathlib import Path

import streamlit as st

CSS_PATH = Path(__file__).with_name("theme.css")


def apply_theme() -> None:
    st.markdown(f"<style>\n{CSS_PATH.read_text(encoding='utf-8')}\n</style>", unsafe_allow_html=True)
