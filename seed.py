"""Optional helper to inject faux expense data for trying out the app.

Run BEFORE starting the server to have sample data ready:

    python seed.py            # add sample expenses (keeps any existing rows)
    python seed.py --reset    # wipe the table first, then add sample expenses

Dates are anchored to the current and previous month so the monthly summary
and date-range filters always have something to show.
"""

import argparse
from datetime import date, datetime

from db import get_connection, init_db

# (title, amount, category, day_of_month, note) — kept to days <= 28 so they're
# valid in every month. `months_back` of 0 = current month, 1 = previous month.
CURRENT_MONTH = [
    ("Groceries - weekly run", 2450.00, "groceries", 3, "supermarket"),
    ("Metro card recharge", 500.00, "transport", 5, None),
    ("Dinner with friends", 1840.00, "food", 8, "Italian place"),
    ("Electricity bill", 1320.00, "billing", 10, None),
    ("Running shoes", 3299.00, "shopping", 12, None),
    ("Movie tickets", 760.00, "entertainment", 14, "weekend"),
    ("Pharmacy", 430.50, "health", 15, "cold meds"),
    ("Morning coffee", 180.00, "food", 16, None),
]

PREVIOUS_MONTH = [
    ("Internet bill", 999.00, "billing", 6, None),
    ("Groceries - monthly", 2100.00, "groceries", 9, None),
    ("Cab to airport", 650.00, "transport", 18, None),
    ("New headphones", 2499.00, "shopping", 22, "sale"),
]


def _shift_month(d, months_back):
    """Return (year, month) for `months_back` months before date `d`."""
    month_index = d.year * 12 + (d.month - 1) - months_back
    return month_index // 12, month_index % 12 + 1


def build_rows():
    today = date.today()
    rows = []
    for months_back, batch in ((0, CURRENT_MONTH), (1, PREVIOUS_MONTH)):
        year, month = _shift_month(today, months_back)
        for title, amount, category, day, note in batch:
            iso_date = date(year, month, day).isoformat()
            rows.append((title, amount, category, iso_date, note))
    return rows


def main():
    parser = argparse.ArgumentParser(description="Inject faux expense data.")
    parser.add_argument(
        "--reset",
        action="store_true",
        help="Delete all existing expenses before inserting the sample data.",
    )
    args = parser.parse_args()

    init_db()
    rows = build_rows()
    created_at = datetime.now().isoformat(timespec="seconds")

    with get_connection() as conn:
        if args.reset:
            conn.execute("DELETE FROM expenses;")
            print("Cleared existing expenses.")
        conn.executemany(
            """INSERT INTO expenses (title, amount, category, date, note, created_at)
               VALUES (?, ?, ?, ?, ?, ?)""",
            [(*row, created_at) for row in rows],
        )
        total = conn.execute("SELECT COUNT(*) FROM expenses;").fetchone()[0]

    print(f"Inserted {len(rows)} sample expenses. Database now has {total} rows.")
    print("Start the app with:  python app.py")


if __name__ == "__main__":
    main()
