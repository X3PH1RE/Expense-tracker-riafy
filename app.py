"""Expense Tracker — Flask backend.

A single-table CRUD JSON API plus a small monthly-summary endpoint, serving a
vanilla HTML/CSS/JS frontend. Run locally with `python app.py`.
"""

from datetime import date, datetime

from flask import Flask, jsonify, render_template, request

from db import get_connection, init_db, row_to_dict

# Fixed, validated category set. `other` is the catch-all so the breakdown
# stays clean and predictable.
CATEGORIES = [
    "food",
    "transport",
    "shopping",
    "billing",
    "groceries",
    "entertainment",
    "health",
    "other",
]

TITLE_MAX = 200
NOTE_MAX = 1000

app = Flask(__name__)


# --------------------------------------------------------------------------- #
# Validation helpers
# --------------------------------------------------------------------------- #
class ValidationError(Exception):
    """Raised when an incoming payload fails validation.

    Carries a top-level message plus a per-field map for the UI to render.
    """

    def __init__(self, message, fields=None):
        super().__init__(message)
        self.message = message
        self.fields = fields or {}


def _parse_date(value, field_name):
    """Validate an ISO YYYY-MM-DD string; return it normalized or raise."""
    if not isinstance(value, str) or not value.strip():
        raise ValidationError("Invalid input.", {field_name: "Date is required."})
    try:
        parsed = datetime.strptime(value.strip(), "%Y-%m-%d").date()
    except ValueError:
        raise ValidationError(
            "Invalid input.", {field_name: "Use a valid date (YYYY-MM-DD)."}
        )
    return parsed.isoformat()


def validate_expense(payload):
    """Validate and normalize an expense create/update payload.

    Returns a clean dict of (title, amount, category, date, note).
    Raises ValidationError with per-field messages on any problem.
    """
    if not isinstance(payload, dict):
        raise ValidationError("Request body must be a JSON object.")

    fields = {}

    # title
    title = payload.get("title")
    title = title.strip() if isinstance(title, str) else ""
    if not title:
        fields["title"] = "Title is required."
    elif len(title) > TITLE_MAX:
        fields["title"] = f"Title must be at most {TITLE_MAX} characters."

    # amount
    raw_amount = payload.get("amount")
    amount = None
    try:
        amount = float(raw_amount)
        if amount != amount or amount in (float("inf"), float("-inf")):
            raise ValueError
        if amount <= 0:
            fields["amount"] = "Amount must be greater than 0."
        else:
            amount = round(amount, 2)
    except (TypeError, ValueError):
        fields["amount"] = "Amount must be a number."

    # category
    category = payload.get("category")
    category = category.strip() if isinstance(category, str) else ""
    if not category:
        fields["category"] = "Category is required."
    elif category not in CATEGORIES:
        fields["category"] = "Unknown category."

    # date
    iso_date = None
    try:
        iso_date = _parse_date(payload.get("date"), "date")
    except ValidationError as exc:
        fields.update(exc.fields)

    # note (optional)
    note = payload.get("note")
    note = note.strip() if isinstance(note, str) else ""
    if len(note) > NOTE_MAX:
        fields["note"] = f"Note must be at most {NOTE_MAX} characters."
    note = note or None

    if fields:
        raise ValidationError("Please fix the highlighted fields.", fields)

    return {
        "title": title,
        "amount": amount,
        "category": category,
        "date": iso_date,
        "note": note,
    }


def parse_filters(args):
    """Validate query-string filters; return a normalized dict.

    Raises ValidationError on a bad/inverted date range.
    """
    category = (args.get("category") or "").strip()
    title = (args.get("title") or "").strip()
    date_from = (args.get("date_from") or "").strip()
    date_to = (args.get("date_to") or "").strip()

    fields = {}
    norm_from = norm_to = None

    if category and category not in CATEGORIES:
        fields["category"] = "Unknown category."

    if date_from:
        try:
            norm_from = _parse_date(date_from, "date_from")
        except ValidationError as exc:
            fields.update(exc.fields)
    if date_to:
        try:
            norm_to = _parse_date(date_to, "date_to")
        except ValidationError as exc:
            fields.update(exc.fields)

    if norm_from and norm_to and norm_from > norm_to:
        fields["date_from"] = "'From' date must be on or before 'To' date."

    if fields:
        raise ValidationError("Invalid filters.", fields)

    return {
        "category": category or None,
        "title": title or None,
        "date_from": norm_from,
        "date_to": norm_to,
    }


# --------------------------------------------------------------------------- #
# Routes
# --------------------------------------------------------------------------- #
@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/categories")
def categories():
    return jsonify(CATEGORIES)


@app.route("/api/expenses", methods=["GET"])
def list_expenses():
    filters = parse_filters(request.args)

    clauses = []
    params = []
    if filters["category"]:
        clauses.append("category = ?")
        params.append(filters["category"])
    if filters["title"]:
        clauses.append("LOWER(title) LIKE ?")
        params.append(f"%{filters['title'].lower()}%")
    if filters["date_from"]:
        clauses.append("date >= ?")
        params.append(filters["date_from"])
    if filters["date_to"]:
        clauses.append("date <= ?")
        params.append(filters["date_to"])

    sql = "SELECT * FROM expenses"
    if clauses:
        sql += " WHERE " + " AND ".join(clauses)
    sql += " ORDER BY date DESC, id DESC"

    with get_connection() as conn:
        rows = conn.execute(sql, params).fetchall()
    return jsonify([row_to_dict(r) for r in rows])


@app.route("/api/expenses/<int:expense_id>", methods=["GET"])
def get_expense(expense_id):
    with get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM expenses WHERE id = ?", (expense_id,)
        ).fetchone()
    if row is None:
        return jsonify({"error": "Expense not found."}), 404
    return jsonify(row_to_dict(row))


@app.route("/api/expenses", methods=["POST"])
def create_expense():
    data = validate_expense(request.get_json(silent=True))
    created_at = datetime.now().isoformat(timespec="seconds")
    with get_connection() as conn:
        cur = conn.execute(
            """INSERT INTO expenses (title, amount, category, date, note, created_at)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (
                data["title"],
                data["amount"],
                data["category"],
                data["date"],
                data["note"],
                created_at,
            ),
        )
        new_id = cur.lastrowid
        row = conn.execute("SELECT * FROM expenses WHERE id = ?", (new_id,)).fetchone()
    return jsonify(row_to_dict(row)), 201


@app.route("/api/expenses/<int:expense_id>", methods=["PUT"])
def update_expense(expense_id):
    data = validate_expense(request.get_json(silent=True))
    with get_connection() as conn:
        existing = conn.execute(
            "SELECT id FROM expenses WHERE id = ?", (expense_id,)
        ).fetchone()
        if existing is None:
            return jsonify({"error": "Expense not found."}), 404
        conn.execute(
            """UPDATE expenses
               SET title = ?, amount = ?, category = ?, date = ?, note = ?
               WHERE id = ?""",
            (
                data["title"],
                data["amount"],
                data["category"],
                data["date"],
                data["note"],
                expense_id,
            ),
        )
        row = conn.execute(
            "SELECT * FROM expenses WHERE id = ?", (expense_id,)
        ).fetchone()
    return jsonify(row_to_dict(row))


@app.route("/api/expenses/<int:expense_id>", methods=["DELETE"])
def delete_expense(expense_id):
    with get_connection() as conn:
        cur = conn.execute("DELETE FROM expenses WHERE id = ?", (expense_id,))
        if cur.rowcount == 0:
            return jsonify({"error": "Expense not found."}), 404
    return "", 204


@app.route("/api/summary")
def summary():
    """Total + per-category breakdown for a month (defaults to current month)."""
    month = (request.args.get("month") or "").strip()
    if not month:
        month = date.today().strftime("%Y-%m")
    else:
        try:
            datetime.strptime(month, "%Y-%m")
        except ValueError:
            raise ValidationError(
                "Invalid month.", {"month": "Use YYYY-MM format."}
            )

    like = f"{month}-%"
    with get_connection() as conn:
        rows = conn.execute(
            """SELECT category, COUNT(*) AS count, SUM(amount) AS total
               FROM expenses
               WHERE date LIKE ?
               GROUP BY category
               ORDER BY total DESC""",
            (like,),
        ).fetchall()

    breakdown = [
        {"category": r["category"], "count": r["count"], "total": round(r["total"], 2)}
        for r in rows
    ]
    total = round(sum(item["total"] for item in breakdown), 2)
    count = sum(item["count"] for item in breakdown)
    return jsonify(
        {"month": month, "total": total, "count": count, "breakdown": breakdown}
    )


# --------------------------------------------------------------------------- #
# Error handling
# --------------------------------------------------------------------------- #
@app.errorhandler(ValidationError)
def handle_validation_error(exc):
    return jsonify({"error": exc.message, "fields": exc.fields}), 400


@app.errorhandler(404)
def handle_404(_exc):
    return jsonify({"error": "Not found."}), 404


@app.errorhandler(500)
def handle_500(_exc):
    return jsonify({"error": "Internal server error."}), 500


if __name__ == "__main__":
    init_db()
    app.run(host="127.0.0.1", port=5000, debug=True)
