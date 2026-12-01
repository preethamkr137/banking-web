import hashlib, os, secrets, smtplib
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from email.message import EmailMessage
from dotenv import load_dotenv
from flask import Flask, flash, redirect, render_template, request, session, url_for
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from flask_sqlalchemy import SQLAlchemy
from flask_wtf.csrf import CSRFProtect
from sqlalchemy import select
from werkzeug.security import check_password_hash, generate_password_hash

load_dotenv()
app = Flask(__name__)
app.config.update(SECRET_KEY=os.getenv("SECRET_KEY", "development-only-change-me"), SQLALCHEMY_DATABASE_URI=os.getenv("DATABASE_URL", "sqlite:///banking.db"), SQLALCHEMY_TRACK_MODIFICATIONS=False, SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax", SESSION_COOKIE_SECURE=os.getenv("COOKIE_SECURE", "false").lower()=="true", PERMANENT_SESSION_LIFETIME=timedelta(minutes=30))
db = SQLAlchemy(app)
CSRFProtect(app)
limiter = Limiter(get_remote_address, app=app, default_limits=["200 per day","50 per hour"])

class User(db.Model):
    id=db.Column(db.Integer,primary_key=True); full_name=db.Column(db.String(100),nullable=False); email=db.Column(db.String(255),unique=True,nullable=False,index=True); password_hash=db.Column(db.String(255),nullable=False); is_verified=db.Column(db.Boolean,default=False,nullable=False); otp_hash=db.Column(db.String(64)); otp_expires_at=db.Column(db.DateTime(timezone=True)); balance=db.Column(db.Numeric(12,2),default=Decimal("0.00"),nullable=False); created_at=db.Column(db.DateTime(timezone=True),default=lambda:datetime.now(timezone.utc))
class Transaction(db.Model):
    id=db.Column(db.Integer,primary_key=True); user_id=db.Column(db.Integer,db.ForeignKey("user.id"),nullable=False,index=True); transaction_type=db.Column(db.String(20),nullable=False); amount=db.Column(db.Numeric(12,2),nullable=False); balance_after=db.Column(db.Numeric(12,2),nullable=False); created_at=db.Column(db.DateTime(timezone=True),default=lambda:datetime.now(timezone.utc))
def hash_otp(code): return hashlib.sha256(code.encode()).hexdigest()
def send_otp_email(recipient,code):
    host,user,password=os.getenv("MAIL_HOST"),os.getenv("MAIL_USERNAME"),os.getenv("MAIL_PASSWORD"); sender=os.getenv("MAIL_FROM") or user
    if not all((host,user,password,sender)): app.logger.warning("SMTP settings missing"); return False
    msg=EmailMessage(); msg["Subject"]="Northstar Bank verification code"; msg["From"]=sender; msg["To"]=recipient; msg.set_content(f"Your verification code is {code}. It expires in 10 minutes.")
    try:
        with smtplib.SMTP(host,int(os.getenv("MAIL_PORT","587")),timeout=15) as smtp: smtp.starttls(); smtp.login(user,password); smtp.send_message(msg)
        return True
    except (OSError,smtplib.SMTPException,ValueError): app.logger.exception("OTP email failed"); return False
def current_user(): return db.session.get(User,session.get("user_id")) if session.get("user_id") else None
@app.context_processor
def inject_user(): return {"logged_in_user":current_user()}
@app.get("/")
def home(): return redirect(url_for("dashboard")) if current_user() else render_template("index.html")
@app.route("/register",methods=["GET","POST"])
@limiter.limit("5 per hour",methods=["POST"])
def register():
    if request.method=="POST":
        name=request.form.get("full_name","").strip(); email=request.form.get("email","").strip().lower(); password=request.form.get("password","")
        if not name or len(name)>100 or not email or len(email)>255: flash("Enter a valid name and email.","error")
        elif len(password)<10: flash("Password must contain at least 10 characters.","error")
        elif User.query.filter_by(email=email).first(): flash("An account with this email already exists.","error")
        else:
            code=f"{secrets.randbelow(1000000):06d}"; user=User(full_name=name,email=email,password_hash=generate_password_hash(password),otp_hash=hash_otp(code),otp_expires_at=datetime.now(timezone.utc)+timedelta(minutes=10)); db.session.add(user); db.session.commit(); session["pending_user_id"]=user.id
            flash("Verification code sent." if send_otp_email(email,code) else "SMTP is not configured. Set email settings in .env before registering.","success" if os.getenv("MAIL_USERNAME") else "error"); return redirect(url_for("verify_email"))
    return render_template("register.html")
@app.route("/verify-email",methods=["GET","POST"])
@limiter.limit("10 per hour",methods=["POST"])
def verify_email():
    user=db.session.get(User,session.get("pending_user_id"))
    if not user: flash("Create an account first.","error"); return redirect(url_for("register"))
    if request.method=="POST":
        code=request.form.get("otp","").strip(); expires=user.otp_expires_at
        if expires and expires.tzinfo is None: expires=expires.replace(tzinfo=timezone.utc)
        if user.otp_hash and secrets.compare_digest(user.otp_hash,hash_otp(code)) and expires and datetime.now(timezone.utc)<expires:
            user.is_verified=True; user.otp_hash=None; user.otp_expires_at=None; db.session.commit(); session.pop("pending_user_id",None); flash("Email verified. Please sign in.","success"); return redirect(url_for("login"))
        flash("Invalid or expired code. Register again to request a new code.","error")
    return render_template("verify.html",email=user.email)
@app.route("/login",methods=["GET","POST"])
@limiter.limit("5 per minute",methods=["POST"])
def login():
    if request.method=="POST":
        user=User.query.filter_by(email=request.form.get("email","").strip().lower()).first(); password=request.form.get("password","")
        if not user or not check_password_hash(user.password_hash,password): flash("Email or password is incorrect.","error")
        elif not user.is_verified: session["pending_user_id"]=user.id; flash("Verify your email first.","error"); return redirect(url_for("verify_email"))
        else: session.clear(); session["user_id"]=user.id; session.permanent=True; return redirect(url_for("dashboard"))
    return render_template("login.html")
@app.get("/dashboard")
def dashboard():
    user=current_user()
    if not user: return redirect(url_for("login"))
    txns=Transaction.query.filter_by(user_id=user.id).order_by(Transaction.created_at.desc()).limit(10).all()
    return render_template("dashboard.html",user=user,transactions=txns)
def transact(kind):
    user=current_user()
    if not user: return redirect(url_for("login"))
    try: amount=Decimal(request.form.get("amount","").strip()).quantize(Decimal("0.01"))
    except (InvalidOperation,AttributeError): flash("Enter a valid amount.","error"); return redirect(url_for("dashboard"))
    if not amount.is_finite() or amount<=0 or amount>Decimal("1000000.00"): flash("Amount must be positive and at most ₹10,00,000.","error"); return redirect(url_for("dashboard"))
    try:
        account=db.session.execute(select(User).where(User.id==user.id).with_for_update()).scalar_one()
        if kind=="withdrawal" and account.balance<amount: db.session.rollback(); flash("Insufficient demo balance.","error"); return redirect(url_for("dashboard"))
        account.balance=account.balance+amount if kind=="deposit" else account.balance-amount
        db.session.add(Transaction(user_id=account.id,transaction_type=kind,amount=amount,balance_after=account.balance)); db.session.commit(); flash(f"{kind.title()} recorded successfully.","success")
    except Exception: db.session.rollback(); app.logger.exception("Transaction failed"); flash("Transaction failed. Try again.","error")
    return redirect(url_for("dashboard"))
@app.post("/deposit")
def deposit(): return transact("deposit")
@app.post("/withdraw")
def withdraw(): return transact("withdrawal")
@app.post("/logout")
def logout(): session.clear(); flash("Signed out.","success"); return redirect(url_for("home"))
@app.errorhandler(429)
def too_many(_): return render_template("error.html",message="Too many requests. Wait and try again."),429
@app.errorhandler(404)
def missing(_): return render_template("error.html",message="The requested page was not found."),404
with app.app_context(): db.create_all()
if __name__=="__main__": app.run(debug=os.getenv("FLASK_DEBUG","false").lower()=="true")
