"""
4_Analytics.py
--------------
Dedicated Analytics & Reports page for FinTrack featuring interactive
Plotly visualizations, date-range filtering, key financial ratios, and
100% data-driven observations derived from actual SQLite transactions.
"""

from __future__ import annotations

from datetime import date, datetime

import pandas as pd
import streamlit as st

from database import get_transactions
from utils.calculations import (
    calculate_analytics_kpis,
    calculate_category_breakdown,
    calculate_daily_spending,
    calculate_monthly_summary,
    calculate_summary_metrics,
    format_inr,
)
from utils.charts import (
    create_daily_spending_chart,
    create_expense_donut_chart,
    create_monthly_income_vs_expense_chart,
    create_monthly_savings_trend_chart,
    create_top_categories_bar_chart,
)
from utils.ui_helpers import render_empty_state, render_kpi_card, render_page_header


def render_analytics_page() -> None:
    """Render the Analytics and Financial Reports page."""
    render_page_header(
        "Analytics & Reports",
        "Explore spending trends, category distributions, savings momentum, and key ratios.",
    )

    all_df = get_transactions()
    if all_df.empty:
        render_empty_state(
            "No Data to Analyze",
            "Record some income and expense transactions first, or load sample data "
            "from the sidebar to see detailed analytics.",
            icon="📈",
        )
        return

    min_db_date = datetime.strptime(str(all_df["date"].min()), "%Y-%m-%d").date()
    max_db_date = datetime.strptime(str(all_df["date"].max()), "%Y-%m-%d").date()

    # Date Range Filter Bar
    with st.container(border=True):
        f1, f2 = st.columns(2)
        with f1:
            start_date = st.date_input(
                "Start Date",
                value=min_db_date,
                format="DD/MM/YYYY",
                key="analytics_start_date",
            )
        with f2:
            end_date = st.date_input(
                "End Date",
                value=max(max_db_date, date.today()),
                format="DD/MM/YYYY",
                key="analytics_end_date",
            )

    if start_date > end_date:
        st.error("Start Date cannot be later than End Date.")
        return

    filtered_df = get_transactions(start_date=start_date, end_date=end_date)
    if filtered_df.empty:
        render_empty_state(
            "No Transactions in Selected Date Range",
            "Widen the start or end date to generate analytics and reports.",
            icon="📅",
        )
        return

    summary = calculate_summary_metrics(filtered_df)
    kpis = calculate_analytics_kpis(filtered_df)
    monthly_df = calculate_monthly_summary(filtered_df)
    category_df = calculate_category_breakdown(filtered_df, tx_type="Expense")
    daily_df = calculate_daily_spending(filtered_df)

    # --- Key Analytics KPI Cards ---
    ratio_val = kpis["income_to_expense_ratio"]
    ratio_str = f"{ratio_val:.2f}x" if ratio_val is not None else "N/A"
    ratio_delta = (
        "Income exceeds expenses"
        if (ratio_val is not None and ratio_val >= 1.0)
        else (
            "Expenses exceed income"
            if ratio_val is not None
            else "No expenses recorded"
        )
    )
    ratio_tone = (
        "positive"
        if (ratio_val is not None and ratio_val >= 1.0)
        else ("negative" if ratio_val is not None else "neutral")
    )

    highest_month = kpis["highest_spending_month"] or "None"
    highest_month_amt = kpis["highest_spending_month_amount"]

    k1, k2, k3, k4 = st.columns(4)
    with k1:
        render_kpi_card(
            "Avg. Monthly Expenses",
            format_inr(kpis["average_monthly_expense"]),
            "Across active expense months",
            "accent",
            "📉",
        )
    with k2:
        render_kpi_card(
            "Highest Spending Month",
            highest_month,
            format_inr(highest_month_amt) if kpis["highest_spending_month"] else "No expenses",
            "negative" if highest_month_amt > 0 else "neutral",
            "🔥",
        )
    with k3:
        render_kpi_card(
            "Income-to-Expense Ratio",
            ratio_str,
            ratio_delta,
            ratio_tone,
            "⚖️",
        )
    with k4:
        render_kpi_card(
            "Net Period Savings",
            format_inr(summary["total_balance"]),
            f"Savings rate: {summary['savings_rate']:.1f}%",
            "positive" if summary["total_balance"] >= 0 else "negative",
            "💰",
        )

    st.markdown("<div style='height: 1rem;'></div>", unsafe_allow_html=True)

    # --- Row 1: Monthly Income vs Expenses & Monthly Savings Trend ---
    r1_left, r1_right = st.columns(2)
    with r1_left:
        with st.container(border=True):
            st.subheader("1. Monthly Income vs Expenses")
            st.plotly_chart(
                create_monthly_income_vs_expense_chart(monthly_df),
                use_container_width=True,
            )
    with r1_right:
        with st.container(border=True):
            st.subheader("2. Monthly Savings Trend")
            st.plotly_chart(
                create_monthly_savings_trend_chart(monthly_df),
                use_container_width=True,
            )

    # --- Row 2: Category Distribution & Top 5 Expense Categories ---
    r2_left, r2_right = st.columns(2)
    with r2_left:
        with st.container(border=True):
            st.subheader("3. Category-wise Expense Distribution")
            if category_df.empty:
                st.info("No expense transactions in this date range.")
            else:
                st.plotly_chart(
                    create_expense_donut_chart(category_df),
                    use_container_width=True,
                )

    with r2_right:
        with st.container(border=True):
            st.subheader("4. Top 5 Expense Categories")
            top_5_df = kpis["top_5_categories"]
            if top_5_df.empty:
                st.info("No expense categories to rank in this date range.")
            else:
                st.plotly_chart(
                    create_top_categories_bar_chart(top_5_df),
                    use_container_width=True,
                )

    # --- Row 3: Daily Spending Trend ---
    with st.container(border=True):
        st.subheader("5. Daily Spending Trend")
        if daily_df.empty:
            st.info("No daily expense records available in the selected range.")
        else:
            st.plotly_chart(
                create_daily_spending_chart(daily_df),
                use_container_width=True,
            )

    # --- Row 4: Financial Summary & Data-Driven Observations + Breakdown Table ---
    sum_col, tbl_col = st.columns([1.15, 1])

    with sum_col:
        with st.container(border=True):
            st.subheader("Financial Summary & Observations")
            st.caption(
                "Generated directly from your filtered database transactions."
            )
            observations = kpis["observations"]
            if not observations:
                st.info("Add more transactions to generate financial observations.")
            else:
                for obs in observations:
                    st.markdown(f"- {obs}")

            st.divider()
            st.markdown(
                f"**Period Totals:** Income {format_inr(summary['total_income'])} · "
                f"Expenses {format_inr(summary['total_expenses'])} · "
                f"Transactions: {summary['transaction_count']}"
            )

    with tbl_col:
        with st.container(border=True):
            st.subheader("Top Expense Categories Breakdown")
            if category_df.empty:
                st.info("No expense data available.")
            else:
                cat_table = pd.DataFrame(
                    {
                        "Category": category_df["category"],
                        "Transactions": category_df["count"],
                        "Total Spent": category_df["amount"].apply(format_inr),
                        "Share (%)": category_df["percentage"].apply(
                            lambda x: f"{x:.1f}%"
                        ),
                    }
                )
                st.dataframe(cat_table, use_container_width=True, hide_index=True)


render_analytics_page()
