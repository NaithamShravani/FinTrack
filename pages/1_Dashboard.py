"""
1_Dashboard.py
--------------
Homepage dashboard for FinTrack displaying dynamic KPI summary cards,
interactive income vs. expense charts, category donut breakdown,
monthly spending trend, highest spending category, budget utilisation
overview, and recent transactions.
"""

from __future__ import annotations

from datetime import date

import pandas as pd
import streamlit as st

from database import get_budgets, get_transactions, has_demo_data, load_demo_data
from utils.calculations import (
    calculate_budget_status,
    calculate_category_breakdown,
    calculate_monthly_summary,
    calculate_summary_metrics,
    format_indian_date,
    format_inr,
    get_date_range_for_filter,
)
from utils.charts import (
    create_expense_donut_chart,
    create_monthly_income_vs_expense_chart,
    create_monthly_spending_trend_chart,
)
from utils.ui_helpers import (
    render_empty_state,
    render_kpi_card,
    render_page_header,
    render_progress_bar,
)

DATE_FILTER_OPTIONS = [
    "This month",
    "Last month",
    "Last 3 months",
    "This year",
    "All time",
]


def render_dashboard() -> None:
    """Render the FinTrack overview dashboard."""
    header_col, filter_col = st.columns([3, 1.2], vertical_alignment="center")
    with header_col:
        render_page_header(
            "Financial Overview",
            "Track your income, expenses, savings rate, and budgets in real time.",
        )
    with filter_col:
        selected_filter = st.selectbox(
            "Date Range",
            DATE_FILTER_OPTIONS,
            index=0,
            key="dashboard_date_filter",
        )

    start_date, end_date = get_date_range_for_filter(selected_filter)
    filtered_df = get_transactions(start_date=start_date, end_date=end_date)
    all_transactions_df = get_transactions()

    # Empty state when database has no transactions at all
    if all_transactions_df.empty:
        render_empty_state(
            "Welcome to FinTrack!",
            "You haven't recorded any transactions yet. Add your first income or expense "
            "on the Transactions page, or load sample data to explore the dashboard.",
            icon="💠",
        )
        col_left, col_mid, col_right = st.columns([1.2, 1, 1.2])
        with col_mid:
            if not has_demo_data():
                if st.button(
                    "Load Sample Data to Explore",
                    type="primary",
                    use_container_width=True,
                ):
                    load_demo_data()
                    st.rerun()
        return

    # Empty state when selected filter has no records
    if filtered_df.empty:
        render_empty_state(
            f"No transactions found for '{selected_filter}'",
            "Try selecting a wider date range such as 'Last 3 months' or 'All time', "
            "or add new transactions for this period.",
            icon="📅",
        )
        return

    # --- 1. KPI Summary Cards ---
    metrics = calculate_summary_metrics(filtered_df)
    balance_tone = "positive" if metrics["total_balance"] >= 0 else "negative"
    savings_tone = (
        "positive"
        if metrics["savings_rate"] >= 20
        else ("accent" if metrics["savings_rate"] > 0 else "negative")
    )

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        render_kpi_card(
            label="Total Balance",
            value=format_inr(metrics["total_balance"]),
            delta_text=f"{metrics['transaction_count']} transactions ({selected_filter})",
            delta_tone=balance_tone,
            icon="💼",
        )
    with c2:
        render_kpi_card(
            label="Total Income",
            value=format_inr(metrics["total_income"]),
            delta_text="Money received",
            delta_tone="positive",
            icon="📈",
        )
    with c3:
        render_kpi_card(
            label="Total Expenses",
            value=format_inr(metrics["total_expenses"]),
            delta_text="Money spent",
            delta_tone="negative",
            icon="💳",
        )
    with c4:
        render_kpi_card(
            label="Savings Rate",
            value=f"{metrics['savings_rate']:.1f}%",
            delta_text=(
                "Healthy savings pace"
                if metrics["savings_rate"] >= 20
                else "Target: 20%+ recommended"
            ),
            delta_tone=savings_tone,
            icon="🎯",
        )

    st.markdown("<div style='height: 1rem;'></div>", unsafe_allow_html=True)

    # --- 2. Charts Row 1: Monthly Income vs Expenses & Category Donut ---
    monthly_df = calculate_monthly_summary(filtered_df)
    category_df = calculate_category_breakdown(filtered_df, tx_type="Expense")

    chart_left, chart_right = st.columns([1.35, 1])

    with chart_left:
        with st.container(border=True):
            st.subheader("Monthly Income vs Expenses")
            if monthly_df.empty:
                st.info("No monthly cash flow data available for this period.")
            else:
                fig_bar = create_monthly_income_vs_expense_chart(monthly_df)
                st.plotly_chart(fig_bar, use_container_width=True)

    with chart_right:
        with st.container(border=True):
            st.subheader("Expense Breakdown by Category")
            if category_df.empty:
                st.info("No expense transactions recorded in this period.")
            else:
                fig_donut = create_expense_donut_chart(category_df)
                st.plotly_chart(fig_donut, use_container_width=True)

    # --- 3. Charts Row 2: Monthly Spending Trend + Highest Category & Budget Overview ---
    trend_col, budget_col = st.columns([1.25, 1])

    with trend_col:
        with st.container(border=True):
            st.subheader("Monthly Spending Trend")
            if monthly_df.empty or (monthly_df["expenses"].sum() == 0):
                st.info("No expense trend available for this period.")
            else:
                fig_trend = create_monthly_spending_trend_chart(monthly_df)
                st.plotly_chart(fig_trend, use_container_width=True)

        # Highest spending category highlight card
        with st.container(border=True):
            st.subheader("Highest Spending Category")
            top_cat = metrics["highest_spending_category"]
            top_amt = metrics["highest_spending_amount"]
            if top_cat:
                share = (
                    (top_amt / metrics["total_expenses"] * 100.0)
                    if metrics["total_expenses"] > 0
                    else 0.0
                )
                h1, h2 = st.columns([1.5, 1])
                with h1:
                    st.markdown(f"### {top_cat}")
                    st.caption(
                        f"Accounts for **{share:.1f}%** of total expenses in '{selected_filter}'."
                    )
                with h2:
                    st.metric("Category Total", format_inr(top_amt))
            else:
                st.info("No expense categories found in the selected period.")

    with budget_col:
        with st.container(border=True):
            # Determine relevant month/year for budget overview
            ref_date = date.today()
            if selected_filter == "Last month" and start_date is not None:
                budget_month, budget_year = start_date.month, start_date.year
            else:
                budget_month, budget_year = ref_date.month, ref_date.year

            month_label = date(budget_year, budget_month, 1).strftime("%b %Y")
            st.subheader(f"Budget Utilisation ({month_label})")

            budgets_df = get_budgets(month=budget_month, year=budget_year)
            budget_status_df = calculate_budget_status(
                budgets_df, all_transactions_df, budget_month, budget_year
            )

            if budget_status_df.empty:
                st.info(
                    f"No budgets configured for {month_label}. "
                    "Visit the Budgets page to set monthly limits."
                )
            else:
                for _, b_row in budget_status_df.head(6).iterrows():
                    pct = float(b_row["percent_used"])
                    status = str(b_row["status"])
                    bar_color = (
                        "#E11D48"
                        if status == "Exceeded"
                        else (
                            "#EA580C"
                            if status == "Critical"
                            else ("#D97706" if status == "Warning" else "#4F46E5")
                        )
                    )
                    badge = (
                        "🔴 Exceeded"
                        if status == "Exceeded"
                        else (
                            "🟠 90%+ Used"
                            if status == "Critical"
                            else ("🟡 75%+ Used" if status == "Warning" else "🟢 On Track")
                        )
                    )
                    st.markdown(
                        f"**{b_row['category']}** · {badge}  \n"
                        f"<span style='color:#64748B; font-size:0.85rem;'>"
                        f"{format_inr(b_row['spent'])} of {format_inr(b_row['monthly_limit'])} "
                        f"({pct:.1f}%)</span>",
                        unsafe_allow_html=True,
                    )
                    render_progress_bar(pct, color=bar_color)

    # --- 4. Recent Transactions Table ---
    with st.container(border=True):
        st.subheader("Recent Transactions")
        recent_df = filtered_df.head(8).copy()
        display_df = pd.DataFrame(
            {
                "Date": recent_df["date"].apply(format_indian_date),
                "Title": recent_df["title"],
                "Category": recent_df["category"],
                "Type": recent_df["type"],
                "Payment Method": recent_df["payment_method"],
                "Amount": recent_df.apply(
                    lambda r: (
                        f"+{format_inr(r['amount'])}"
                        if r["type"] == "Income"
                        else f"-{format_inr(r['amount'])}"
                    ),
                    axis=1,
                ),
            }
        )
        st.dataframe(display_df, use_container_width=True, hide_index=True)


render_dashboard()
