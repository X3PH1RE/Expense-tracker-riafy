# Expense Tracker — Plan

A local-first expense tracker web app. This document captures the reasoning,
data model, API design, edge cases, and the build plan **before** implementation.

## 1. Goals & Requirements (from the brief)

Functional:
- Add an expense with: `title`, `amount`, `category` (food, transport, shopping,
  billing, etc.), `date`, and an optional `note`.
- List all expenses **sorted by date**, showing every field.
- Edit and delete any expense.
- Monthly summary for the **current month**: total spent + breakdown by category.
- Filter the list by: `category`, `date range` (from/to), and `title`
  (partial, case-insensitive text match).

Non-functional:
- Frontend: minimal stack — plain HTML, CSS, JS (no framework, no build step).
- Backend: a lightweight Python framework.
- DB: SQLite.
- Local only (no deployment); optimized to run with a single command.
- Code quality, sensible data model, basic hygiene, real edge-case handling.
- A README with exact run commands, stack choices/tradeoffs, done-vs-skipped,
  and known rough edges.

## 2. Stack Choice & Rationale

- **Backend: Flask.**
  - Why: smallest mental overhead for a CRUD JSON API, single dependency,
    ships its own dev server, trivially serves the static frontend too.
  - Alternatives considered:
    - *FastAPI*: great validation/auto-docs but pulls in `uvicorn`/`pydantic`
      and async machinery that this small app doesn't need.
    - *Bottle*: even smaller but less familiar/maintained ecosystem.
  - Verdict: Flask is the sweet spot of "lightweight" + "well understood".

- **DB access: stdlib `sqlite3` (no ORM).**
  - Why: the schema is one table; an ORM (SQLAlchemy) would be more code and a
    heavier dependency than the problem warrants. Raw parameterized SQL keeps it
    transparent and injection-safe.
  - Tradeoff: a bit more manual mapping, but the app stays dependency-light.

- **Frontend: vanilla HTML/CSS/JS**, served by Flask. Single page, `fetch`-based
  calls to the JSON API. No bundler, no npm.

## 3. Data Model

Single table `expenses`:

| column      | type    | constraints                              |
|-------------|---------|------------------------------------------|
| id          | INTEGER | PRIMARY KEY AUTOINCREMENT                 |
| title       | TEXT    | NOT NULL, non-empty after trim           |
| amount      | REAL    | NOT NULL, > 0, finite                     |
| category    | TEXT    | NOT NULL, from allowed set               |
| date        | TEXT    | NOT NULL, ISO `YYYY-MM-DD`               |
| note        | TEXT    | nullable                                  |
| created_at  | TEXT    | NOT NULL, ISO timestamp (server-set)     |

Decisions:
- **Date stored as ISO `YYYY-MM-DD` text.** SQLite has no native date type, and
  ISO strings sort lexicographically == chronologically, which makes sorting and
  range filtering simple and correct.
- **Amount stored as REAL.** Money-in-float has rounding pitfalls. For a local
  single-user tracker this is acceptable; values are rounded to 2 decimals on
  input. (Noted as a tradeoff; integer-cents would be the "correct" production
  choice — see README rough edges.)
- **Categories: fixed allowed set** with an `other` catch-all:
  `food, transport, shopping, billing, groceries, entertainment, health, other`.
  Server validates against this set so data stays clean for the breakdown.

## 4. API Design (JSON)

Base: same origin, prefix `/api`.

- `GET  /api/categories` → `["food", ...]` (drives the dropdowns).
- `GET  /api/expenses` → list, supports query params (all optional, combinable):
  - `category` (exact), `title` (partial, case-insensitive),
    `date_from`, `date_to` (inclusive ISO dates).
  - Always sorted by `date DESC, id DESC`.
- `POST /api/expenses` → create; body = expense fields; returns created row (201).
- `GET  /api/expenses/<id>` → single row (404 if missing).
- `PUT  /api/expenses/<id>` → update; returns updated row (404 if missing).
- `DELETE /api/expenses/<id>` → delete (404 if missing); returns 204.
- `GET  /api/summary?month=YYYY-MM` → total + per-category breakdown + count.
  Defaults to the **current month** when `month` is omitted.

Error contract: non-2xx returns `{"error": "<message>", "fields": {..}}` where
`fields` maps invalid field → reason. Frontend surfaces these inline.

## 5. Validation Rules (server-side, source of truth)

- `title`: required, trimmed, 1–200 chars.
- `amount`: required, parses to float, finite, `> 0`; rounded to 2 dp.
- `category`: required, must be in the allowed set.
- `date`: required, valid `YYYY-MM-DD` (real calendar date).
- `note`: optional, ≤ 1000 chars, trimmed; empty → stored as NULL.
- Filters: `date_from`/`date_to` if present must be valid dates. If
  `date_from > date_to`, treat as an invalid range → 400 with a clear message
  (rather than silently returning nothing).

Client-side mirrors these for UX, but the server never trusts the client.

## 6. Edge Cases to Handle

- **Empty states**: no expenses at all → friendly empty message; filters that
  match nothing → distinct "no results for these filters" message.
- **Invalid inputs**: missing/blank title, non-numeric or ≤0 amount, bad date,
  unknown category → 400 with per-field messages shown in the form.
- **Date ranges**: inverted from/to → explicit error; open-ended ranges
  (only `from` or only `to`) supported.
- **Summary with no spend**: returns total 0 and empty breakdown, UI shows it.
- **Delete**: confirmation prompt before destructive action.
- **404**: editing/deleting a non-existent id returns 404, UI refreshes list.
- **Concurrency / DB locked**: tiny single-user app; `sqlite3` default handling
  is sufficient. Connection-per-request to avoid threading issues.

## 7. Project Structure

```
riafy/
  app.py              # Flask app: routes, validation, JSON API, serves index
  db.py               # connection helper + schema init (idempotent)
  requirements.txt    # Flask pin
  README.md           # run instructions, tradeoffs, done vs skipped
  plan.md             # this file
  .gitignore          # ignore db file, venv, caches
  templates/
    index.html        # single page UI
  static/
    styles.css        # styling
    app.js            # fetch-based logic, rendering, filters, forms
  expenses.db         # created at runtime (gitignored)
```

## 8. Build Steps

1. `db.py`: schema init (idempotent `CREATE TABLE IF NOT EXISTS`), row→dict helper.
2. `app.py`: app factory, category constant, validation helpers, all routes,
   error handlers, serve `index.html`.
3. `templates/index.html`: form (add/edit), filter bar, summary panel, list table.
4. `static/styles.css`: clean, responsive, modern styling.
5. `static/app.js`: API client, render list/summary, add/edit/delete, filters,
   client validation, empty/error states.
6. `requirements.txt`, `.gitignore`.
7. `README.md`.
8. Run locally, smoke-test every endpoint and the full UI flow end to end.

## 9. Done vs Skipped (intent — finalized in README)

Done: full CRUD, sorting, filtering, current-month summary, validation, edge
cases, responsive UI, single-command run.

Skipped (deliberately, local single-user scope): auth/multi-user, pagination,
CSV export/import, integer-cents money, automated test suite, deployment config.
Reasons captured in the README.
