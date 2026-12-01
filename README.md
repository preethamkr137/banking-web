# Northstar Bank — Banking Web Demo

A Flask educational project demonstrating registration, email OTP verification, password hashing, sign-in, dashboard, demo deposits/withdrawals and transaction history.

IMPORTANT: This is a student learning project, not a real bank. It does not move real money or meet production financial-service requirements. Use fictional data only.

## Run on Windows PowerShell
1. Install Python 3.11 or newer.
2. Create a virtual environment: py -m venv .venv
3. Activate: .\.venv\Scripts\Activate.ps1
4. Install: python -m pip install -r requirements.txt
5. Copy config: Copy-Item .env.example .env
6. Set a long random SECRET_KEY in .env.
7. Configure MAIL_HOST, MAIL_PORT, MAIL_USERNAME, MAIL_PASSWORD and MAIL_FROM for OTP delivery. Never commit .env.
8. Start: python server.py
9. Visit http://127.0.0.1:5000

SQLite is the default. For MySQL, create a local database and set DATABASE_URL=mysql+pymysql://bank_user:password@localhost/banking_db?charset=utf8mb4.

## Security scope
Includes CSRF-protected forms, password hashing, rate limits, expiring OTPs and HttpOnly/SameSite cookies. Before deployment, configure HTTPS, COOKIE_SECURE=true, strong secrets, database migrations, tests, monitoring, backups, recovery flows and an independent security review. Not suitable for real funds or real financial data.