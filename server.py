import os
import secrets
from datetime import datetime, timedelta, timezone, date
from decimal import Decimal, InvalidOperation

from dotenv import load_dotenv
from flask import Flask, flash, redirect, render_template, request, session, url_for
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from flask_sqlalchemy import SQLAlchemy
from flask_wtf.csrf import CSRFProtect
from sqlalchemy import inspect, select, func, text
from werkzeug.security import check_password_hash, generate_password_hash

load_dotenv()
app = Flask(__name__)
app.config.update(
    SECRET_KEY=os.getenv("SECRET_KEY", "development-only-change-me"),
    SQLALCHEMY_DATABASE_URI=os.getenv("DATABASE_URL", "sqlite:///banking.db"),
    SQLALCHEMY_TRACK_MODIFICATIONS=False,
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=os.getenv("COOKIE_SECURE", "false").lower() == "true",
    PERMANENT_SESSION_LIFETIME=timedelta(minutes=30),
)
db = SQLAlchemy(app)
CSRFProtect(app)
limiter = Limiter(get_remote_address, app=app, default_limits=["200 per day", "50 per hour"])


def utcnow():
    return datetime.now(timezone.utc)


def new_account_number():
    return "NS" + "".join(str(secrets.randbelow(10)) for _ in range(12))


def new_reference_number():
    return "TXN" + utcnow().strftime("%Y%m%d%H%M%S") + secrets.token_hex(3).upper()


class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(255), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    is_verified = db.Column(db.Boolean, default=True, nullable=False)
    account_number = db.Column(db.String(20), unique=True, nullable=True, index=True)
    balance = db.Column(db.Numeric(12, 2), default=Decimal("0.00"), nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow)


class Admin(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(255), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow)


class Transaction(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False, index=True)
    reference_number = db.Column(db.String(40), unique=True, nullable=True, index=True)
    transaction_type = db.Column(db.String(20), nullable=False)
    amount = db.Column(db.Numeric(12, 2), nullable=False)
    balance_after = db.Column(db.Numeric(12, 2), nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow, index=True)
    user = db.relationship("User", backref=db.backref("transactions", lazy=True))


def setup_database():
    db.create_all()
    inspector = inspect(db.engine)
    user_columns = {c["name"] for c in inspector.get_columns("user")}
    txn_columns = {c["name"] for c in inspector.get_columns("transaction")}
    with db.engine.begin() as conn:
        if "account_number" not in user_columns:
            conn.execute(text("ALTER TABLE user ADD COLUMN account_number VARCHAR(20)"))
        if "reference_number" not in txn_columns:
            conn.execute(text("ALTER TABLE `transaction` ADD COLUMN reference_number VARCHAR(40)"))
        # Backfill older demo records before adding unique indexes.
        old_users = conn.execute(text("SELECT id FROM user WHERE account_number IS NULL OR account_number = ''")).fetchall()
        for row in old_users:
            conn.execute(text("UPDATE user SET account_number = :number WHERE id = :id"),
                         {"number": new_account_number(), "id": row[0]})
        old_txns = conn.execute(text("SELECT id FROM `transaction` WHERE reference_number IS NULL OR reference_number = ''")).fetchall()
        for row in old_txns:
            conn.execute(text("UPDATE `transaction` SET reference_number = :ref WHERE id = :id"),
                         {"ref": new_reference_number(), "id": row[0]})
        conn.execute(text("CREATE UNIQUE INDEX IF NOT EXISTS ux_user_account_number ON user(account_number)"))
        conn.execute(text("CREATE UNIQUE INDEX IF NOT EXISTS ux_transaction_reference_number ON `transaction`(reference_number)"))
    admin_email = os.getenv("ADMIN_EMAIL", "").strip().lower()
    admin_password = os.getenv("ADMIN_PASSWORD", "")
    if admin_email and admin_password:
        admin = Admin.query.filter_by(email=admin_email).first()
        if not admin:
            db.session.add(Admin(email=admin_email, password_hash=generate_password_hash(admin_password)))
            db.session.commit()


def current_user():
    return db.session.get(User, session.get("user_id")) if session.get("user_id") else None


def current_admin():
    return db.session.get(Admin, session.get("admin_id")) if session.get("admin_id") else None


@app.context_processor
def inject_accounts():
    return {"logged_in_user": current_user(), "logged_in_admin": current_admin()}


@app.get("/")
def home():
    if current_admin():
        return redirect(url_for("admin_dashboard"))
    return redirect(url_for("dashboard")) if current_user() else render_template("index.html")


@app.route("/register", methods=["GET", "POST"])
@limiter.limit("5 per hour", methods=["POST"])
def register():
    if request.method == "POST":
        name = request.form.get("full_name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        if not name or len(name) > 100 or not email or len(email) > 255:
            flash("Enter a valid name and email.", "error")
        elif len(password) < 10:
            flash("Password must contain at least 10 characters.", "error")
        elif User.query.filter_by(email=email).first():
            flash("An account with this email already exists.", "error")
        else:
            account_number = new_account_number()
            while User.query.filter_by(account_number=account_number).first():
                account_number = new_account_number()
            user = User(full_name=name, email=email, password_hash=generate_password_hash(password),
                        account_number=account_number)
            db.session.add(user)
            db.session.commit()
            session.clear()
            session["user_id"] = user.id
            session.permanent = True
            flash("Account created successfully. Your account number is shown on your dashboard.", "success")
            return redirect(url_for("dashboard"))
    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
@limiter.limit("5 per minute", methods=["POST"])
def login():
    if request.method == "POST":
        user = User.query.filter_by(email=request.form.get("email", "").strip().lower()).first()
        password = request.form.get("password", "")
        if not user or not check_password_hash(user.password_hash, password):
            flash("Email or password is incorrect.", "error")
        else:
            session.clear()
            session["user_id"] = user.id
            session.permanent = True
            return redirect(url_for("dashboard"))
    return render_template("login.html")


@app.get("/dashboard")
def dashboard():
    user = current_user()
    if not user:
        return redirect(url_for("login"))
    txns = Transaction.query.filter_by(user_id=user.id).order_by(Transaction.created_at.desc()).limit(20).all()
    return render_template("dashboard.html", user=user, transactions=txns)


def transact(kind):
    user = current_user()
    if not user:
        return redirect(url_for("login"))
    try:
        amount = Decimal(request.form.get("amount", "").strip()).quantize(Decimal("0.01"))
    except (InvalidOperation, AttributeError):
        flash("Enter a valid amount.", "error")
        return redirect(url_for("dashboard"))
    if not amount.is_finite() or amount <= 0 or amount > Decimal("1000000.00"):
        flash("Amount must be positive and at most ₹10,00,000.", "error")
        return redirect(url_for("dashboard"))
    try:
        account = db.session.execute(select(User).where(User.id == user.id).with_for_update()).scalar_one()
        if kind == "withdrawal" and account.balance < amount:
            db.session.rollback()
            flash("Insufficient demo balance.", "error")
            return redirect(url_for("dashboard"))
        account.balance = account.balance + amount if kind == "deposit" else account.balance - amount
        reference = new_reference_number()
        db.session.add(Transaction(user_id=account.id, reference_number=reference, transaction_type=kind,
                                    amount=amount, balance_after=account.balance))
        db.session.commit()
        flash(f"{kind.title()} recorded. Reference number: {reference}", "success")
    except Exception:
        db.session.rollback()
        app.logger.exception("Transaction failed")
        flash("Transaction failed. Try again.", "error")
    return redirect(url_for("dashboard"))


@app.post("/deposit")
def deposit():
    return transact("deposit")


@app.post("/withdraw")
def withdraw():
    return transact("withdrawal")


@app.route("/admin/login", methods=["GET", "POST"])
@limiter.limit("5 per minute", methods=["POST"])
def admin_login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        admin = Admin.query.filter_by(email=email).first()
        if not admin or not check_password_hash(admin.password_hash, password):
            flash("Admin email or password is incorrect.", "error")
        else:
            session.clear()
            session["admin_id"] = admin.id
            session.permanent = True
            return redirect(url_for("admin_dashboard"))
    return render_template("admin_login.html")


@app.get("/admin")
def admin_dashboard():
    admin = current_admin()
    if not admin:
        return redirect(url_for("admin_login"))
    today = date.today()
    start_text = request.args.get("start", today.isoformat())
    end_text = request.args.get("end", today.isoformat())
    try:
        start_day = date.fromisoformat(start_text)
        end_day = date.fromisoformat(end_text)
        if end_day < start_day or (end_day - start_day).days > 366:
            raise ValueError
    except ValueError:
        start_day = end_day = today
        start_text = end_text = today.isoformat()
        flash("Invalid date range. Showing today's report.", "error")
    start_dt = datetime.combine(start_day, datetime.min.time()).replace(tzinfo=timezone.utc)
    end_dt = datetime.combine(end_day + timedelta(days=1), datetime.min.time()).replace(tzinfo=timezone.utc)

    customers = User.query.order_by(User.created_at.desc()).all()
    query = Transaction.query.join(User).filter(Transaction.created_at >= start_dt, Transaction.created_at < end_dt)
    transactions = query.order_by(Transaction.created_at.desc()).limit(500).all()
    total_customers = User.query.count()
    total_deposits = db.session.query(func.coalesce(func.sum(Transaction.amount), 0)).filter(
        Transaction.transaction_type == "deposit").scalar()
    total_withdrawals = db.session.query(func.coalesce(func.sum(Transaction.amount), 0)).filter(
        Transaction.transaction_type == "withdrawal").scalar()
    range_deposits = sum((t.amount for t in transactions if t.transaction_type == "deposit"), Decimal("0.00"))
    range_withdrawals = sum((t.amount for t in transactions if t.transaction_type == "withdrawal"), Decimal("0.00"))
    return render_template("admin.html", admin=admin, customers=customers, transactions=transactions,
                           total_customers=total_customers, total_deposits=total_deposits,
                           total_withdrawals=total_withdrawals, range_deposits=range_deposits,
                           range_withdrawals=range_withdrawals, start_text=start_text, end_text=end_text,
                           range_count=len(transactions))


@app.post("/admin/logout")
def admin_logout():
    session.clear()
    flash("Admin signed out.", "success")
    return redirect(url_for("admin_login"))


@app.post("/logout")
def logout():
    session.clear()
    flash("Signed out.", "success")
    return redirect(url_for("home"))


@app.errorhandler(429)
def too_many(_):
    return render_template("error.html", message="Too many requests. Wait and try again."), 429


@app.errorhandler(404)
def missing(_):
    return render_template("error.html", message="The requested page was not found."), 404


with app.app_context():
    setup_database()

if __name__ == "__main__":
    app.run(debug=os.getenv("FLASK_DEBUG", "false").lower() == "true")
