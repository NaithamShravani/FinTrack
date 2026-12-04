"""
validators.py
-------------
Centralized constants and input validation functions for FinTrack.
Ensures clean data before anything reaches the SQLite database.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

INCOME_CATEGORIES = [
    "Salary",
    "Internship",
    "Freelancing",
    "Scholarship",
    "Other Income",
]

EXPENSE_CATEGORIES = [
    "Food",
    "Travel",
    "Shopping",
    "Education",
    "Entertainment",
    "Bills",
    "Healthcare",
    "Hostel",
    "Other Expenses",
]

PAYMENT_METHODS = [
    "UPI",
    "Debit Card",
    "Credit Card",
    "Net Banking",
    "Bank Transfer",
    "Cash",
    "Wallet",
]

TRANSACTION_TYPES = ["Income", "Expense"]


def parse_date_flexible(value: Any) -> date | None:
    """
    Parse a date from a `date`/`datetime` object or common string formats
    (ISO YYYY-MM-DD, Indian DD-MM-YYYY, DD/MM/YYYY). Returns None if invalid.
    """
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if value is None:
        return None

    text = str(value).strip()
    if not text:
        return None

    for fmt in ("%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y", "%Y/%m/%d"):
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    return None


def validate_transaction(
    title: str,
    amount: Any,
    tx_type: str,
    category: str,
    tx_date: Any,
    payment_method: str,
) -> tuple[bool, str, dict[str, Any] | None]:
    """
    Validate transaction inputs.

    Returns:
        (is_valid, error_message, cleaned_data_dict)
    """
    clean_title = (title or "").strip()
    if not clean_title:
        return False, "Transaction title cannot be empty.", None

    if len(clean_title) > 120:
        return False, "Transaction title must be 120 characters or fewer.", None

    try:
        clean_amount = round(float(amount), 2)
    except (TypeError, ValueError):
        return False, "Amount must be a valid number.", None

    if clean_amount <= 0:
        return False, "Amount must be greater than zero.", None

    clean_type = (tx_type or "").strip().title()
    if clean_type not in TRANSACTION_TYPES:
        return False, "Transaction type must be either 'Income' or 'Expense'.", None

    clean_category = (category or "").strip()
    if not clean_category:
        return False, "Category cannot be empty.", None

    parsed_date = parse_date_flexible(tx_date)
    if parsed_date is None:
        return False, "Please provide a valid date (YYYY-MM-DD or DD-MM-YYYY).", None

    clean_method = (payment_method or "").strip()
    if not clean_method:
        return False, "Payment method cannot be empty.", None

    return (
        True,
        "",
        {
            "title": clean_title,
            "amount": clean_amount,
            "type": clean_type,
            "category": clean_category,
            "date": parsed_date,
            "payment_method": clean_method,
        },
    )


def validate_budget(
    category: str,
    monthly_limit: Any,
    month: Any,
    year: Any,
) -> tuple[bool, str, dict[str, Any] | None]:
    """Validate monthly budget inputs."""
    clean_category = (category or "").strip()
    if not clean_category:
        return False, "Budget category cannot be empty.", None

    try:
        clean_limit = round(float(monthly_limit), 2)
    except (TypeError, ValueError):
        return False, "Monthly budget limit must be a valid number.", None

    if clean_limit <= 0:
        return False, "Monthly budget limit must be greater than zero.", None

    try:
        clean_month = int(month)
        clean_year = int(year)
    except (TypeError, ValueError):
        return False, "Month and year must be valid integers.", None

    if not (1 <= clean_month <= 12):
        return False, "Month must be between 1 and 12.", None

    if not (2000 <= clean_year <= 2100):
        return False, "Year must be between 2000 and 2100.", None

    return (
        True,
        "",
        {
            "category": clean_category,
            "monthly_limit": clean_limit,
            "month": clean_month,
            "year": clean_year,
        },
    )


def validate_savings_goal(
    goal_name: str,
    target_amount: Any,
    current_amount: Any,
    target_date: Any,
) -> tuple[bool, str, dict[str, Any] | None]:
    """Validate savings goal inputs."""
    clean_name = (goal_name or "").strip()
    if not clean_name:
        return False, "Goal name cannot be empty.", None

    try:
        clean_target = round(float(target_amount), 2)
    except (TypeError, ValueError):
        return False, "Target amount must be a valid number.", None

    if clean_target <= 0:
        return False, "Target amount must be greater than zero.", None

    try:
        clean_current = round(float(current_amount), 2)
    except (TypeError, ValueError):
        return False, "Current saved amount must be a valid number.", None

    if clean_current < 0:
        return False, "Current saved amount cannot be negative.", None

    parsed_date = parse_date_flexible(target_date)
    if parsed_date is None:
        return False, "Please provide a valid target completion date.", None

    return (
        True,
        "",
        {
            "goal_name": clean_name,
            "target_amount": clean_target,
            "current_amount": clean_current,
            "target_date": parsed_date,
        },
    )
