"""
database.py
-----------
Handles all SQLite database connections, schema creation, CRUD operations,
and sample/demo data management for FinTrack.

Keeping database logic separated from Streamlit UI code makes the application
easier to test, maintain, and understand.
"""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from datetime import date, timedelta
from pathlib import Path
from typing import Any, Generator

import pandas as pd

# Default path to the SQLite database inside the project's data/ directory
PROJECT_ROOT = Path(__file__).resolve().parent
DATA_DIR = PROJECT_ROOT / "data"
DEFAULT_DB_PATH = DATA_DIR / "fintrack.db"


@contextmanager
def get_connection(
    db_path: Path | str = DEFAULT_DB_PATH,
) -> Generator[sqlite3.Connection, None, None]:
    """
    Context manager that opens a SQLite connection, yields it with row access
    by column name, commits on success, rolls back on error, and closes cleanly.
    """
    path = Path(db_path)
    path.parent.mkdir(parents=True, exist_ok=True)

    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    try:
        yield conn
        conn.commit()
    except sqlite3.Error:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db(db_path: Path | str = DEFAULT_DB_PATH) -> None:
    """
    Create all required database tables if they do not already exist.
    Safe to call on every application startup.
    """
    with get_connection(db_path) as conn:
        cursor = conn.cursor()

        # 1. Transactions table
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS transactions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                amount REAL NOT NULL CHECK(amount > 0),
                type TEXT NOT NULL CHECK(type IN ('Income', 'Expense')),
                category TEXT NOT NULL,
                date TEXT NOT NULL,
                payment_method TEXT NOT NULL,
                description TEXT DEFAULT '',
                created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
            );
            """
        )

        # 2. Budgets table
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS budgets (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                category TEXT NOT NULL,
                monthly_limit REAL NOT NULL CHECK(monthly_limit > 0),
                month INTEGER NOT NULL CHECK(month BETWEEN 1 AND 12),
                year INTEGER NOT NULL CHECK(year >= 2000),
                UNIQUE(category, month, year)
            );
            """
        )

        # 3. Savings Goals table
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS savings_goals (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                goal_name TEXT NOT NULL,
                target_amount REAL NOT NULL CHECK(target_amount > 0),
                current_amount REAL NOT NULL DEFAULT 0 CHECK(current_amount >= 0),
                target_date TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
            );
            """
        )

        # 4. Internal tracker for seeded demo records so "Clear Demo Data"
        # only deletes demo rows and leaves user-created records untouched.
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS demo_records (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                table_name TEXT NOT NULL,
                record_id INTEGER NOT NULL
            );
            """
        )

        # Useful indexes for faster filtering by date and category
        cursor.execute(
            "CREATE INDEX IF NOT EXISTS idx_transactions_date ON transactions(date);"
        )
        cursor.execute(
            "CREATE INDEX IF NOT EXISTS idx_transactions_type ON transactions(type);"
        )


# ---------------------------------------------------------------------------
# Transaction CRUD Operations
# ---------------------------------------------------------------------------


def add_transaction(
    title: str,
    amount: float,
    tx_type: str,
    category: str,
    tx_date: str | date,
    payment_method: str,
    description: str = "",
    db_path: Path | str = DEFAULT_DB_PATH,
) -> int:
    """Insert a new transaction and return its newly generated ID."""
    date_str = tx_date.isoformat() if isinstance(tx_date, date) else str(tx_date)
    with get_connection(db_path) as conn:
        cursor = conn.execute(
            """
            INSERT INTO transactions (
                title, amount, type, category, date, payment_method, description
            )
            VALUES (?, ?, ?, ?, ?, ?, ?);
            """,
            (
                title.strip(),
                round(float(amount), 2),
                tx_type,
                category,
                date_str,
                payment_method,
                (description or "").strip(),
            ),
        )
        return int(cursor.lastrowid)


def get_transactions(
    start_date: str | date | None = None,
    end_date: str | date | None = None,
    tx_type: str | None = None,
    category: str | None = None,
    search_query: str | None = None,
    db_path: Path | str = DEFAULT_DB_PATH,
) -> pd.DataFrame:
    """
    Fetch transactions matching optional filters as a Pandas DataFrame
    sorted by date descending, then id descending.
    """
    query = """
        SELECT id, title, amount, type, category, date, payment_method, description, created_at
        FROM transactions
        WHERE 1=1
    """
    params: list[Any] = []

    if start_date is not None:
        start_str = (
            start_date.isoformat()
            if isinstance(start_date, date)
            else str(start_date)
        )
        query += " AND date >= ?"
        params.append(start_str)

    if end_date is not None:
        end_str = (
            end_date.isoformat() if isinstance(end_date, date) else str(end_date)
        )
        query += " AND date <= ?"
        params.append(end_str)

    if tx_type and tx_type != "All":
        query += " AND type = ?"
        params.append(tx_type)

    if category and category != "All":
        query += " AND category = ?"
        params.append(category)

    if search_query and search_query.strip():
        like_term = f"%{search_query.strip()}%"
        query += (
            " AND (LOWER(title) LIKE LOWER(?)"
            " OR LOWER(description) LIKE LOWER(?)"
            " OR LOWER(category) LIKE LOWER(?)"
            " OR LOWER(payment_method) LIKE LOWER(?))"
        )
        params.extend([like_term, like_term, like_term, like_term])

    query += " ORDER BY date DESC, id DESC;"

    with get_connection(db_path) as conn:
        rows = conn.execute(query, params).fetchall()

    columns = [
        "id",
        "title",
        "amount",
        "type",
        "category",
        "date",
        "payment_method",
        "description",
        "created_at",
    ]
    if not rows:
        return pd.DataFrame(columns=columns)

    return pd.DataFrame([dict(row) for row in rows], columns=columns)


def get_transaction_by_id(
    tx_id: int, db_path: Path | str = DEFAULT_DB_PATH
) -> dict[str, Any] | None:
    """Return a single transaction as a dictionary, or None if not found."""
    with get_connection(db_path) as conn:
        row = conn.execute(
            """
            SELECT id, title, amount, type, category, date, payment_method, description, created_at
            FROM transactions
            WHERE id = ?;
            """,
            (int(tx_id),),
        ).fetchone()
    return dict(row) if row else None


def update_transaction(
    tx_id: int,
    title: str,
    amount: float,
    tx_type: str,
    category: str,
    tx_date: str | date,
    payment_method: str,
    description: str = "",
    db_path: Path | str = DEFAULT_DB_PATH,
) -> bool:
    """Update an existing transaction. Returns True if a row was updated."""
    date_str = tx_date.isoformat() if isinstance(tx_date, date) else str(tx_date)
    with get_connection(db_path) as conn:
        cursor = conn.execute(
            """
            UPDATE transactions
            SET title = ?, amount = ?, type = ?, category = ?,
                date = ?, payment_method = ?, description = ?
            WHERE id = ?;
            """,
            (
                title.strip(),
                round(float(amount), 2),
                tx_type,
                category,
                date_str,
                payment_method,
                (description or "").strip(),
                int(tx_id),
            ),
        )
        return cursor.rowcount > 0


def delete_transaction(
    tx_id: int, db_path: Path | str = DEFAULT_DB_PATH
) -> bool:
    """Delete a transaction by ID. Returns True if a row was deleted."""
    with get_connection(db_path) as conn:
        conn.execute(
            "DELETE FROM demo_records WHERE table_name = 'transactions' AND record_id = ?;",
            (int(tx_id),),
        )
        cursor = conn.execute(
            "DELETE FROM transactions WHERE id = ?;", (int(tx_id),)
        )
        return cursor.rowcount > 0


def transaction_exists(
    title: str,
    amount: float,
    tx_type: str,
    category: str,
    tx_date: str | date,
    payment_method: str,
    db_path: Path | str = DEFAULT_DB_PATH,
) -> bool:
    """Check whether an identical transaction already exists in the database."""
    date_str = tx_date.isoformat() if isinstance(tx_date, date) else str(tx_date)
    with get_connection(db_path) as conn:
        row = conn.execute(
            """
            SELECT 1
            FROM transactions
            WHERE LOWER(TRIM(title)) = LOWER(TRIM(?))
              AND ROUND(amount, 2) = ROUND(?, 2)
              AND type = ?
              AND category = ?
              AND date = ?
              AND payment_method = ?
            LIMIT 1;
            """,
            (
                title.strip(),
                round(float(amount), 2),
                tx_type,
                category,
                date_str,
                payment_method,
            ),
        ).fetchone()
    return row is not None


# ---------------------------------------------------------------------------
# Budget CRUD Operations
# ---------------------------------------------------------------------------


def upsert_budget(
    category: str,
    monthly_limit: float,
    month: int,
    year: int,
    db_path: Path | str = DEFAULT_DB_PATH,
) -> int:
    """
    Create or update a monthly budget for a category (or 'Overall')
    in a given month and year. Returns the budget record ID.
    """
    with get_connection(db_path) as conn:
        existing = conn.execute(
            """
            SELECT id FROM budgets
            WHERE category = ? AND month = ? AND year = ?;
            """,
            (category, int(month), int(year)),
        ).fetchone()

        if existing:
            conn.execute(
                """
                UPDATE budgets
                SET monthly_limit = ?
                WHERE id = ?;
                """,
                (round(float(monthly_limit), 2), existing["id"]),
            )
            return int(existing["id"])

        cursor = conn.execute(
            """
            INSERT INTO budgets (category, monthly_limit, month, year)
            VALUES (?, ?, ?, ?);
            """,
            (category, round(float(monthly_limit), 2), int(month), int(year)),
        )
        return int(cursor.lastrowid)


def get_budgets(
    month: int | None = None,
    year: int | None = None,
    db_path: Path | str = DEFAULT_DB_PATH,
) -> pd.DataFrame:
    """Return budgets optionally filtered by month and year."""
    query = """
        SELECT id, category, monthly_limit, month, year
        FROM budgets
        WHERE 1=1
    """
    params: list[Any] = []
    if month is not None:
        query += " AND month = ?"
        params.append(int(month))
    if year is not None:
        query += " AND year = ?"
        params.append(int(year))

    query += " ORDER BY CASE WHEN category = 'Overall' THEN 0 ELSE 1 END, category ASC;"

    with get_connection(db_path) as conn:
        rows = conn.execute(query, params).fetchall()

    columns = ["id", "category", "monthly_limit", "month", "year"]
    if not rows:
        return pd.DataFrame(columns=columns)
    return pd.DataFrame([dict(row) for row in rows], columns=columns)


def update_budget(
    budget_id: int,
    category: str,
    monthly_limit: float,
    month: int,
    year: int,
    db_path: Path | str = DEFAULT_DB_PATH,
) -> bool:
    """Update a budget record by ID."""
    with get_connection(db_path) as conn:
        cursor = conn.execute(
            """
            UPDATE budgets
            SET category = ?, monthly_limit = ?, month = ?, year = ?
            WHERE id = ?;
            """,
            (
                category,
                round(float(monthly_limit), 2),
                int(month),
                int(year),
                int(budget_id),
            ),
        )
        return cursor.rowcount > 0


def delete_budget(
    budget_id: int, db_path: Path | str = DEFAULT_DB_PATH
) -> bool:
    """Delete a budget record by ID."""
    with get_connection(db_path) as conn:
        conn.execute(
            "DELETE FROM demo_records WHERE table_name = 'budgets' AND record_id = ?;",
            (int(budget_id),),
        )
        cursor = conn.execute(
            "DELETE FROM budgets WHERE id = ?;", (int(budget_id),)
        )
        return cursor.rowcount > 0


# ---------------------------------------------------------------------------
# Savings Goals CRUD Operations
# ---------------------------------------------------------------------------


def add_savings_goal(
    goal_name: str,
    target_amount: float,
    current_amount: float,
    target_date: str | date,
    db_path: Path | str = DEFAULT_DB_PATH,
) -> int:
    """Create a new savings goal and return its ID."""
    date_str = (
        target_date.isoformat()
        if isinstance(target_date, date)
        else str(target_date)
    )
    with get_connection(db_path) as conn:
        cursor = conn.execute(
            """
            INSERT INTO savings_goals (goal_name, target_amount, current_amount, target_date)
            VALUES (?, ?, ?, ?);
            """,
            (
                goal_name.strip(),
                round(float(target_amount), 2),
                round(float(current_amount), 2),
                date_str,
            ),
        )
        return int(cursor.lastrowid)


def get_savings_goals(db_path: Path | str = DEFAULT_DB_PATH) -> pd.DataFrame:
    """Return all savings goals ordered by target date ascending."""
    with get_connection(db_path) as conn:
        rows = conn.execute(
            """
            SELECT id, goal_name, target_amount, current_amount, target_date, created_at
            FROM savings_goals
            ORDER BY target_date ASC, id DESC;
            """
        ).fetchall()

    columns = [
        "id",
        "goal_name",
        "target_amount",
        "current_amount",
        "target_date",
        "created_at",
    ]
    if not rows:
        return pd.DataFrame(columns=columns)
    return pd.DataFrame([dict(row) for row in rows], columns=columns)


def update_savings_goal(
    goal_id: int,
    goal_name: str,
    target_amount: float,
    current_amount: float,
    target_date: str | date,
    db_path: Path | str = DEFAULT_DB_PATH,
) -> bool:
    """Update all fields of an existing savings goal."""
    date_str = (
        target_date.isoformat()
        if isinstance(target_date, date)
        else str(target_date)
    )
    with get_connection(db_path) as conn:
        cursor = conn.execute(
            """
            UPDATE savings_goals
            SET goal_name = ?, target_amount = ?, current_amount = ?, target_date = ?
            WHERE id = ?;
            """,
            (
                goal_name.strip(),
                round(float(target_amount), 2),
                round(float(current_amount), 2),
                date_str,
                int(goal_id),
            ),
        )
        return cursor.rowcount > 0


def update_goal_progress(
    goal_id: int,
    new_current_amount: float,
    db_path: Path | str = DEFAULT_DB_PATH,
) -> bool:
    """Update only the saved amount for a savings goal."""
    with get_connection(db_path) as conn:
        cursor = conn.execute(
            """
            UPDATE savings_goals
            SET current_amount = ?
            WHERE id = ?;
            """,
            (round(max(0.0, float(new_current_amount)), 2), int(goal_id)),
        )
        return cursor.rowcount > 0


def delete_savings_goal(
    goal_id: int, db_path: Path | str = DEFAULT_DB_PATH
) -> bool:
    """Delete a savings goal by ID."""
    with get_connection(db_path) as conn:
        conn.execute(
            "DELETE FROM demo_records WHERE table_name = 'savings_goals' AND record_id = ?;",
            (int(goal_id),),
        )
        cursor = conn.execute(
            "DELETE FROM savings_goals WHERE id = ?;", (int(goal_id),)
        )
        return cursor.rowcount > 0


# ---------------------------------------------------------------------------
# Sample / Demo Data Management
# ---------------------------------------------------------------------------


def _shift_month(ref_date: date, months_back: int, day: int) -> date:
    """Return a valid date `months_back` calendar months before `ref_date`."""
    total_months = ref_date.year * 12 + (ref_date.month - 1) - months_back
    year = total_months // 12
    month = (total_months % 12) + 1
    # Clamp day to valid days in target month
    if month == 12:
        next_month = date(year + 1, 1, 1)
    else:
        next_month = date(year, month + 1, 1)
    max_day = (next_month - timedelta(days=1)).day
    clamped_day = min(day, max_day)
    result = date(year, month, clamped_day)
    # Keep demo transactions from appearing in the future relative to ref_date
    if months_back == 0 and result > ref_date:
        return ref_date
    return result


def has_demo_data(db_path: Path | str = DEFAULT_DB_PATH) -> bool:
    """Return True if tracked demo records currently exist in the database."""
    with get_connection(db_path) as conn:
        row = conn.execute("SELECT COUNT(*) AS cnt FROM demo_records;").fetchone()
    return bool(row and row["cnt"] > 0)


def load_demo_data(
    db_path: Path | str = DEFAULT_DB_PATH,
    reference_date: date | None = None,
) -> dict[str, int]:
    """
    Seed realistic Indian student/young-professional financial data anchored to
    `reference_date` (defaults to today) so all date filters work immediately.
    Returns counts of inserted records. Skips if demo data is already loaded.
    """
    if has_demo_data(db_path):
        return {"transactions": 0, "budgets": 0, "savings_goals": 0}

    ref = reference_date or date.today()

    sample_transactions = [
        # --- Current Month (0 months back) ---
        ("TechSpark Internship Stipend", 18000.0, "Income", "Internship", _shift_month(ref, 0, 1), "Bank Transfer", "Monthly software internship stipend"),
        ("UI/UX Freelance Landing Page", 6500.0, "Income", "Freelancing", _shift_month(ref, 0, 3), "UPI", "Freelance design milestone payment"),
        ("Hostel Mess & Room Rent", 6500.0, "Expense", "Hostel", _shift_month(ref, 0, 2), "UPI", "Monthly hostel accommodation and mess fee"),
        ("Campus Canteen & Coffee", 1450.0, "Expense", "Food", _shift_month(ref, 0, 4), "UPI", "Daily meals, chai, and snacks"),
        ("Metro & Auto Commute", 920.0, "Expense", "Travel", _shift_month(ref, 0, 5), "UPI", "Metro smart card top-up & autos"),
        ("Mobile & Wi-Fi Recharge", 799.0, "Expense", "Bills", _shift_month(ref, 0, 2), "UPI", "Monthly broadband and mobile pack"),
        ("Python & Data Science Course", 1499.0, "Expense", "Education", _shift_month(ref, 0, 3), "Debit Card", "Online certification renewal"),
        ("Weekend Movie & Bowling", 850.0, "Expense", "Entertainment", _shift_month(ref, 0, 6), "UPI", "Outing with college friends"),
        ("Pharmacy & Vitamins", 480.0, "Expense", "Healthcare", _shift_month(ref, 0, 4), "Cash", "General medicines"),
        ("Grocery & Snacks Stock", 1620.0, "Expense", "Food", _shift_month(ref, 0, 7), "UPI", "Weekly hostel snacks & fruits"),

        # --- Last Month (1 month back) ---
        ("TechSpark Internship Stipend", 18000.0, "Income", "Internship", _shift_month(ref, 1, 1), "Bank Transfer", "Monthly internship stipend"),
        ("Merit Scholarship Installment", 5000.0, "Income", "Scholarship", _shift_month(ref, 1, 10), "Bank Transfer", "Semester merit scholarship"),
        ("Hostel Mess & Room Rent", 6500.0, "Expense", "Hostel", _shift_month(ref, 1, 2), "UPI", "Monthly hostel fee"),
        ("Swiggy & Mess Extras", 3200.0, "Expense", "Food", _shift_month(ref, 1, 12), "UPI", "Meals and late-night study snacks"),
        ("Train Ticket Home", 1450.0, "Expense", "Travel", _shift_month(ref, 1, 15), "Net Banking", "Round-trip weekend travel"),
        ("Winter Hoodie & Shoes", 2899.0, "Expense", "Shopping", _shift_month(ref, 1, 18), "Debit Card", "Seasonal clothing purchase"),
        ("Reference Textbooks", 1250.0, "Expense", "Education", _shift_month(ref, 1, 8), "UPI", "Semester engineering books"),
        ("Spotify & Streaming Bundle", 499.0, "Expense", "Entertainment", _shift_month(ref, 1, 20), "Debit Card", "Monthly subscriptions"),
        ("Mobile & Electricity Share", 950.0, "Expense", "Bills", _shift_month(ref, 1, 5), "UPI", "Utilities and data plan"),

        # --- 2 Months Back ---
        ("TechSpark Internship Stipend", 18000.0, "Income", "Internship", _shift_month(ref, 2, 1), "Bank Transfer", "Monthly internship stipend"),
        ("Python Automation Script Gig", 4200.0, "Income", "Freelancing", _shift_month(ref, 2, 14), "UPI", "Data cleaning freelance project"),
        ("Hostel Mess & Room Rent", 6500.0, "Expense", "Hostel", _shift_month(ref, 2, 2), "UPI", "Monthly hostel fee"),
        ("Dining Out & Groceries", 2950.0, "Expense", "Food", _shift_month(ref, 2, 11), "UPI", "Cafes and groceries"),
        ("Cab & Bus Travel", 1180.0, "Expense", "Travel", _shift_month(ref, 2, 19), "UPI", "Local commute"),
        ("Desk Lamp & Stationery", 1340.0, "Expense", "Shopping", _shift_month(ref, 2, 22), "UPI", "Study desk essentials"),
        ("Dental Checkup", 900.0, "Expense", "Healthcare", _shift_month(ref, 2, 16), "Cash", "Routine clinic visit"),
        ("Internet & Phone Bill", 799.0, "Expense", "Bills", _shift_month(ref, 2, 4), "UPI", "Monthly recharge"),

        # --- 3 Months Back ---
        ("TechSpark Internship Stipend", 16000.0, "Income", "Internship", _shift_month(ref, 3, 1), "Bank Transfer", "Initial internship stipend"),
        ("Hackathon Prize Share", 3500.0, "Income", "Other Income", _shift_month(ref, 3, 21), "UPI", "College hackathon runner-up"),
        ("Hostel Mess & Room Rent", 6500.0, "Expense", "Hostel", _shift_month(ref, 3, 2), "UPI", "Monthly hostel fee"),
        ("Meals & Coffee", 2600.0, "Expense", "Food", _shift_month(ref, 3, 13), "UPI", "Daily food expenses"),
        ("Exam Registration Fee", 1800.0, "Expense", "Education", _shift_month(ref, 3, 9), "Net Banking", "Certification exam fee"),
        ("College Fest & Outing", 1400.0, "Expense", "Entertainment", _shift_month(ref, 3, 24), "UPI", "Cultural fest passes"),
        ("Internet & Phone Bill", 799.0, "Expense", "Bills", _shift_month(ref, 3, 5), "UPI", "Monthly recharge"),
    ]

    sample_budgets = [
        ("Overall", 16000.0, ref.month, ref.year),
        ("Food", 3500.0, ref.month, ref.year),
        ("Hostel", 6500.0, ref.month, ref.year),
        ("Travel", 1500.0, ref.month, ref.year),
        ("Education", 1800.0, ref.month, ref.year),
        ("Entertainment", 1000.0, ref.month, ref.year),
        ("Bills", 1000.0, ref.month, ref.year),
    ]

    sample_goals = [
        ("New Laptop Upgrade", 65000.0, 38500.0, (ref + timedelta(days=150)).isoformat()),
        ("Emergency Student Fund", 25000.0, 18000.0, (ref + timedelta(days=90)).isoformat()),
        ("Goa Graduation Trip", 15000.0, 15000.0, (ref + timedelta(days=45)).isoformat()),
    ]

    tx_count = 0
    budget_count = 0
    goal_count = 0

    with get_connection(db_path) as conn:
        for title, amount, tx_type, category, tx_date, method, desc in sample_transactions:
            cur = conn.execute(
                """
                INSERT INTO transactions (title, amount, type, category, date, payment_method, description)
                VALUES (?, ?, ?, ?, ?, ?, ?);
                """,
                (title, amount, tx_type, category, tx_date.isoformat(), method, desc),
            )
            conn.execute(
                "INSERT INTO demo_records (table_name, record_id) VALUES ('transactions', ?);",
                (cur.lastrowid,),
            )
            tx_count += 1

        for category, limit_amt, month, year in sample_budgets:
            existing = conn.execute(
                "SELECT id FROM budgets WHERE category = ? AND month = ? AND year = ?;",
                (category, month, year),
            ).fetchone()
            if not existing:
                cur = conn.execute(
                    """
                    INSERT INTO budgets (category, monthly_limit, month, year)
                    VALUES (?, ?, ?, ?);
                    """,
                    (category, limit_amt, month, year),
                )
                conn.execute(
                    "INSERT INTO demo_records (table_name, record_id) VALUES ('budgets', ?);",
                    (cur.lastrowid,),
                )
                budget_count += 1

        for name, target, current, target_dt in sample_goals:
            cur = conn.execute(
                """
                INSERT INTO savings_goals (goal_name, target_amount, current_amount, target_date)
                VALUES (?, ?, ?, ?);
                """,
                (name, target, current, target_dt),
            )
            conn.execute(
                "INSERT INTO demo_records (table_name, record_id) VALUES ('savings_goals', ?);",
                (cur.lastrowid,),
            )
            goal_count += 1

    return {
        "transactions": tx_count,
        "budgets": budget_count,
        "savings_goals": goal_count,
    }


def clear_demo_data(db_path: Path | str = DEFAULT_DB_PATH) -> int:
    """
    Delete all records that were inserted via `load_demo_data`, preserving
    any user-entered transactions, budgets, or savings goals.
    Returns total number of deleted records.
    """
    deleted = 0
    allowed_tables = {"transactions", "budgets", "savings_goals"}

    with get_connection(db_path) as conn:
        rows = conn.execute(
            "SELECT table_name, record_id FROM demo_records;"
        ).fetchall()

        for row in rows:
            table_name = row["table_name"]
            record_id = row["record_id"]
            if table_name in allowed_tables:
                cur = conn.execute(
                    f"DELETE FROM {table_name} WHERE id = ?;",
                    (record_id,),
                )
                deleted += cur.rowcount

        conn.execute("DELETE FROM demo_records;")

    return deleted
