# Expense Tracker

A small, local-first expense tracker. Add, edit, delete, list, filter, and get a
current-month summary of your spending. Vanilla HTML/CSS/JS frontend, a tiny
Flask JSON API, and SQLite for storage. No build step, no deployment.

![stack](https://img.shields.io/badge/backend-Flask-blue) ![db](https://img.shields.io/badge/db-SQLite-green) ![frontend](https://img.shields.io/badge/frontend-vanilla%20JS-yellow)

---

## Features

- **Add expenses** with title, amount, category, date, and an optional note.
- **List** all expenses sorted by date (newest first), showing every field.
- **Edit** and **delete** any expense (delete asks for confirmation).
- **Monthly summary** for the current month: total spent + per-category breakdown.
- **Filter** by category, date range (from/to), and title (partial, case-insensitive).
- **Validation & edge cases**: empty states, invalid inputs, and inverted date
  ranges are all handled with clear messages.

---

## Stack

| Layer    | Choice                         | Why |
|----------|--------------------------------|-----|
| Backend  | **Flask 3** (Python)           | Smallest viable framework for a CRUD JSON API; ships its own dev server and serves the static frontend too. |
| DB       | **SQLite** via stdlib `sqlite3`| One table; raw parameterized SQL is transparent and injection-safe. No ORM needed. |
| Frontend | **HTML + CSS + vanilla JS**    | No framework, no bundler, no npm. `fetch` talks to the API. |

---

## Requirements

- **Python 3.10+** (developed and tested on 3.12).
- That's it. The only third-party dependency is Flask.

---

## How to run (exact commands)

From the project root (`riafy/`).

### Windows (PowerShell)

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python app.py
```

If activation is blocked by execution policy, either run this once for the
session: `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass`, or skip
activation and call the venv Python directly:
`.\.venv\Scripts\python.exe app.py`.

### macOS / Linux

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python app.py
```

Then open **http://127.0.0.1:5000** in your browser.

The SQLite database (`expenses.db`) is created automatically on first run in the
project root. Delete that file to reset all data.

---

## Seed sample data (optional)

Want the app pre-filled with realistic faux expenses before you start? Run the
optional `seed.py` script **before** launching the server. It creates the
database (if needed) and inserts sample expenses spread across the current and
previous month, so the summary and date-range filters have data to show.

With the virtual environment active (see above):

```bash
python seed.py            # add sample expenses (keeps any existing rows)
python seed.py --reset    # wipe the table first, then add the sample expenses
```

Then start the app as usual:

```bash
python app.py
```

On Windows without activating the venv, use `.\.venv\Scripts\python.exe seed.py`.
Re-running without `--reset` appends another copy of the samples; use `--reset`
for a clean, known dataset.

---

## Project structure

```
riafy/
  app.py              # Flask app: routes, validation, JSON API, serves the page
  db.py               # SQLite connection helper + idempotent schema init
  seed.py             # optional: inject faux sample data before running
  requirements.txt    # Flask
  plan.md             # design reasoning written before implementation
  README.md           # this file
  .gitignore
  templates/
    index.html        # single-page UI
  static/
    styles.css        # styling
    app.js            # API client, rendering, filters, forms
  expenses.db         # created at runtime (gitignored)
```

---

## Data model

Single table `expenses`:

| column     | type    | notes                                   |
|------------|---------|-----------------------------------------|
| id         | INTEGER | primary key, autoincrement              |
| title      | TEXT    | required, 1–200 chars                    |
| amount     | REAL    | required, > 0, rounded to 2 decimals     |
| category   | TEXT    | required, from a fixed allowed set       |
| date       | TEXT    | required, ISO `YYYY-MM-DD`               |
| note       | TEXT    | optional, ≤ 1000 chars                    |
| created_at | TEXT    | server-set ISO timestamp                 |

Allowed categories: `food, transport, shopping, billing, groceries,
entertainment, health, other`.

Dates are stored as ISO `YYYY-MM-DD` text — they sort lexicographically the same
as chronologically, which keeps sorting and range filtering simple and correct.

---

## API reference

| Method | Path                       | Description |
|--------|----------------------------|-------------|
| GET    | `/api/categories`          | List of allowed categories. |
| GET    | `/api/expenses`            | List expenses; optional filters (below). Sorted by date desc. |
| POST   | `/api/expenses`            | Create an expense. |
| GET    | `/api/expenses/<id>`       | Get one expense. |
| PUT    | `/api/expenses/<id>`       | Update an expense. |
| DELETE | `/api/expenses/<id>`       | Delete an expense. |
| GET    | `/api/summary?month=YYYY-MM` | Total + per-category breakdown (defaults to current month). |

**List filters** (all optional, combinable): `category`, `title` (partial,
case-insensitive), `date_from`, `date_to` (inclusive ISO dates).

**Errors** return a non-2xx status with `{"error": "...", "fields": {field: reason}}`.
The UI surfaces field errors inline.

Example create:

```bash
curl -X POST http://127.0.0.1:5000/api/expenses \
  -H "Content-Type: application/json" \
  -d '{"title":"Lunch","amount":12.5,"category":"food","date":"2026-06-10","note":"cafe"}'
```

---

## Edge cases handled

- **Empty states**: no expenses at all vs. filters matching nothing show
  different, friendly messages.
- **Invalid input**: blank title, non-numeric/≤0 amount, unknown category, and
  invalid dates each return a per-field error (validated on both client and server;
  the server is the source of truth).
- **Inverted date range** (`from` after `to`) returns a clear `400` instead of
  silently showing nothing. Open-ended ranges (only `from` or only `to`) work.
- **Summary with no spending** returns total 0 and an empty breakdown.
- **Editing/deleting a missing id** returns `404`.
- **XSS**: user text is HTML-escaped before being rendered into the table.

---

## Done vs. skipped (and why)

**Done**
- Full CRUD, date-sorted list, all three filters, current-month summary with
  category breakdown, client + server validation, edge-case handling, a
  responsive single-page UI, and a one-command local run.

**Skipped — deliberately, given the "local, single-user, no deployment" scope**
- **Authentication / multi-user** — single local user; auth would be pure overhead.
- **Pagination** — a personal tracker's row count stays small; sorting all rows
  is fine. Would add `LIMIT/OFFSET` if datasets grew.
- **Integer-cents money** — amounts are stored as `REAL`. Floats can introduce
  tiny rounding errors at scale; the correct production choice is integer cents.
  Acceptable here and called out below.
- **Automated test suite** — verified manually end-to-end (CRUD, filters,
  summary, and all error cases). A `pytest` suite would be the next addition for
  a longer-lived project.
- **CSV export/import**, charts, recurring expenses, multi-currency — out of scope.
- **Production server / deployment** — the brief is local-only, so it runs on
  Flask's dev server.

---

## Known rough edges

- **Float money**: `amount` is a float rounded to 2 dp. Fine for personal use;
  not what you'd ship for accounting.
- **Flask dev server / debug mode**: `app.py` runs with `debug=True` for a nice
  local experience (auto-reload, error pages). The auto-reloader starts a child
  process; that's expected. Don't expose this server to a network.
- **Currency display** is formatted as INR (`₹`, `en-IN` locale) in the UI via
  `Intl.NumberFormat`. The stored value is just a number; change the formatter in
  `static/app.js` if you want a different currency.
- **No migrations**: the schema is created if missing but not versioned. Changing
  columns later means editing the DB or deleting `expenses.db`.
- **Timezone**: `date` is whatever you enter; `created_at` uses the server's local
  time. The summary's "current month" is based on the server's clock.
