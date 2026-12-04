"""
ui_helpers.py
-------------
Reusable UI components for FinTrack pages (KPI cards, page headers,
empty-state blocks, and budget/goal progress bars).
"""

from __future__ import annotations

import html
from pathlib import Path

import streamlit as st


def inject_custom_css(css_path: Path | str) -> None:
    """Load and inject custom CSS into the Streamlit app."""
    path = Path(css_path)
    if path.exists():
        css = path.read_text(encoding="utf-8")
        st.markdown(f"<style>{css}</style>", unsafe_allow_html=True)


def render_page_header(title: str, subtitle: str) -> None:
    """Render a consistent SaaS-style page title and subtitle."""
    safe_title = html.escape(title)
    safe_subtitle = html.escape(subtitle)
    st.markdown(
        f"""
        <div class="page-header">
            <h1 class="page-title">{safe_title}</h1>
            <p class="page-subtitle">{safe_subtitle}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_kpi_card(
    label: str,
    value: str,
    delta_text: str = "",
    delta_tone: str = "neutral",
    icon: str = "",
) -> None:
    """
    Render a styled KPI metric card.
    delta_tone: 'positive' | 'negative' | 'neutral' | 'accent'
    """
    tone_class = {
        "positive": "kpi-positive",
        "negative": "kpi-negative",
        "accent": "kpi-accent",
    }.get(delta_tone, "kpi-neutral")

    safe_label = html.escape(label)
    safe_value = html.escape(value)
    safe_delta = html.escape(delta_text)
    safe_icon = html.escape(icon)

    delta_html = (
        f'<div class="kpi-delta {tone_class}">{safe_delta}</div>'
        if delta_text
        else ""
    )

    st.markdown(
        f"""
        <div class="kpi-card">
            <div class="kpi-label">
                <span>{safe_label}</span>
                <span>{safe_icon}</span>
            </div>
            <div class="kpi-value">{safe_value}</div>
            {delta_html}
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_empty_state(title: str, description: str, icon: str = "📭") -> None:
    """Render a friendly empty-state card when no records are present."""
    st.markdown(
        f"""
        <div class="empty-state">
            <div class="empty-state-icon">{html.escape(icon)}</div>
            <div class="empty-state-title">{html.escape(title)}</div>
            <div class="empty-state-desc">{html.escape(description)}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_progress_bar(percentage: float, color: str = "#4F46E5") -> None:
    """Render a smooth rounded HTML progress bar."""
    clamped = max(0.0, min(100.0, float(percentage)))
    st.markdown(
        f"""
        <div class="progress-track">
            <div class="progress-fill" style="width: {clamped:.1f}%; background-color: {color};"></div>
        </div>
        """,
        unsafe_allow_html=True,
    )
