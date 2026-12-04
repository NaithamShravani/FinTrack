"""
csv_handler.py
--------------
CSV import, export, column validation, duplicate detection, and sample
template generation for FinTrack transactions.
"""

from __future__ import annotations

import io
from datetime import date, timedelta
from typing import Any

import pandas as pd

from utils.validators import validate_transaction

REQUIRED_CSV_COLUMNS = [
    "title",
    "amount",
    "type",
    "category",
    "date",
    "payment_method",
]
EXPORT_COLUMNS = [
    "title",
    "amount",
    "type",
    "category",
    "date",
    "payment_method",
    "description",
]


def export_transactions_to_csv(df: pd.DataFrame) -> bytes:
    """
    Convert a transactions DataFrame into UTF-8 CSV bytes ready for download.
    """
    if df is None or df.empty:
        empty_df = pd.DataFrame(columns=EXPORT_COLUMNS)
        return empty_df.to_csv(index=False).encode("utf-8")

    export_df = df.copy()
    for col in EXPORT_COLUMNS:
        if col not in export_df.columns:
            export_df[col] = ""

    return export_df[EXPORT_COLUMNS].to_csv(index=False).encode("utf-8")


def get_sample_csv_template(reference_date: date | None = None) -> bytes:
    """
    Generate a clean sample CSV template showing the expected columns
    and valid date/category formats.
    """
    ref = reference_date or date.today()
    sample_rows = [
        {
            "title": "Internship Stipend",
            "amount": 15000.00,
            "type": "Income",
            "category": "Internship",
            "date": ref.isoformat(),
            "payment_method": "Bank Transfer",
            "description": "Monthly stipend credit",
        },
        {
            "title": "Campus Lunch",
            "amount": 180.00,
            "type": "Expense",
            "category": "Food",
            "date": (ref - timedelta(days=1)).isoformat(),
            "payment_method": "UPI",
            "description": "Lunch with classmates",
        },
        {
            "title": "Metro Card Recharge",
            "amount": 500.00,
            "type": "Expense",
            "category": "Travel",
            "date": (ref - timedelta(days=2)).isoformat(),
            "payment_method": "UPI",
            "description": "Weekly commute pass",
        },
    ]
    return pd.DataFrame(sample_rows, columns=EXPORT_COLUMNS).to_csv(
        index=False
    ).encode("utf-8")


def _tx_signature(
    title: str,
    amount: float,
    tx_type: str,
    category: str,
    tx_date: str,
    payment_method: str,
) -> tuple[str, float, str, str, str, str]:
    """Create a normalized tuple signature to detect duplicate records."""
    return (
        title.strip().lower(),
        round(float(amount), 2),
        tx_type.strip(),
        category.strip(),
        tx_date.strip(),
        payment_method.strip(),
    )


def parse_and_validate_csv(
    file_source: Any,
    existing_transactions_df: pd.DataFrame | None = None,
) -> tuple[list[dict[str, Any]], list[str], int]:
    """
    Read and validate an uploaded CSV file.

    Args:
        file_source: Uploaded file object, BytesIO, or file path.
        existing_transactions_df: Existing DB transactions used to avoid
            importing duplicate records.

    Returns:
        (valid_rows, error_messages, duplicate_skipped_count)
    """
    try:
        raw_df = pd.read_csv(file_source, dtype=str, keep_default_na=False)
    except UnicodeDecodeError:
        if hasattr(file_source, "seek"):
            file_source.seek(0)
        try:
            raw_df = pd.read_csv(
                file_source, dtype=str, keep_default_na=False, encoding="latin-1"
            )
        except Exception as exc:
            return [], [f"Could not read CSV file: {exc}"], 0
    except Exception as exc:
        return [], [f"Could not read CSV file: {exc}"], 0

    if raw_df.empty and len(raw_df.columns) == 0:
        return [], ["The uploaded CSV file is empty."], 0

    # Normalize column headers to lowercase/stripped for friendly matching
    raw_df.columns = [str(col).strip().lower() for col in raw_df.columns]

    missing_cols = [
        col for col in REQUIRED_CSV_COLUMNS if col not in raw_df.columns
    ]
    if missing_cols:
        return (
            [],
            [
                "Missing required CSV column(s): "
                + ", ".join(missing_cols)
                + ". Expected: "
                + ", ".join(REQUIRED_CSV_COLUMNS)
            ],
            0,
        )

    if raw_df.empty:
        return [], ["The CSV file contains headers but no transaction rows."], 0

    # Build set of existing signatures for O(1) duplicate checks
    seen_signatures: set[tuple[str, float, str, str, str, str]] = set()
    if existing_transactions_df is not None and not existing_transactions_df.empty:
        for _, ex in existing_transactions_df.iterrows():
            seen_signatures.add(
                _tx_signature(
                    str(ex["title"]),
                    float(ex["amount"]),
                    str(ex["type"]),
                    str(ex["category"]),
                    str(ex["date"]),
                    str(ex["payment_method"]),
                )
            )

    valid_rows: list[dict[str, Any]] = []
    errors: list[str] = []
    duplicate_count = 0

    for idx, row in raw_df.iterrows():
        row_num = int(idx) + 2  # Account for 1-based indexing + header row
        title = row.get("title", "")
        amount = row.get("amount", "")
        tx_type = row.get("type", "")
        category = row.get("category", "")
        tx_date = row.get("date", "")
        payment_method = row.get("payment_method", "")
        description = row.get("description", "").strip() if "description" in raw_df.columns else ""

        is_valid, err_msg, cleaned = validate_transaction(
            title=title,
            amount=amount,
            tx_type=tx_type,
            category=category,
            tx_date=tx_date,
            payment_method=payment_method,
        )

        if not is_valid or cleaned is None:
            errors.append(f"Row {row_num}: {err_msg}")
            continue

        iso_date = cleaned["date"].isoformat()
        sig = _tx_signature(
            cleaned["title"],
            cleaned["amount"],
            cleaned["type"],
            cleaned["category"],
            iso_date,
            cleaned["payment_method"],
        )

        if sig in seen_signatures:
            duplicate_count += 1
            continue

        seen_signatures.add(sig)
        valid_rows.append(
            {
                "title": cleaned["title"],
                "amount": cleaned["amount"],
                "type": cleaned["type"],
                "category": cleaned["category"],
                "date": iso_date,
                "payment_method": cleaned["payment_method"],
                "description": description,
            }
        )

    return valid_rows, errors, duplicate_count
