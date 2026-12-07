from pathlib import Path
import streamlit as st
from config import BASE_DIR, DEFAULT_PRODUCT_IMG


def resolve_product_image(image_path: str | None) -> str:
    if image_path:
        candidate = BASE_DIR / image_path
        if candidate.exists() and candidate.is_file():
            return str(candidate)
    if DEFAULT_PRODUCT_IMG.exists():
        return str(DEFAULT_PRODUCT_IMG)
    return ""


def render_kpi_card(label: str, value: str) -> None:
    st.markdown(
        f"""
        <div class="kpi-card">
            <div class="kpi-label">{label}</div>
            <div class="kpi-value">{value}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )
