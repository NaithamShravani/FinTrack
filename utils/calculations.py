"""
calculations.py
---------------
Financial calculation, Indian currency/date formatting, date-range filtering,
budget status evaluation, savings goal progress, and data-driven analytics
functions for FinTrack.
"""

from __future__ import annotations

import calendar
from datetime import date, datetime
from typing import Any

import pandas as pd


def format_inr(amount: float | int, decimals: int = 2) -> str:
    """
    Format a numeric amount in Indian Rupee notation (e.g., ₹1,23,456.78).
    """
    value = float(amount or 0.0)
    is_negative = value < 0
    value = abs(value)

    formatted = f"{value:.{decimals}f}"
    if "." in formatted:
        integer_part, decimal_part = formatted.split(".")
        decimal_suffix = f".{decimal_part}" if decimals > 0 else ""
    else:
        integer_part = formatted
        decimal_suffix = ""

    # Apply Indian grouping: last 3 digits, then groups of 2
    if len(integer_part) > 3:
        last_three = integer_part[-3:]
        remaining = integer_part[:-3]
        groups = []
        while len(remaining) > 2:
            groups.append(remaining[-2:])
            remaining = remaining[:-2]
        if remaining:
            groups.append(remaining)
        grouped_int = ",".join(reversed(groups)) + "," + last_three
    else:
        grouped_int = integer_part

    sign = "-" if is_negative else ""
    return f"{sign}₹{grouped_int}{decimal_suffix}"


def format_indian_date(date_val: str | date | datetime) -> str:
    """
    Format a date into readable Indian display format (e.g., 04 Dec 2026).
    """
    if isinstance(date_val, datetime):
        return date_val.strftime("%d %b %Y")
    if isinstance(date_val, date):
        return date_val.strftime("%d %b %Y")
    try:
        parsed = datetime.strptime(str(date_val).strip(), "%Y-%m-%d").date()
        return parsed.strftime("%d %b %Y")
    except ValueError:
        return str(date_val)


def get_date_range_for_filter(
    filter_name: str, reference_date: date | None = None
) -> tuple[date | None, date | None]:
    """
    Convert a dashboard date filter label into (start_date, end_date).

    Supported filters:
    - "This month": 1st of current month to last day of current month
    - "Last month": 1st of previous month to last day of previous month
    - "Last 3 months": 1st day of the month 2 months ago to last day of current month
    - "This year": Jan 1 to Dec 31 of current year
    - "All time": (None, None)
    """
    today = reference_date or date.today()

    if filter_name == "This month":
        last_day = calendar.monthrange(today.year, today.month)[1]
        return date(today.year, today.month, 1), date(today.year, today.month, last_day)

    if filter_name == "Last month":
        if today.month == 1:
            yr, mo = today.year - 1, 12
        else:
            yr, mo = today.year, today.month - 1
        last_day = calendar.monthrange(yr, mo)[1]
        return date(yr, mo, 1), date(yr, mo, last_day)

    if filter_name == "Last 3 months":
        total_months = today.year * 12 + (today.month - 1) - 2
        start_yr = total_months // 12
        start_mo = (total_months % 12) + 1
        end_day = calendar.monthrange(today.year, today.month)[1]
        return date(start_yr, start_mo, 1), date(today.year, today.month, end_day)

    if filter_name == "This year":
        return date(today.year, 1, 1), date(today.year, 12, 31)

    # "All time" or fallback
    return None, None


def calculate_summary_metrics(df: pd.DataFrame) -> dict[str, Any]:
    """
    Compute core financial KPIs from a transactions DataFrame:
    Total Balance, Total Income, Total Expenses, Savings Rate,
    and Highest Spending Category.
    """
    if df is None or df.empty:
        return {
            "total_income": 0.0,
            "total_expenses": 0.0,
            "total_balance": 0.0,
            "savings_rate": 0.0,
            "highest_spending_category": None,
            "highest_spending_amount": 0.0,
            "transaction_count": 0,
        }

    income_df = df[df["type"] == "Income"]
    expense_df = df[df["type"] == "Expense"]

    total_income = float(income_df["amount"].sum()) if not income_df.empty else 0.0
    total_expenses = float(expense_df["amount"].sum()) if not expense_df.empty else 0.0
    total_balance = total_income - total_expenses
    savings_rate = (
        ((total_income - total_expenses) / total_income) * 100.0
        if total_income > 0
        else 0.0
    )

    highest_cat = None
    highest_amt = 0.0
    if not expense_df.empty:
        cat_totals = expense_df.groupby("category")["amount"].sum()
        highest_cat = str(cat_totals.idxmax())
        highest_amt = float(cat_totals.max())

    return {
        "total_income": round(total_income, 2),
        "total_expenses": round(total_expenses, 2),
        "total_balance": round(total_balance, 2),
        "savings_rate": round(savings_rate, 1),
        "highest_spending_category": highest_cat,
        "highest_spending_amount": round(highest_amt, 2),
        "transaction_count": int(len(df)),
    }


def calculate_monthly_summary(df: pd.DataFrame) -> pd.DataFrame:
    """
    Aggregate transactions into monthly income, expenses, net savings,
    and savings rate sorted chronologically.
    """
    columns = [
        "month_key",
        "month_label",
        "income",
        "expenses",
        "savings",
        "savings_rate",
    ]
    if df is None or df.empty:
        return pd.DataFrame(columns=columns)

    work = df.copy()
    work["parsed_date"] = pd.to_datetime(work["date"], errors="coerce")
    work = work.dropna(subset=["parsed_date"])
    if work.empty:
        return pd.DataFrame(columns=columns)

    work["month_key"] = work["parsed_date"].dt.to_period("M").astype(str)

    grouped = (
        work.pivot_table(
            index="month_key",
            columns="type",
            values="amount",
            aggfunc="sum",
            fill_value=0.0,
        )
        .reset_index()
        .sort_values("month_key")
    )

    if "Income" not in grouped.columns:
        grouped["Income"] = 0.0
    if "Expense" not in grouped.columns:
        grouped["Expense"] = 0.0

    grouped = grouped.rename(columns={"Income": "income", "Expense": "expenses"})
    grouped["savings"] = grouped["income"] - grouped["expenses"]
    grouped["savings_rate"] = grouped.apply(
        lambda row: round((row["savings"] / row["income"]) * 100.0, 1)
        if row["income"] > 0
        else 0.0,
        axis=1,
    )
    grouped["month_label"] = pd.to_datetime(
        grouped["month_key"] + "-01"
    ).dt.strftime("%b %Y")

    return grouped[columns].reset_index(drop=True)


def calculate_category_breakdown(
    df: pd.DataFrame, tx_type: str = "Expense"
) -> pd.DataFrame:
    """
    Compute category totals, percentage share, and transaction counts
    for a given transaction type ('Expense' or 'Income').
    """
    columns = ["category", "amount", "percentage", "count"]
    if df is None or df.empty:
        return pd.DataFrame(columns=columns)

    filtered = df[df["type"] == tx_type]
    if filtered.empty:
        return pd.DataFrame(columns=columns)

    grouped = (
        filtered.groupby("category", as_index=False)
        .agg(amount=("amount", "sum"), count=("id", "count"))
        .sort_values("amount", ascending=False)
        .reset_index(drop=True)
    )
    total = float(grouped["amount"].sum())
    grouped["percentage"] = (
        (grouped["amount"] / total * 100.0).round(1) if total > 0 else 0.0
    )
    grouped["amount"] = grouped["amount"].round(2)
    return grouped[columns]


def calculate_daily_spending(df: pd.DataFrame) -> pd.DataFrame:
    """
    Compute daily expense totals and cumulative spend over time.
    """
    columns = ["date", "amount", "cumulative_amount"]
    if df is None or df.empty:
        return pd.DataFrame(columns=columns)

    expenses = df[df["type"] == "Expense"].copy()
    if expenses.empty:
        return pd.DataFrame(columns=columns)

    daily = (
        expenses.groupby("date", as_index=False)["amount"]
        .sum()
        .sort_values("date")
        .reset_index(drop=True)
    )
    daily["amount"] = daily["amount"].round(2)
    daily["cumulative_amount"] = daily["amount"].cumsum().round(2)
    return daily[columns]


def calculate_budget_status(
    budgets_df: pd.DataFrame,
    transactions_df: pd.DataFrame,
    month: int,
    year: int,
) -> pd.DataFrame:
    """
    Compare monthly budgets against actual expense transactions for `(month, year)`.
    Generates status levels:
      - Exceeded (> 100%)
      - Critical (90% to 100%)
      - Warning (75% to < 90%)
      - On Track (< 75%)
    """
    columns = [
        "id",
        "category",
        "monthly_limit",
        "spent",
        "remaining",
        "percent_used",
        "status",
    ]
    if budgets_df is None or budgets_df.empty:
        return pd.DataFrame(columns=columns)

    # Filter transactions to expenses in the target month and year
    month_prefix = f"{int(year):04d}-{int(month):02d}-"
    if transactions_df is not None and not transactions_df.empty:
        month_expenses = transactions_df[
            (transactions_df["type"] == "Expense")
            & (transactions_df["date"].astype(str).str.startswith(month_prefix))
        ]
    else:
        month_expenses = pd.DataFrame(columns=["category", "amount"])

    total_month_spent = (
        float(month_expenses["amount"].sum()) if not month_expenses.empty else 0.0
    )
    cat_spent_map = (
        month_expenses.groupby("category")["amount"].sum().to_dict()
        if not month_expenses.empty
        else {}
    )

    records = []
    for _, row in budgets_df.iterrows():
        category = str(row["category"])
        limit_amt = float(row["monthly_limit"])
        spent = (
            total_month_spent
            if category == "Overall"
            else float(cat_spent_map.get(category, 0.0))
        )
        remaining = round(limit_amt - spent, 2)
        percent_used = round((spent / limit_amt) * 100.0, 1) if limit_amt > 0 else 0.0

        if percent_used > 100.0:
            status = "Exceeded"
        elif percent_used >= 90.0:
            status = "Critical"
        elif percent_used >= 75.0:
            status = "Warning"
        else:
            status = "On Track"

        records.append(
            {
                "id": int(row["id"]),
                "category": category,
                "monthly_limit": round(limit_amt, 2),
                "spent": round(spent, 2),
                "remaining": remaining,
                "percent_used": percent_used,
                "status": status,
            }
        )

    return pd.DataFrame(records, columns=columns)


def calculate_analytics_kpis(df: pd.DataFrame) -> dict[str, Any]:
    """
    Compute comprehensive analytics KPIs and factual, data-driven observations
    from the provided transactions DataFrame.
    """
    if df is None or df.empty:
        return {
            "top_5_categories": pd.DataFrame(
                columns=["category", "amount", "percentage", "count"]
            ),
            "average_monthly_expense": 0.0,
            "highest_spending_month": None,
            "highest_spending_month_amount": 0.0,
            "income_to_expense_ratio": None,
            "observations": [],
        }

    summary = calculate_summary_metrics(df)
    monthly = calculate_monthly_summary(df)
    cat_breakdown = calculate_category_breakdown(df, tx_type="Expense")
    top_5 = cat_breakdown.head(5).copy()

    # Average monthly expense across months that have expense activity
    active_expense_months = monthly[monthly["expenses"] > 0]
    avg_monthly_expense = (
        round(float(active_expense_months["expenses"].mean()), 2)
        if not active_expense_months.empty
        else 0.0
    )

    highest_month_label = None
    highest_month_amount = 0.0
    if not active_expense_months.empty:
        max_idx = active_expense_months["expenses"].idxmax()
        highest_month_label = str(active_expense_months.loc[max_idx, "month_label"])
        highest_month_amount = round(
            float(active_expense_months.loc[max_idx, "expenses"]), 2
        )

    total_income = summary["total_income"]
    total_expenses = summary["total_expenses"]
    income_to_expense_ratio = (
        round(total_income / total_expenses, 2) if total_expenses > 0 else None
    )

    # Build factual observations strictly from computed data
    observations: list[str] = []

    if total_income > 0 or total_expenses > 0:
        if total_income > total_expenses:
            surplus = total_income - total_expenses
            observations.append(
                f"You maintained a net surplus of {format_inr(surplus)} "
                f"with a {summary['savings_rate']:.1f}% savings rate in this period."
            )
        elif total_expenses > total_income:
            deficit = total_expenses - total_income
            observations.append(
                f"Your expenses exceeded your income by {format_inr(deficit)} "
                f"during the selected period."
            )
        else:
            observations.append(
                "Your total income and total expenses are evenly balanced in this period."
            )

    if not cat_breakdown.empty:
        top_row = cat_breakdown.iloc[0]
        observations.append(
            f"**{top_row['category']}** is your largest expense category at "
            f"{format_inr(top_row['amount'])} ({top_row['percentage']:.1f}% of total spending)."
        )

    if highest_month_label is not None:
        observations.append(
            f"Peak monthly spending occurred in **{highest_month_label}** "
            f"at {format_inr(highest_month_amount)}, compared to an average of "
            f"{format_inr(avg_monthly_expense)} per active month."
        )

    if income_to_expense_ratio is not None:
        observations.append(
            f"Your income-to-expense ratio is **{income_to_expense_ratio:.2f}x** "
            f"(₹{income_to_expense_ratio:.2f} earned for every ₹1.00 spent)."
        )
    elif total_income > 0 and total_expenses == 0:
        observations.append(
            "No expenses were recorded in this period, resulting in 100% income retention."
        )

    return {
        "top_5_categories": top_5,
        "average_monthly_expense": avg_monthly_expense,
        "highest_spending_month": highest_month_label,
        "highest_spending_month_amount": highest_month_amount,
        "income_to_expense_ratio": income_to_expense_ratio,
        "observations": observations,
    }


def calculate_goal_progress(
    target_amount: float, current_amount: float
) -> dict[str, Any]:
    """
    Calculate remaining amount, capped percentage for progress bars,
    and achievement status for a savings goal.
    """
    target = max(0.0, float(target_amount))
    current = max(0.0, float(current_amount))
    remaining = round(max(0.0, target - current), 2)
    raw_pct = round((current / target) * 100.0, 1) if target > 0 else 0.0
    capped_pct = min(100.0, raw_pct)
    is_achieved = target > 0 and current >= target

    return {
        "target_amount": round(target, 2),
        "current_amount": round(current, 2),
        "remaining": remaining,
        "raw_percentage": raw_pct,
        "percentage": capped_pct,
        "is_achieved": is_achieved,
    }
