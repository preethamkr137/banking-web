# Northstar Bank — Educational Banking Demo

Flask student project demonstrating customer registration and login without email OTP, generated demo account numbers, demo deposits and withdrawals, unique transaction references, and an administrator dashboard with customer and date-filtered transaction reports.

**Important:** This is only an educational simulation. It does not move real money and must not be used for real financial or customer data.

## Run on Windows PowerShell

1. Install Python 3.11 or newer.
2. Create a virtual environment: `py -m venv .venv`
3. Activate: ` .\\.venv\\Scripts\\Activate.ps1 `
4. Install: `python -m pip install -r requirements.txt`
5. Copy config: `Copy-Item .env.example .env`
6. Edit the local `.env` file. Set a long random `SECRET_KEY`, a unique `ADMIN_EMAIL`, and a strong `ADMIN_PASSWORD`.
7. Start: `python server.py`
8. Visit `http://127.0.0.1:5000`

The first administrator is created from `ADMIN_EMAIL` and `ADMIN_PASSWORD` when the database is initialized. Configure these before the first run. If an admin record already exists, changing the environment password does not overwrite its stored password hash.

SQLite is the default. The app attempts to add account/reference columns and backfill existing demo records at startup. Keep a backup of any database you want to preserve before upgrading. For MySQL, configure `DATABASE_URL` and verify the schema migration for your specific MySQL version before use.

## Features

- Customer registration/login with password hashing; email OTP removed.
- Automatically generated account numbers.
- Deposit/withdrawal demo transactions with unique reference numbers.
- Customer transaction history.
- Separate admin login and dashboard.
- Admin view of customer name, email, account number, balance, registration date, and transaction history.
- Date-range reports for daily, weekly, monthly, or custom periods.
- CSRF protection, rate limiting, and HttpOnly/SameSite session cookies.

Admin users can see customer profile and transaction information, but password hashes are not displayed. Keep the admin credentials private. Do not commit `.env`.

This project is not production-ready. A real financial service requires professional security engineering, identity verification, regulatory compliance, audit controls, database migrations, monitoring, backups, and independent review.
