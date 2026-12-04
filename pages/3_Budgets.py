"""
3_Budgets.py
------------
Monthly Overall and Category Budget Management page for FinTrack.
Tracks actual spending against budget limits with automated alerts at
75%, 90%, and >100% usage thresholds.
"""

from __future__ import annotations

import calendar
from datetime import date

import streamlit as st

from database import (
    delete_budget,
    get_budgets,
    get_transactions,
    update_budget,
    upsert_budget,
)
from utils.calculations import calculate_budget_status, format_inr
from utils.ui_helpers import (
    render_empty_state,
    render_kpi_card,
    render_page_header,
    render_progress_bar,
)
from utils.validators import EXPENSE_CATEGORIES, validate_budget

BUDGET_CATEGORIES = ["Overall"] + EXPENSE_CATEGORIES


def render_budgets_page() -> None:
    """Render the Monthly Budgets management page."""
    render_page_header(
        "Monthly Budgets",
        "Set overall and category spending limits with real-time threshold alerts.",
    )

    today = date.today()
    sel_col1, sel_col2, _ = st.columns([1, 1, 2])
    with sel_col1:
        selected_month = st.selectbox(
            "Month",
            options=list(range(1, 13)),
            index=today.month - 1,
            format_func=lambda m: calendar.month_name[m],
            key="budget_month_select",
        )
    with sel_col2:
        year_options = list(range(today.year - 2, today.year + 3))
        selected_year = st.selectbox(
            "Year",
            options=year_options,
            index=year_options.index(today.year),
            key="budget_year_select",
        )

    month_label = f"{calendar.month_name[selected_month]} {selected_year}"
    budgets_df = get_budgets(month=selected_month, year=selected_year)
    transactions_df = get_transactions()
    status_df = calculate_budget_status(
        budgets_df, transactions_df, selected_month, selected_year
    )

    # --- Alert Notifications ---
    if not status_df.empty:
        exceeded_rows = status_df[status_df["status"] == "Exceeded"]
        critical_rows = status_df[status_df["status"] == "Critical"]
        warning_rows = status_df[status_df["status"] == "Warning"]

        for _, row in exceeded_rows.iterrows():
            over_amt = abs(float(row["remaining"]))
            st.error(
                f"Budget Exceeded: **{row['category']}** has reached "
                f"**{row['percent_used']:.1f}%** ({format_inr(row['spent'])} / "
                f"{format_inr(row['monthly_limit'])}) — over budget by {format_inr(over_amt)}!",
                icon="🚨",
            )
        for _, row in critical_rows.iterrows():
            st.warning(
                f"Strong Budget Alert (90%+): **{row['category']}** is at "
                f"**{row['percent_used']:.1f}%** ({format_inr(row['remaining'])} remaining).",
                icon="🔥",
            )
        for _, row in warning_rows.iterrows():
            st.warning(
                f"Budget Warning (75%+): **{row['category']}** has used "
                f"**{row['percent_used']:.1f}%** of its {format_inr(row['monthly_limit'])} limit.",
                icon="⚠️",
            )

    # --- Top Summary Cards ---
    if not status_df.empty:
        overall_row = status_df[status_df["category"] == "Overall"]
        cat_rows = status_df[status_df["category"] != "Overall"]

        if not overall_row.empty:
            total_budgeted = float(overall_row.iloc[0]["monthly_limit"])
            total_spent = float(overall_row.iloc[0]["spent"])
            basis_label = "Overall monthly budget"
        else:
            total_budgeted = float(cat_rows["monthly_limit"].sum())
            total_spent = float(cat_rows["spent"].sum())
            basis_label = "Sum of category budgets"

        remaining_total = total_budgeted - total_spent
        overall_pct = (
            (total_spent / total_budgeted * 100.0) if total_budgeted > 0 else 0.0
        )

        k1, k2, k3, k4 = st.columns(4)
        with k1:
            render_kpi_card(
                "Total Budget",
                format_inr(total_budgeted),
                basis_label,
                "accent",
                "🎯",
            )
        with k2:
            render_kpi_card(
                "Actual Spent",
                format_inr(total_spent),
                month_label,
                "negative" if total_spent > total_budgeted else "neutral",
                "💳",
            )
        with k3:
            render_kpi_card(
                "Remaining Budget",
                format_inr(remaining_total),
                "Under limit" if remaining_total >= 0 else "Over budget",
                "positive" if remaining_total >= 0 else "negative",
                "💼",
            )
        with k4:
            render_kpi_card(
                "Budget Consumed",
                f"{overall_pct:.1f}%",
                f"{len(status_df)} active budget(s)",
                "negative"
                if overall_pct > 100
                else ("accent" if overall_pct >= 75 else "positive"),
                "📊",
            )

        st.markdown("<div style='height: 1rem;'></div>", unsafe_allow_html=True)

    # --- Main Layout: Budget Tracker + Create/Manage Panel ---
    left_col, right_col = st.columns([1.45, 1])

    with left_col:
        st.subheader(f"Budgets for {month_label}")
        if status_df.empty:
            render_empty_state(
                f"No Budgets Set for {month_label}",
                "Create an 'Overall' monthly budget or category-specific budgets "
                "using the form on the right.",
                icon="📊",
            )
        else:
            for _, row in status_df.iterrows():
                pct = float(row["percent_used"])
                status = str(row["status"])
                remaining = float(row["remaining"])
                bar_color = (
                    "#E11D48"
                    if status == "Exceeded"
                    else (
                        "#EA580C"
                        if status == "Critical"
                        else ("#D97706" if status == "Warning" else "#10B981")
                    )
                )
                pill_class = (
                    "pill-danger"
                    if status in ("Exceeded", "Critical")
                    else ("pill-warning" if status == "Warning" else "pill-success")
                )
                status_text = (
                    "Exceeded (>100%)"
                    if status == "Exceeded"
                    else (
                        "Critical (90%+)"
                        if status == "Critical"
                        else ("Warning (75%+)" if status == "Warning" else "On Track")
                    )
                )

                with st.container(border=True):
                    top_a, top_b = st.columns([2, 1])
                    with top_a:
                        title_prefix = (
                            "🌐 " if row["category"] == "Overall" else "🏷️ "
                        )
                        st.markdown(f"#### {title_prefix}{row['category']}")
                    with top_b:
                        st.markdown(
                            f"<div style='text-align:right;'>"
                            f"<span class='status-pill {pill_class}'>{status_text}</span>"
                            f"</div>",
                            unsafe_allow_html=True,
                        )

                    render_progress_bar(pct, color=bar_color)

                    m1, m2, m3, m4 = st.columns(4)
                    m1.metric("Limit", format_inr(row["monthly_limit"]))
                    m2.metric("Spent", format_inr(row["spent"]))
                    m3.metric(
                        "Remaining",
                        format_inr(remaining),
                        delta_color="normal",
                    )
                    m4.metric("Consumed", f"{pct:.1f}%")

    with right_col:
        with st.container(border=True):
            st.subheader("Set / Update Monthly Budget")
            with st.form("set_budget_form", clear_on_submit=True):
                b_category = st.selectbox("Category", BUDGET_CATEGORIES)
                b_limit = st.number_input(
                    "Monthly Limit (₹)",
                    min_value=0.0,
                    step=500.0,
                    format="%.2f",
                )
                save_budget = st.form_submit_button(
                    f"Save Budget for {month_label}",
                    type="primary",
                    use_container_width=True,
                )

            if save_budget:
                is_valid, err_msg, cleaned = validate_budget(
                    b_category, b_limit, selected_month, selected_year
                )
                if not is_valid or cleaned is None:
                    st.error(err_msg)
                else:
                    upsert_budget(
                        category=cleaned["category"],
                        monthly_limit=cleaned["monthly_limit"],
                        month=cleaned["month"],
                        year=cleaned["year"],
                    )
                    st.success(
                        f"Saved {cleaned['category']} budget of "
                        f"{format_inr(cleaned['monthly_limit'])} for {month_label}."
                    )
                    st.rerun()

        if not status_df.empty:
            with st.container(border=True):
                st.subheader("Edit or Delete Budget")
                budget_map = {
                    int(r["id"]): f"{r['category']} ({format_inr(r['monthly_limit'])})"
                    for _, r in status_df.iterrows()
                }
                selected_bid = st.selectbox(
                    "Select Budget",
                    options=list(budget_map.keys()),
                    format_func=lambda bid: budget_map[bid],
                    key="edit_budget_selector",
                )
                current_row = status_df[status_df["id"] == selected_bid].iloc[0]

                with st.form(f"edit_budget_form_{selected_bid}"):
                    edit_cat = st.selectbox(
                        "Category",
                        BUDGET_CATEGORIES,
                        index=BUDGET_CATEGORIES.index(current_row["category"])
                        if current_row["category"] in BUDGET_CATEGORIES
                        else 0,
                    )
                    edit_limit = st.number_input(
                        "Monthly Limit (₹)",
                        min_value=0.0,
                        value=float(current_row["monthly_limit"]),
                        step=500.0,
                        format="%.2f",
                    )
                    btn_update = st.form_submit_button(
                        "Update Budget", type="primary", use_container_width=True
                    )

                if btn_update:
                    is_valid, err_msg, cleaned = validate_budget(
                        edit_cat, edit_limit, selected_month, selected_year
                    )
                    if not is_valid or cleaned is None:
                        st.error(err_msg)
                    else:
                        # Prevent duplicate category conflict when renaming category
                        duplicate_cat = status_df[
                            (status_df["category"] == cleaned["category"])
                            & (status_df["id"] != selected_bid)
                        ]
                        if not duplicate_cat.empty:
                            st.error(
                                f"A budget for '{cleaned['category']}' already exists "
                                f"in {month_label}."
                            )
                        else:
                            update_budget(
                                budget_id=selected_bid,
                                category=cleaned["category"],
                                monthly_limit=cleaned["monthly_limit"],
                                month=cleaned["month"],
                                year=cleaned["year"],
                            )
                            st.success("Budget updated!")
                            st.rerun()

                confirm_del_budget = st.checkbox(
                    "Confirm deleting this budget",
                    key=f"confirm_del_budget_{selected_bid}",
                )
                if st.button(
                    "Delete Selected Budget",
                    disabled=not confirm_del_budget,
                    use_container_width=True,
                ):
                    if delete_budget(selected_bid):
                        st.success("Budget deleted.")
                        st.rerun()


render_budgets_page()
