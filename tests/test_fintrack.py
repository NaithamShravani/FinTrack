"""
test_fintrack.py
----------------
Comprehensive automated test suite for FinTrack covering database CRUD,
persistence across restarts, validators, calculations, budget alerts,
savings goals, analytics, and CSV import/export.
"""

from __future__ import annotations

import io
from datetime import date
from pathlib import Path

import pandas as pd
import pytest

import database as db
from utils.calculations import (
    calculate_analytics_kpis,
    calculate_budget_status,
    calculate_goal_progress,
    calculate_monthly_summary,
    calculate_summary_metrics,
    format_indian_date,
    format_inr,
    get_date_range_for_filter,
)
from utils.charts import (
    create_daily_spending_chart,
    create_expense_donut_chart,
    create_monthly_income_vs_expense_chart,
    create_monthly_savings_trend_chart,
    create_monthly_spending_trend_chart,
    create_top_categories_bar_chart,
)
from utils.csv_handler import (
    export_transactions_to_csv,
    get_sample_csv_template,
    parse_and_validate_csv,
)
from utils.validators import (
    validate_budget,
    validate_savings_goal,
    validate_transaction,
)


@pytest.fixture()
def temp_db(tmp_path: Path) -> Path:
    """Create a fresh temporary SQLite database for each test."""
    db_file = tmp_path / "test_fintrack.db"
    db.init_db(db_file)
    return db_file


# ---------------------------------------------------------------------------
# 1. Transaction CRUD & Persistence Tests
# ---------------------------------------------------------------------------


def test_add_income_and_expense_persistence(temp_db: Path) -> None:
    """Verify income and expense records persist in SQLite across fresh reads."""
    inc_id = db.add_transaction(
        title="Internship Stipend",
        amount=20000.0,
        tx_type="Income",
        category="Internship",
        tx_date=date(2026, 12, 1),
        payment_method="Bank Transfer",
        description="December stipend",
        db_path=temp_db,
    )
    exp_id = db.add_transaction(
        title="Hostel Rent",
        amount=6500.0,
        tx_type="Expense",
        category="Hostel",
        tx_date=date(2026, 12, 2),
        payment_method="UPI",
        description="Monthly room + mess",
        db_path=temp_db,
    )

    assert inc_id > 0
    assert exp_id > inc_id

    # Simulate app restart by calling init_db again and reading fresh from disk
    db.init_db(temp_db)
    df = db.get_transactions(db_path=temp_db)

    assert len(df) == 2
    assert set(df["type"]) == {"Income", "Expense"}
    assert df[df["id"] == inc_id].iloc[0]["amount"] == 20000.0
    assert df[df["id"] == exp_id].iloc[0]["title"] == "Hostel Rent"


def test_edit_and_delete_transaction(temp_db: Path) -> None:
    """Verify editing updates fields and deleting removes the row."""
    tx_id = db.add_transaction(
        title="Coffee",
        amount=120.0,
        tx_type="Expense",
        category="Food",
        tx_date="2026-12-03",
        payment_method="UPI",
        db_path=temp_db,
    )

    updated = db.update_transaction(
        tx_id=tx_id,
        title="Specialty Coffee & Sandwich",
        amount=340.0,
        tx_type="Expense",
        category="Food",
        tx_date="2026-12-03",
        payment_method="Debit Card",
        description="Updated entry",
        db_path=temp_db,
    )
    assert updated is True

    fetched = db.get_transaction_by_id(tx_id, db_path=temp_db)
    assert fetched is not None
    assert fetched["title"] == "Specialty Coffee & Sandwich"
    assert fetched["amount"] == 340.0
    assert fetched["payment_method"] == "Debit Card"

    deleted = db.delete_transaction(tx_id, db_path=temp_db)
    assert deleted is True
    assert db.get_transaction_by_id(tx_id, db_path=temp_db) is None


# ---------------------------------------------------------------------------
# 2. Validation Tests
# ---------------------------------------------------------------------------


def test_transaction_validation_rules() -> None:
    """Ensure empty titles, zero/negative amounts, and bad dates fail validation."""
    ok, msg, _ = validate_transaction("", 100, "Expense", "Food", "2026-12-01", "UPI")
    assert not ok and "empty" in msg.lower()

    ok, msg, _ = validate_transaction("Lunch", 0, "Expense", "Food", "2026-12-01", "UPI")
    assert not ok and "greater than zero" in msg.lower()

    ok, msg, _ = validate_transaction("Lunch", -50, "Expense", "Food", "2026-12-01", "UPI")
    assert not ok

    ok, msg, _ = validate_transaction("Lunch", 150, "Expense", "Food", "not-a-date", "UPI")
    assert not ok and "valid date" in msg.lower()

    ok, msg, cleaned = validate_transaction(
        "Lunch", 150.5, "Expense", "Food", "04-12-2026", "UPI"
    )
    assert ok and cleaned is not None
    assert cleaned["date"] == date(2026, 12, 4)


# ---------------------------------------------------------------------------
# 3. Budget Calculations & Alerts Tests
# ---------------------------------------------------------------------------


def test_budget_calculations_and_alerts(temp_db: Path) -> None:
    """Verify On Track (<75%), Warning (75%), Critical (90%), and Exceeded (>100%)."""
    month, year = 12, 2026

    # Budgets: Food=1000, Travel=1000, Shopping=1000, Bills=1000, Overall=5000
    db.upsert_budget("Overall", 5000.0, month, year, db_path=temp_db)
    db.upsert_budget("Food", 1000.0, month, year, db_path=temp_db)
    db.upsert_budget("Travel", 1000.0, month, year, db_path=temp_db)
    db.upsert_budget("Shopping", 1000.0, month, year, db_path=temp_db)
    db.upsert_budget("Bills", 1000.0, month, year, db_path=temp_db)

    # Actual expenses in Dec 2026:
    db.add_transaction("Snacks", 500.0, "Expense", "Food", "2026-12-01", "UPI", db_path=temp_db)        # 50% -> On Track
    db.add_transaction("Metro", 750.0, "Expense", "Travel", "2026-12-02", "UPI", db_path=temp_db)       # 75% -> Warning
    db.add_transaction("Jacket", 920.0, "Expense", "Shopping", "2026-12-03", "UPI", db_path=temp_db)    # 92% -> Critical
    db.add_transaction("Internet", 1200.0, "Expense", "Bills", "2026-12-04", "UPI", db_path=temp_db)    # 120% -> Exceeded
    # Income should NOT count toward budget spending
    db.add_transaction("Salary", 30000.0, "Income", "Salary", "2026-12-01", "Bank Transfer", db_path=temp_db)

    budgets_df = db.get_budgets(month=month, year=year, db_path=temp_db)
    tx_df = db.get_transactions(db_path=temp_db)
    status_df = calculate_budget_status(budgets_df, tx_df, month, year)

    status_map = status_df.set_index("category").to_dict(orient="index")

    assert status_map["Food"]["status"] == "On Track"
    assert status_map["Food"]["remaining"] == 500.0

    assert status_map["Travel"]["status"] == "Warning"
    assert status_map["Travel"]["percent_used"] == 75.0

    assert status_map["Shopping"]["status"] == "Critical"
    assert status_map["Shopping"]["percent_used"] == 92.0

    assert status_map["Bills"]["status"] == "Exceeded"
    assert status_map["Bills"]["remaining"] == -200.0

    # Overall spent = 500 + 750 + 920 + 1200 = 3370 out of 5000 (67.4%)
    assert status_map["Overall"]["spent"] == 3370.0
    assert status_map["Overall"]["status"] == "On Track"


# ---------------------------------------------------------------------------
# 4. Savings Goal Calculations Tests
# ---------------------------------------------------------------------------


def test_savings_goals_crud_and_progress(temp_db: Path) -> None:
    """Verify savings goal persistence, progress updates, and achievement flag."""
    gid = db.add_savings_goal(
        goal_name="Laptop Fund",
        target_amount=50000.0,
        current_amount=20000.0,
        target_date="2027-05-01",
        db_path=temp_db,
    )
    progress = calculate_goal_progress(50000.0, 20000.0)
    assert progress["remaining"] == 30000.0
    assert progress["percentage"] == 40.0
    assert progress["is_achieved"] is False

    db.update_goal_progress(gid, 52000.0, db_path=temp_db)
    goals_df = db.get_savings_goals(db_path=temp_db)
    row = goals_df[goals_df["id"] == gid].iloc[0]

    achieved_prog = calculate_goal_progress(row["target_amount"], row["current_amount"])
    assert achieved_prog["remaining"] == 0.0
    assert achieved_prog["percentage"] == 100.0
    assert achieved_prog["is_achieved"] is True

    assert db.delete_savings_goal(gid, db_path=temp_db) is True
    assert db.get_savings_goals(db_path=temp_db).empty


# ---------------------------------------------------------------------------
# 5. Analytics, Summary Metrics, Formatting & Charts Tests
# ---------------------------------------------------------------------------


def test_monthly_analytics_and_formatting(temp_db: Path) -> None:
    """Verify summary metrics, monthly aggregation, KPIs, and INR formatting."""
    db.add_transaction("Stipend Nov", 20000.0, "Income", "Internship", "2026-11-01", "Bank Transfer", db_path=temp_db)
    db.add_transaction("Hostel Nov", 6000.0, "Expense", "Hostel", "2026-11-02", "UPI", db_path=temp_db)
    db.add_transaction("Food Nov", 2000.0, "Expense", "Food", "2026-11-05", "UPI", db_path=temp_db)

    db.add_transaction("Stipend Dec", 25000.0, "Income", "Internship", "2026-12-01", "Bank Transfer", db_path=temp_db)
    db.add_transaction("Hostel Dec", 6000.0, "Expense", "Hostel", "2026-12-02", "UPI", db_path=temp_db)
    db.add_transaction("Laptop Repair", 6000.0, "Expense", "Other Expenses", "2026-12-03", "UPI", db_path=temp_db)

    df = db.get_transactions(db_path=temp_db)
    summary = calculate_summary_metrics(df)

    assert summary["total_income"] == 45000.0
    assert summary["total_expenses"] == 20000.0
    assert summary["total_balance"] == 25000.0
    assert summary["savings_rate"] == 55.6
    assert summary["highest_spending_category"] == "Hostel"

    monthly = calculate_monthly_summary(df)
    assert len(monthly) == 2

    kpis = calculate_analytics_kpis(df)
    assert kpis["average_monthly_expense"] == 10000.0
    assert kpis["highest_spending_month"] == "Dec 2026"
    assert kpis["highest_spending_month_amount"] == 12000.0
    assert kpis["income_to_expense_ratio"] == 2.25
    assert len(kpis["observations"]) >= 3

    # Formatting checks
    assert format_inr(123456.78) == "₹1,23,456.78"
    assert format_inr(-5000) == "-₹5,000.00"
    assert format_indian_date("2026-12-04") == "04 Dec 2026"

    # Date filter checks
    s, e = get_date_range_for_filter("This month", date(2026, 12, 4))
    assert s == date(2026, 12, 1) and e == date(2026, 12, 31)
    s_last, e_last = get_date_range_for_filter("Last month", date(2026, 1, 15))
    assert s_last == date(2025, 12, 1) and e_last == date(2025, 12, 31)

    # Chart builders execute cleanly without raising errors
    assert create_monthly_income_vs_expense_chart(monthly) is not None
    assert create_monthly_spending_trend_chart(monthly) is not None
    assert create_monthly_savings_trend_chart(monthly) is not None
    assert create_top_categories_bar_chart(kpis["top_5_categories"]) is not None
    assert create_expense_donut_chart(kpis["top_5_categories"]) is not None
    assert create_daily_spending_chart(
        pd.DataFrame({"date": ["2026-12-01"], "amount": [500.0], "cumulative_amount": [500.0]})
    ) is not None


# ---------------------------------------------------------------------------
# 6. CSV Import / Export Tests
# ---------------------------------------------------------------------------


def test_csv_import_export_and_deduplication(temp_db: Path) -> None:
    """Verify CSV template, export, column validation, error reporting, and deduplication."""
    # Add an existing transaction to DB
    db.add_transaction(
        title="Campus Lunch",
        amount=180.0,
        tx_type="Expense",
        category="Food",
        tx_date="2026-12-03",
        payment_method="UPI",
        db_path=temp_db,
    )
    existing_df = db.get_transactions(db_path=temp_db)

    # Export existing transactions
    csv_bytes = export_transactions_to_csv(existing_df)
    assert b"Campus Lunch" in csv_bytes

    # Sample template parses cleanly with zero errors
    template_bytes = get_sample_csv_template(reference_date=date(2026, 12, 4))
    valid_tpl, err_tpl, dup_tpl = parse_and_validate_csv(
        io.BytesIO(template_bytes), existing_transactions_df=existing_df
    )
    assert len(err_tpl) == 0
    assert len(valid_tpl) == 2  # Campus Lunch on 2026-12-03 is skipped as duplicate
    assert dup_tpl == 1

    # Invalid CSV missing required columns
    bad_cols_csv = b"title,amount\nCoffee,50\n"
    valid_bad, err_bad, _ = parse_and_validate_csv(io.BytesIO(bad_cols_csv))
    assert len(valid_bad) == 0
    assert len(err_bad) == 1 and "Missing required CSV column" in err_bad[0]

    # Mixed valid, invalid, and in-file duplicate rows
    mixed_csv = (
        "title,amount,type,category,date,payment_method,description\n"
        "Freelance Logo,2500,Income,Freelancing,2026-12-04,UPI,Design gig\n"
        "Freelance Logo,2500,Income,Freelancing,2026-12-04,UPI,Duplicate in CSV\n"
        "Broken Row,-100,Expense,Food,2026-12-04,UPI,Negative amount\n"
        ",200,Expense,Food,2026-12-04,UPI,Missing title\n"
    ).encode("utf-8")

    valid_rows, errors, dup_count = parse_and_validate_csv(
        io.BytesIO(mixed_csv), existing_transactions_df=existing_df
    )
    assert len(valid_rows) == 1
    assert dup_count == 1
    assert len(errors) == 2


# ---------------------------------------------------------------------------
# 7. Demo Data Lifecycle Tests
# ---------------------------------------------------------------------------


def test_demo_data_load_and_clear_preserves_user_data(temp_db: Path) -> None:
    """Ensure clearing demo data removes only demo records and keeps user entries."""
    user_tx_id = db.add_transaction(
        title="My Real Salary",
        amount=40000.0,
        tx_type="Income",
        category="Salary",
        tx_date="2026-12-01",
        payment_method="Bank Transfer",
        db_path=temp_db,
    )

    counts = db.load_demo_data(db_path=temp_db, reference_date=date(2026, 12, 4))
    assert counts["transactions"] > 10
    assert counts["budgets"] >= 5
    assert counts["savings_goals"] >= 2
    assert db.has_demo_data(db_path=temp_db) is True

    deleted = db.clear_demo_data(db_path=temp_db)
    assert deleted > 15
    assert db.has_demo_data(db_path=temp_db) is False

    remaining_tx = db.get_transactions(db_path=temp_db)
    assert len(remaining_tx) == 1
    assert int(remaining_tx.iloc[0]["id"]) == user_tx_id


# ---------------------------------------------------------------------------
# 8. Streamlit Page Smoke Tests
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "page_rel_path",
    [
        "pages/1_Dashboard.py",
        "pages/2_Transactions.py",
        "pages/3_Budgets.py",
        "pages/4_Analytics.py",
        "pages/5_Savings_Goals.py",
    ],
)
def test_streamlit_pages_render_without_exceptions(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, page_rel_path: str
) -> None:
    """Verify every FinTrack page renders cleanly with and without demo data."""
    from streamlit.testing.v1 import AppTest

    test_db = tmp_path / "ui_smoke.db"
    db.init_db(test_db)
    monkeypatch.setattr(db, "DEFAULT_DB_PATH", test_db)

    page_path = Path(__file__).resolve().parent.parent / page_rel_path

    # 1. Empty state render
    at_empty = AppTest.from_file(str(page_path), default_timeout=20)
    at_empty.run()
    assert not at_empty.exception, f"Exception on empty {page_rel_path}: {at_empty.exception}"

    # 2. Populated state render (with demo data)
    db.load_demo_data(db_path=test_db)
    at_full = AppTest.from_file(str(page_path), default_timeout=20)
    at_full.run()
    assert not at_full.exception, f"Exception on populated {page_rel_path}: {at_full.exception}"

