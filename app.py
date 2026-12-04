"""
app.py
------
Main entry point for FinTrack — Personal Finance & Expense Analytics Dashboard.
Initializes the SQLite database, applies custom SaaS styling, configures
sidebar navigation across all modules, and provides sample/demo data controls.
"""

from __future__ import annotations

from pathlib import Path

import streamlit as st

from database import clear_demo_data, has_demo_data, init_db, load_demo_data
from utils.ui_helpers import inject_custom_css

BASE_DIR = Path(__file__).resolve().parent


def render_sidebar_chrome() -> None:
    """Render FinTrack branding and demo data controls in the sidebar."""
    with st.sidebar:
        st.markdown(
            """
            <div class="fintrack-brand">
                <div class="fintrack-logo">
                    <span class="fintrack-logo-badge">₹</span>
                    <span>FinTrack</span>
                </div>
                <div class="fintrack-tagline">
                    Understand your money. Control your future.
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        st.divider()
        st.caption("Quick Demo Controls")

        demo_active = has_demo_data()
        if not demo_active:
            if st.button(
                "Load Sample Data",
                use_container_width=True,
                help="Populate realistic transactions, budgets, and goals to explore FinTrack.",
            ):
                counts = load_demo_data()
                st.toast(
                    f"Loaded {counts['transactions']} transactions, "
                    f"{counts['budgets']} budgets, and {counts['savings_goals']} goals.",
                    icon="✨",
                )
                st.rerun()
        else:
            st.info("Demo data is currently active.", icon="ℹ️")
            if st.button(
                "Clear Demo Data",
                use_container_width=True,
                help="Remove seeded sample records while keeping your own entries.",
            ):
                deleted = clear_demo_data()
                st.toast(f"Removed {deleted} demo records.", icon="🧹")
                st.rerun()


def main() -> None:
    """Configure Streamlit app and run the selected navigation page."""
    st.set_page_config(
        page_title="FinTrack — Personal Finance Dashboard",
        page_icon="💠",
        layout="wide",
        initial_sidebar_state="expanded",
    )

    # Ensure database and tables exist on first launch
    init_db()

    # Load custom SaaS light-theme styling
    inject_custom_css(BASE_DIR / "assets" / "styles.css")

    pages = [
        st.Page(
            "pages/1_Dashboard.py",
            title="Dashboard",
            icon=":material/dashboard:",
            default=True,
        ),
        st.Page(
            "pages/2_Transactions.py",
            title="Transactions",
            icon=":material/receipt_long:",
        ),
        st.Page(
            "pages/3_Budgets.py",
            title="Budgets",
            icon=":material/account_balance_wallet:",
        ),
        st.Page(
            "pages/4_Analytics.py",
            title="Analytics",
            icon=":material/analytics:",
        ),
        st.Page(
            "pages/5_Savings_Goals.py",
            title="Savings Goals",
            icon=":material/savings:",
        ),
    ]

    pg = st.navigation(pages)
    render_sidebar_chrome()
    pg.run()


if __name__ == "__main__":
    main()
