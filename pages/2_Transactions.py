"""
2_Transactions.py
-----------------
Complete Transaction Management and CSV Import/Export module for FinTrack.
Supports adding, editing, deleting (with confirmation), searching, filtering,
sorting, duplicate prevention, and bulk CSV import/export.
"""

from __future__ import annotations

from datetime import date, datetime

import pandas as pd
import streamlit as st

from database import (
    add_transaction,
    delete_transaction,
    get_transaction_by_id,
    get_transactions,
    transaction_exists,
    update_transaction,
)
from utils.calculations import format_indian_date, format_inr
from utils.csv_handler import (
    export_transactions_to_csv,
    get_sample_csv_template,
    parse_and_validate_csv,
)
from utils.ui_helpers import render_empty_state, render_page_header
from utils.validators import (
    EXPENSE_CATEGORIES,
    INCOME_CATEGORIES,
    PAYMENT_METHODS,
    TRANSACTION_TYPES,
    validate_transaction,
)


def _render_add_transaction_tab() -> None:
    """Render the form for adding a new income or expense transaction."""
    st.subheader("Add New Transaction")
    st.caption(
        "Select Income or Expense first so the appropriate categories appear automatically."
    )

    tx_type = st.radio(
        "Transaction Type *",
        TRANSACTION_TYPES,
        horizontal=True,
        key="add_tx_type_selector",
    )
    categories = INCOME_CATEGORIES if tx_type == "Income" else EXPENSE_CATEGORIES

    with st.form("add_transaction_form", clear_on_submit=True):
        col1, col2 = st.columns(2)
        with col1:
            title = st.text_input(
                "Title *",
                placeholder="e.g., Monthly Internship Stipend or Campus Lunch",
                max_chars=120,
            )
            amount = st.number_input(
                "Amount (₹) *",
                min_value=0.0,
                step=50.0,
                format="%.2f",
            )
            category = st.selectbox("Category *", categories)

        with col2:
            tx_date = st.date_input(
                "Date *",
                value=date.today(),
                format="DD/MM/YYYY",
            )
            payment_method = st.selectbox("Payment Method *", PAYMENT_METHODS)
            description = st.text_input(
                "Description (Optional)",
                placeholder="Notes, merchant, or reference details",
                max_chars=250,
            )

        allow_duplicate = st.checkbox(
            "Allow saving even if an identical transaction already exists",
            value=False,
            help="Prevents accidental double submissions.",
        )

        submitted = st.form_submit_button(
            "Add Transaction", type="primary", use_container_width=True
        )

    if submitted:
        is_valid, err_msg, cleaned = validate_transaction(
            title=title,
            amount=amount,
            tx_type=tx_type,
            category=category,
            tx_date=tx_date,
            payment_method=payment_method,
        )
        if not is_valid or cleaned is None:
            st.error(err_msg)
            return

        # Guard against accidental duplicate submissions
        already_exists = transaction_exists(
            title=cleaned["title"],
            amount=cleaned["amount"],
            tx_type=cleaned["type"],
            category=cleaned["category"],
            tx_date=cleaned["date"],
            payment_method=cleaned["payment_method"],
        )
        if already_exists and not allow_duplicate:
            st.warning(
                "An identical transaction (same title, amount, type, category, date, "
                "and payment method) already exists. Tick the confirmation checkbox above "
                "if you intentionally want to add another identical entry."
            )
            return

        new_id = add_transaction(
            title=cleaned["title"],
            amount=cleaned["amount"],
            tx_type=cleaned["type"],
            category=cleaned["category"],
            tx_date=cleaned["date"],
            payment_method=cleaned["payment_method"],
            description=description,
        )
        st.success(
            f"Transaction #{new_id} ('{cleaned['title']}' — "
            f"{format_inr(cleaned['amount'])}) added successfully!"
        )


def _render_view_and_filter_tab() -> None:
    """Render search, filters, sorting, transactions table, and CSV export."""
    all_df = get_transactions()

    if all_df.empty:
        render_empty_state(
            "No Transactions Yet",
            "Add your first transaction in the 'Add Transaction' tab or import a CSV file.",
            icon="🧾",
        )
        return

    with st.container(border=True):
        st.markdown("**Search & Filter Transactions**")
        f1, f2, f3, f4 = st.columns([1.5, 1, 1, 1])

        with f1:
            search_query = st.text_input(
                "Search",
                placeholder="Search title, category, method, or notes...",
                key="tx_search_input",
            )
        with f2:
            filter_type = st.selectbox(
                "Type", ["All", "Income", "Expense"], key="tx_filter_type"
            )
        with f3:
            if filter_type == "Income":
                cat_options = ["All"] + INCOME_CATEGORIES
            elif filter_type == "Expense":
                cat_options = ["All"] + EXPENSE_CATEGORIES
            else:
                cat_options = ["All"] + sorted(
                    set(INCOME_CATEGORIES + EXPENSE_CATEGORIES)
                )
            filter_category = st.selectbox(
                "Category", cat_options, key="tx_filter_category"
            )
        with f4:
            sort_option = st.selectbox(
                "Sort By",
                [
                    "Date (Newest First)",
                    "Date (Oldest First)",
                    "Amount (High to Low)",
                    "Amount (Low to High)",
                ],
                key="tx_sort_option",
            )

        min_db_date = datetime.strptime(str(all_df["date"].min()), "%Y-%m-%d").date()
        max_db_date = datetime.strptime(str(all_df["date"].max()), "%Y-%m-%d").date()

        d1, d2 = st.columns(2)
        with d1:
            start_date = st.date_input(
                "From Date",
                value=min_db_date,
                format="DD/MM/YYYY",
                key="tx_from_date",
            )
        with d2:
            end_date = st.date_input(
                "To Date",
                value=max(max_db_date, date.today()),
                format="DD/MM/YYYY",
                key="tx_to_date",
            )

    if start_date > end_date:
        st.error("'From Date' cannot be later than 'To Date'.")
        return

    filtered_df = get_transactions(
        start_date=start_date,
        end_date=end_date,
        tx_type=filter_type,
        category=filter_category,
        search_query=search_query,
    )

    # Apply sorting
    if not filtered_df.empty:
        if sort_option == "Date (Newest First)":
            filtered_df = filtered_df.sort_values(
                by=["date", "id"], ascending=[False, False]
            )
        elif sort_option == "Date (Oldest First)":
            filtered_df = filtered_df.sort_values(
                by=["date", "id"], ascending=[True, True]
            )
        elif sort_option == "Amount (High to Low)":
            filtered_df = filtered_df.sort_values(
                by=["amount", "date"], ascending=[False, False]
            )
        elif sort_option == "Amount (Low to High)":
            filtered_df = filtered_df.sort_values(
                by=["amount", "date"], ascending=[True, False]
            )

    # Summary strip for filtered results
    filtered_income = (
        float(filtered_df[filtered_df["type"] == "Income"]["amount"].sum())
        if not filtered_df.empty
        else 0.0
    )
    filtered_expense = (
        float(filtered_df[filtered_df["type"] == "Expense"]["amount"].sum())
        if not filtered_df.empty
        else 0.0
    )

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Matching Records", len(filtered_df))
    m2.metric("Filtered Income", format_inr(filtered_income))
    m3.metric("Filtered Expenses", format_inr(filtered_expense))
    m4.metric("Net Total", format_inr(filtered_income - filtered_expense))

    if filtered_df.empty:
        render_empty_state(
            "No Matching Transactions",
            "Adjust your search term, category, or date range to view transactions.",
            icon="🔍",
        )
    else:
        display_df = pd.DataFrame(
            {
                "ID": filtered_df["id"],
                "Date": filtered_df["date"].apply(format_indian_date),
                "Title": filtered_df["title"],
                "Type": filtered_df["type"],
                "Category": filtered_df["category"],
                "Payment Method": filtered_df["payment_method"],
                "Amount": filtered_df["amount"].apply(format_inr),
                "Description": filtered_df["description"].replace("", "—"),
            }
        )
        st.dataframe(display_df, use_container_width=True, hide_index=True)

    # --- Export Buttons ---
    st.markdown("#### Export Transactions")
    exp_col1, exp_col2 = st.columns(2)
    with exp_col1:
        st.download_button(
            label=f"Export Filtered Transactions ({len(filtered_df)})",
            data=export_transactions_to_csv(filtered_df),
            file_name=f"fintrack_filtered_{date.today().isoformat()}.csv",
            mime="text/csv",
            disabled=filtered_df.empty,
            use_container_width=True,
        )
    with exp_col2:
        st.download_button(
            label=f"Export All Transactions ({len(all_df)})",
            data=export_transactions_to_csv(all_df),
            file_name=f"fintrack_all_transactions_{date.today().isoformat()}.csv",
            mime="text/csv",
            use_container_width=True,
        )


def _render_edit_delete_tab() -> None:
    """Render controls to edit or delete an existing transaction safely."""
    all_df = get_transactions()
    if all_df.empty:
        render_empty_state(
            "No Transactions to Edit",
            "Add a transaction first before editing or deleting records.",
            icon="✏️",
        )
        return

    tx_options = {
        int(row["id"]): (
            f"#{row['id']} · {format_indian_date(row['date'])} · "
            f"{row['title']} ({row['type']} {format_inr(row['amount'])})"
        )
        for _, row in all_df.iterrows()
    }

    selected_id = st.selectbox(
        "Select Transaction to Edit or Delete",
        options=list(tx_options.keys()),
        format_func=lambda tid: tx_options[tid],
        key="edit_tx_selector",
    )

    tx = get_transaction_by_id(selected_id)
    if tx is None:
        st.error("Selected transaction could not be found.")
        return

    edit_type = st.radio(
        "Transaction Type *",
        TRANSACTION_TYPES,
        index=0 if tx["type"] == "Income" else 1,
        horizontal=True,
        key=f"edit_tx_type_{selected_id}",
    )
    categories = INCOME_CATEGORIES if edit_type == "Income" else EXPENSE_CATEGORIES
    if tx["category"] not in categories:
        categories = [tx["category"]] + categories

    with st.form(f"edit_tx_form_{selected_id}"):
        col1, col2 = st.columns(2)
        with col1:
            new_title = st.text_input("Title *", value=tx["title"], max_chars=120)
            new_amount = st.number_input(
                "Amount (₹) *",
                min_value=0.0,
                value=float(tx["amount"]),
                step=50.0,
                format="%.2f",
            )
            cat_idx = (
                categories.index(tx["category"])
                if tx["category"] in categories
                else 0
            )
            new_category = st.selectbox("Category *", categories, index=cat_idx)

        with col2:
            parsed_dt = datetime.strptime(tx["date"], "%Y-%m-%d").date()
            new_date = st.date_input(
                "Date *", value=parsed_dt, format="DD/MM/YYYY"
            )
            methods = (
                PAYMENT_METHODS
                if tx["payment_method"] in PAYMENT_METHODS
                else [tx["payment_method"]] + PAYMENT_METHODS
            )
            method_idx = methods.index(tx["payment_method"])
            new_method = st.selectbox(
                "Payment Method *", methods, index=method_idx
            )
            new_desc = st.text_input(
                "Description (Optional)",
                value=tx["description"] or "",
                max_chars=250,
            )

        save_clicked = st.form_submit_button(
            "Save Changes", type="primary", use_container_width=True
        )

    if save_clicked:
        is_valid, err_msg, cleaned = validate_transaction(
            title=new_title,
            amount=new_amount,
            tx_type=edit_type,
            category=new_category,
            tx_date=new_date,
            payment_method=new_method,
        )
        if not is_valid or cleaned is None:
            st.error(err_msg)
        else:
            updated = update_transaction(
                tx_id=selected_id,
                title=cleaned["title"],
                amount=cleaned["amount"],
                tx_type=cleaned["type"],
                category=cleaned["category"],
                tx_date=cleaned["date"],
                payment_method=cleaned["payment_method"],
                description=new_desc,
            )
            if updated:
                st.success(f"Transaction #{selected_id} updated successfully!")
                st.rerun()
            else:
                st.error("Failed to update transaction.")

    st.divider()
    with st.container(border=True):
        st.markdown("#### Danger Zone — Delete Transaction")
        st.warning(
            f"Deleting transaction **#{selected_id} ({tx['title']} — "
            f"{format_inr(tx['amount'])})** cannot be undone."
        )
        confirm_delete = st.checkbox(
            "I confirm I want to permanently delete this transaction",
            key=f"confirm_del_tx_{selected_id}",
        )
        if st.button(
            "Delete Transaction",
            type="secondary",
            disabled=not confirm_delete,
            key=f"btn_del_tx_{selected_id}",
        ):
            if delete_transaction(selected_id):
                st.success(f"Transaction #{selected_id} deleted.")
                st.rerun()
            else:
                st.error("Could not delete transaction.")


def _render_csv_import_tab() -> None:
    """Render CSV upload, validation, duplicate filtering, and template download."""
    st.subheader("Import Transactions from CSV")
    st.write(
        "Upload a `.csv` file with columns: "
        "`title`, `amount`, `type`, `category`, `date`, `payment_method`, and optional `description`."
    )

    st.download_button(
        label="Download Sample CSV Template",
        data=get_sample_csv_template(),
        file_name="fintrack_sample_template.csv",
        mime="text/csv",
    )

    uploaded_file = st.file_uploader(
        "Choose a CSV file",
        type=["csv"],
        key="csv_uploader",
    )

    if uploaded_file is None:
        return

    existing_df = get_transactions()
    valid_rows, errors, duplicate_count = parse_and_validate_csv(
        uploaded_file, existing_transactions_df=existing_df
    )

    s1, s2, s3 = st.columns(3)
    s1.metric("Valid New Rows", len(valid_rows))
    s2.metric("Duplicates Skipped", duplicate_count)
    s3.metric("Invalid Rows", len(errors))

    if errors:
        with st.expander(f"View {len(errors)} validation issue(s)", expanded=True):
            for err in errors:
                st.error(err)

    if valid_rows:
        st.markdown("**Preview of Transactions Ready to Import**")
        preview_df = pd.DataFrame(valid_rows)
        st.dataframe(preview_df, use_container_width=True, hide_index=True)

        if st.button(
            f"Import {len(valid_rows)} Valid Transaction(s)",
            type="primary",
            use_container_width=True,
        ):
            inserted = 0
            for row in valid_rows:
                add_transaction(
                    title=row["title"],
                    amount=row["amount"],
                    tx_type=row["type"],
                    category=row["category"],
                    tx_date=row["date"],
                    payment_method=row["payment_method"],
                    description=row["description"],
                )
                inserted += 1
            st.success(f"Successfully imported {inserted} transaction(s)!")
    elif not errors and duplicate_count > 0:
        st.info("All rows in this CSV already exist in your FinTrack database.")


def render_transactions_page() -> None:
    """Main entry point for the Transactions page."""
    render_page_header(
        "Transactions",
        "Record income and expenses, search your ledger, and import or export CSV files.",
    )

    tab_all, tab_add, tab_edit, tab_csv = st.tabs(
        [
            "All Transactions",
            "Add Transaction",
            "Edit / Delete",
            "CSV Import",
        ]
    )

    with tab_all:
        _render_view_and_filter_tab()
    with tab_add:
        _render_add_transaction_tab()
    with tab_edit:
        _render_edit_delete_tab()
    with tab_csv:
        _render_csv_import_tab()


render_transactions_page()
