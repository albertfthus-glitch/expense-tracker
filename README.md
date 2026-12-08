# Ledger — Personal Expense Tracker

A local-first full-stack portfolio project for tracking income, expenses and monthly budgets. Built with Python, SQLite, React, JavaScript, HTML and CSS.

## Features
- Create, edit and delete income and expense transactions.
- Filter transactions and reports by month.
- Calculate total income, spending and net balance.
- Set a monthly spending limit and view spending by category.
- Store dollar values as integer cents to avoid floating-point rounding errors.
- Validate inputs on the server and use parameterized SQL queries.

## Architecture

React UI → Vite development proxy → Python JSON REST API → SQLite database.

The Python API uses only standard-library modules (`http.server`, `sqlite3`, `decimal`). The database is created automatically and ignored by Git. The app is designed for local development, not public deployment: it has no authentication, TLS or multi-user support.

## Getting started (Windows PowerShell)

Install Python 3.10+ and Node.js 22 LTS (or a compatible newer LTS) first. Open a terminal in the project root.

Terminal 1:
```powershell
python backend/app.py
```

Terminal 2 (in the project root):
```powershell
cd frontend
npm install
npm run dev
```

Open the local URL shown by Vite (usually http://127.0.0.1:5173). Keep both terminals running. To stop a server, press Ctrl+C. On macOS/Linux, use `python3` instead of `python` if needed.

## API endpoints

| Method | Path | Description |
| --- | --- | --- |
| GET | `/api/transactions?month=2026-12` | List transactions for a month |
| POST | `/api/transactions` | Create a transaction |
| PUT | `/api/transactions/{id}` | Update a transaction |
| DELETE | `/api/transactions/{id}` | Delete a transaction |
| GET | `/api/summary?month=2026-12` | Monthly totals and category breakdown |
| PUT | `/api/budget` | Set or replace monthly budget |

Example transaction request:
```json
{"kind":"expense","category":"Groceries","amount":"34.25","date":"2026-12-07","note":"Weekly groceries"}
```

## Tests

From the project root:
```powershell
python -m unittest discover -s tests -v
```

Tests exercise the actual HTTP API with a temporary database, including CRUD, validation, month filtering, budget updates and report totals. No real financial data is required.

## Portfolio notes

This is an AI-assisted starter project. Review and understand the code, run the application locally, add your own improvements and screenshots, and document which parts you implemented before presenting it as your work. A frontend production build can be checked with `npm run build` from `frontend`; production deployment is not included.
