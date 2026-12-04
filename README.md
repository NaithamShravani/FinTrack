# FinTrack — Personal Finance & Expense Analytics Dashboard

> **Understand your money. Control your future.**

**FinTrack** is a production-structured, persistent personal finance management and expense analytics web application built with **Python**, **Streamlit**, **SQLite**, **Pandas**, and **Plotly**. Designed with a clean, SaaS-style light interface, FinTrack empowers students and young professionals to track cash flow in Indian Rupees (`₹`), enforce monthly budgets with automated threshold alerts, plan savings milestones, import/export bank-style CSV statements, and uncover spending patterns through interactive visual analytics.

---

## Project Description

Managing personal finances as a student or early-career professional often relies on scattered notes or static spreadsheets that lack real-time feedback and historical insights. **FinTrack** solves this with a modular, database-backed Python web application that separates SQLite persistence, input validation, financial calculations, CSV processing, and Plotly visualization into clean, beginner-friendly modules—demonstrating practical software architecture, relational data modeling, and interactive analytics in one cohesive product.

---

## Project Overview

- **Persistent Storage**: Every transaction, monthly budget, and savings goal is stored in a local SQLite database (`data/fintrack.db`) created automatically on first launch.
- **Zero Mock Analytics**: All KPI cards, progress bars, budget alerts, and summary observations are computed dynamically from real database records.
- **Modular Architecture**: Database logic (`database.py`), business calculations (`utils/calculations.py`), chart builders (`utils/charts.py`), input validators (`utils/validators.py`), CSV import/export (`utils/csv_handler.py`), and UI pages (`pages/`) are cleanly decoupled.
- **Beginner-Friendly & Tested**: Fully documented code backed by an automated `pytest` suite covering CRUD persistence, budget math, CSV deduplication, and Streamlit page rendering.

---

## Features

- **Dynamic Financial Dashboard**:
  - Real-time KPI summary cards: **Total Balance**, **Total Income**, **Total Expenses**, and **Savings Rate** formatted in Indian Rupees (`₹`).
  - Interactive date filters (`This month`, `Last month`, `Last 3 months`, `This year`, `All time`) that dynamically update all charts, metrics, and tables.
  - Monthly Income vs. Expenses bar chart, Category Expense Donut chart, Monthly Spending Trend, Highest Spending Category highlight, Budget Utilisation overview, and Recent Transactions table.
- **Complete Transaction Management**:
  - Add, edit, and delete Income and Expense transactions with dynamic category selection, form validation (`amount > 0`, required fields, valid dates), duplicate-submission prevention, and delete confirmation.
  - Live search, multi-criteria filtering (type, category, date range), and sorting by date or amount.
- **Monthly Budget Management & Alerts**:
  - Set an `Overall` monthly budget plus individual category limits.
  - Visual progress bars showing limit, actual spend, remaining amount, and `%` consumed with automated alerts at **75%** (warning), **90%** (strong warning), and **>100%** (exceeded notification).
- **Analytics & Reports**:
  - Interactive Plotly charts for Monthly Income vs. Expenses, Monthly Savings Trend, Category-wise Distribution, Top 5 Expense Categories, and Daily Spending Trend.
  - Key metrics (Average Monthly Expenses, Highest Spending Month, Income-to-Expense Ratio) and data-driven observations derived from filtered transactions.
- **Savings Goals Tracker**:
  - Create financial targets with target dates, track saved vs. remaining amounts and completion percentages, add quick contributions, edit details, celebrate achieved goals, and delete with confirmation.
- **CSV Import & Export**:
  - Export all or filtered transactions to CSV, download a sample CSV template, and bulk-import CSV files with column validation, row-level error reporting, and automatic duplicate skipping.
- **Demo Data Controls**:
  - One-click **Load Sample Data** for immediate exploration and **Clear Demo Data** to remove only seeded sample records while keeping personal entries intact.

---

## Tech Stack

| Layer | Technology | Purpose |
| :--- | :--- | :--- |
| **Language** | Python 3.11+ | Core application logic (tested on Python 3.13) |
| **Frontend & UI** | Streamlit | Multi-page SaaS-style web interface and state management |
| **Database** | SQLite (`sqlite3`) | Persistent local relational database with parameterized SQL |
| **Data Processing** | Pandas | Aggregation, filtering, sorting, and CSV parsing |
| **Visualization** | Plotly | Interactive financial charts and hover tooltips |
| **Testing** | Pytest | Unit, integration, persistence, and Streamlit `AppTest` suite |

---

## Project Structure

```text
FinTrack/
│
├── .streamlit/
│   └── config.toml              # Light SaaS theme configuration
│
├── assets/
│   └── styles.css               # Custom SaaS styling (cards, shadows, typography)
│
├── data/
│   └── .gitkeep                 # Database folder (fintrack.db is auto-created & gitignored)
│
├── pages/
│   ├── 1_Dashboard.py           # Homepage financial overview & KPIs
│   ├── 2_Transactions.py        # Add, view, filter, edit, delete & CSV import/export
│   ├── 3_Budgets.py             # Monthly overall & category budgets + alerts
│   ├── 4_Analytics.py           # Interactive financial reports & insights
│   └── 5_Savings_Goals.py       # Savings goals creation & progress tracker
│
├── tests/
│   └── test_fintrack.py         # Automated pytest suite (13 tests)
│
├── utils/
│   ├── __init__.py
│   ├── calculations.py          # INR/date formatting, metrics, budgets & goal math
│   ├── charts.py                # Reusable Plotly chart builders
│   ├── csv_handler.py           # CSV export, validation, deduplication & template
│   ├── ui_helpers.py            # Reusable KPI cards, empty states & progress bars
│   └── validators.py            # Categories, payment methods & input validation
│
├── .gitignore                   # Excludes venvs, caches, IDE files & local SQLite DBs
├── app.py                       # Main entry point, navigation, and sidebar demo controls
├── database.py                  # SQLite schema initialization, CRUD, and demo data logic
├── requirements.txt             # Python dependencies
└── README.md                    # Project documentation
```

---

## Installation Instructions

1. **Clone the repository:**
   ```bash
   git clone https://github.com/<your-username>/FinTrack.git
   cd FinTrack
   ```

2. **Create and activate a virtual environment (recommended):**
   ```bash
   python -m venv .venv
   # Windows (PowerShell):
   .venv\Scripts\Activate.ps1
   # macOS / Linux:
   source .venv/bin/activate
   ```

3. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

4. **Launch the application:**
   ```bash
   streamlit run app.py
   ```
   FinTrack will automatically initialize `data/fintrack.db` on first launch and open at `http://localhost:8501`.

5. **Run the automated tests:**
   ```bash
   pytest -v tests/test_fintrack.py
   ```

---

## Database Schema

FinTrack initializes four SQLite tables automatically via `database.init_db()` using parameterized SQL queries:

- **`transactions`**: Stores all income and expense entries (`id`, `title`, `amount`, `type`, `category`, `date`, `payment_method`, `description`, `created_at`).
- **`budgets`**: Stores monthly spending limits per category or `'Overall'` (`id`, `category`, `monthly_limit`, `month`, `year`) with a `UNIQUE(category, month, year)` constraint.
- **`savings_goals`**: Stores savings targets and progress (`id`, `goal_name`, `target_amount`, `current_amount`, `target_date`, `created_at`).
- **`demo_records`**: Tracks IDs of seeded sample data (`id`, `table_name`, `record_id`) so **Clear Demo Data** removes only sample rows without touching your personal entries.

---

## Screenshots

> Add screenshots of your running FinTrack application in an `assets/screenshots/` folder and link them below before or after pushing to GitHub.

| View | Description |
| :--- | :--- |
| **Dashboard Overview** | KPI summary cards, Income vs. Expenses chart, Category Donut, and Budget Utilisation |
| **Transactions & CSV** | Searchable ledger, instant category switching, edit/delete, and CSV import/export |
| **Budgets & Alerts** | Overall and category progress bars with 75%, 90%, and >100% threshold alerts |
| **Analytics & Reports** | Monthly savings trend, top 5 categories, daily spending trend, and summary insights |
| **Savings Goals** | Goal cards with target tracking, quick contributions, and completion badges |

---

## Future Improvements

- Recurring transactions for monthly rent, subscriptions, and stipends.
- Multi-account wallets (Cash, Bank Account, Credit Card balance tracking).
- PDF monthly financial report export.
- Multi-user authentication with optional cloud sync.
