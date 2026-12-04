"""
5_Savings_Goals.py
------------------
Savings Goals management page for FinTrack.
Allows creating financial targets, tracking progress bars and remaining
amounts, adding deposits/updating progress, celebrating achieved goals,
and deleting goals with confirmation.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta

import streamlit as st

from database import (
    add_savings_goal,
    delete_savings_goal,
    get_savings_goals,
    update_goal_progress,
    update_savings_goal,
)
from utils.calculations import (
    calculate_goal_progress,
    format_indian_date,
    format_inr,
)
from utils.ui_helpers import (
    render_empty_state,
    render_kpi_card,
    render_page_header,
    render_progress_bar,
)
from utils.validators import validate_savings_goal


def render_savings_goals_page() -> None:
    """Render the Savings Goals management page."""
    render_page_header(
        "Savings Goals",
        "Plan milestones, track your progress, and celebrate financial achievements.",
    )

    goals_df = get_savings_goals()

    # --- Top Overview Cards ---
    if not goals_df.empty:
        total_target = float(goals_df["target_amount"].sum())
        total_saved = float(goals_df["current_amount"].sum())
        achieved_count = int(
            (goals_df["current_amount"] >= goals_df["target_amount"]).sum()
        )
        overall_pct = (
            min(100.0, (total_saved / total_target) * 100.0)
            if total_target > 0
            else 0.0
        )

        k1, k2, k3, k4 = st.columns(4)
        with k1:
            render_kpi_card(
                "Active Goals",
                str(len(goals_df)),
                f"{achieved_count} goal(s) achieved",
                "positive" if achieved_count > 0 else "accent",
                "🎯",
            )
        with k2:
            render_kpi_card(
                "Total Saved",
                format_inr(total_saved),
                f"{overall_pct:.1f}% of total target",
                "positive",
                "💰",
            )
        with k3:
            render_kpi_card(
                "Total Target",
                format_inr(total_target),
                "Combined goal targets",
                "neutral",
                "🏁",
            )
        with k4:
            remaining_all = max(0.0, total_target - total_saved)
            render_kpi_card(
                "Remaining to Save",
                format_inr(remaining_all),
                "Across all goals",
                "accent" if remaining_all > 0 else "positive",
                "⏳",
            )

        st.markdown("<div style='height: 1rem;'></div>", unsafe_allow_html=True)

    # --- Main Layout: Goals List + Create/Update Panel ---
    left_col, right_col = st.columns([1.45, 1])

    with left_col:
        st.subheader("Your Savings Goals")
        if goals_df.empty:
            render_empty_state(
                "No Savings Goals Created",
                "Start by adding a goal like 'New Laptop', 'Emergency Fund', or 'Travel' "
                "using the form on the right.",
                icon="🎯",
            )
        else:
            for _, row in goals_df.iterrows():
                goal_id = int(row["id"])
                progress = calculate_goal_progress(
                    target_amount=float(row["target_amount"]),
                    current_amount=float(row["current_amount"]),
                )
                is_achieved = progress["is_achieved"]
                bar_color = "#10B981" if is_achieved else "#4F46E5"
                pill_class = "pill-success" if is_achieved else "pill-info"
                pill_text = "Achieved!" if is_achieved else "In Progress"

                with st.container(border=True):
                    h1, h2 = st.columns([2, 1])
                    with h1:
                        st.markdown(f"#### {row['goal_name']}")
                        st.caption(
                            f"Target Date: **{format_indian_date(row['target_date'])}**"
                        )
                    with h2:
                        st.markdown(
                            f"<div style='text-align:right;'>"
                            f"<span class='status-pill {pill_class}'>{pill_text}</span>"
                            f"</div>",
                            unsafe_allow_html=True,
                        )

                    if is_achieved:
                        st.success(
                            f"Congratulations! You have achieved your **{row['goal_name']}** goal!",
                            icon="🎉",
                        )

                    render_progress_bar(progress["percentage"], color=bar_color)

                    m1, m2, m3, m4 = st.columns(4)
                    m1.metric("Target", format_inr(progress["target_amount"]))
                    m2.metric("Saved", format_inr(progress["current_amount"]))
                    m3.metric("Remaining", format_inr(progress["remaining"]))
                    m4.metric("Completed", f"{progress['raw_percentage']:.1f}%")

                    # Quick progress update inline
                    with st.expander("Update Progress / Manage Goal"):
                        up_col1, up_col2 = st.columns([1.4, 1], vertical_alignment="bottom")
                        with up_col1:
                            new_saved = st.number_input(
                                "Current Saved Amount (₹)",
                                min_value=0.0,
                                value=float(row["current_amount"]),
                                step=500.0,
                                format="%.2f",
                                key=f"goal_saved_input_{goal_id}",
                            )
                        with up_col2:
                            if st.button(
                                "Save Progress",
                                type="primary",
                                use_container_width=True,
                                key=f"btn_save_goal_{goal_id}",
                            ):
                                update_goal_progress(goal_id, new_saved)
                                st.success("Savings progress updated!")
                                st.rerun()

                        # Quick add deposit
                        dep_col1, dep_col2 = st.columns([1.4, 1], vertical_alignment="bottom")
                        with dep_col1:
                            deposit_amt = st.number_input(
                                "Quick Add Contribution (₹)",
                                min_value=0.0,
                                value=0.0,
                                step=500.0,
                                format="%.2f",
                                key=f"goal_dep_input_{goal_id}",
                            )
                        with dep_col2:
                            if st.button(
                                "Add Contribution",
                                use_container_width=True,
                                key=f"btn_dep_goal_{goal_id}",
                            ):
                                if deposit_amt <= 0:
                                    st.error("Contribution must be greater than zero.")
                                else:
                                    updated_amt = float(row["current_amount"]) + float(deposit_amt)
                                    update_goal_progress(goal_id, updated_amt)
                                    st.success(
                                        f"Added {format_inr(deposit_amt)} to '{row['goal_name']}'!"
                                    )
                                    st.rerun()

                        st.divider()
                        with st.form(f"edit_goal_details_{goal_id}"):
                            st.markdown("**Edit Goal Details**")
                            e_name = st.text_input("Goal Name", value=row["goal_name"])
                            e_target = st.number_input(
                                "Target Amount (₹)",
                                min_value=0.0,
                                value=float(row["target_amount"]),
                                step=500.0,
                                format="%.2f",
                            )
                            parsed_td = datetime.strptime(
                                row["target_date"], "%Y-%m-%d"
                            ).date()
                            e_date = st.date_input(
                                "Target Date", value=parsed_td, format="DD/MM/YYYY"
                            )
                            if st.form_submit_button("Update Goal Details"):
                                ok, err, cleaned = validate_savings_goal(
                                    e_name, e_target, row["current_amount"], e_date
                                )
                                if not ok or cleaned is None:
                                    st.error(err)
                                else:
                                    update_savings_goal(
                                        goal_id=goal_id,
                                        goal_name=cleaned["goal_name"],
                                        target_amount=cleaned["target_amount"],
                                        current_amount=cleaned["current_amount"],
                                        target_date=cleaned["target_date"],
                                    )
                                    st.success("Goal details updated!")
                                    st.rerun()

                        confirm_del = st.checkbox(
                            "Confirm deleting this savings goal",
                            key=f"confirm_del_goal_{goal_id}",
                        )
                        if st.button(
                            "Delete Goal",
                            disabled=not confirm_del,
                            key=f"btn_del_goal_{goal_id}",
                        ):
                            if delete_savings_goal(goal_id):
                                st.success(f"Deleted goal '{row['goal_name']}'.")
                                st.rerun()

    with right_col:
        with st.container(border=True):
            st.subheader("Create New Savings Goal")
            with st.form("create_goal_form", clear_on_submit=True):
                goal_name = st.text_input(
                    "Goal Name *",
                    placeholder="e.g., Emergency Fund, New Laptop, Trip",
                    max_chars=100,
                )
                target_amount = st.number_input(
                    "Target Amount (₹) *",
                    min_value=0.0,
                    step=1000.0,
                    format="%.2f",
                )
                current_amount = st.number_input(
                    "Current Saved Amount (₹)",
                    min_value=0.0,
                    value=0.0,
                    step=500.0,
                    format="%.2f",
                )
                target_date = st.date_input(
                    "Target Completion Date *",
                    value=date.today() + timedelta(days=90),
                    format="DD/MM/YYYY",
                )
                create_btn = st.form_submit_button(
                    "Create Savings Goal",
                    type="primary",
                    use_container_width=True,
                )

            if create_btn:
                is_valid, err_msg, cleaned = validate_savings_goal(
                    goal_name=goal_name,
                    target_amount=target_amount,
                    current_amount=current_amount,
                    target_date=target_date,
                )
                if not is_valid or cleaned is None:
                    st.error(err_msg)
                else:
                    add_savings_goal(
                        goal_name=cleaned["goal_name"],
                        target_amount=cleaned["target_amount"],
                        current_amount=cleaned["current_amount"],
                        target_date=cleaned["target_date"],
                    )
                    st.success(f"Savings goal '{cleaned['goal_name']}' created!")
                    st.rerun()


render_savings_goals_page()
