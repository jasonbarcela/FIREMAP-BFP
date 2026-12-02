"""Sign in, sign out, forgotten password and password reset."""
import hashlib
import math
import re
import secrets
import time

from flask import current_app, flash, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from ..db import execute, query
from ..security import current_user

MAX_FAILS, LOCK_SECONDS, RESET_MINUTES = 5, 300, 30
FAILS = {}  # "ip|username" -> [failed_count, locked_until]
_DUMMY_HASH = generate_password_hash(secrets.token_hex(8), method="pbkdf2:sha256")  # equalises timing for unknown users


def validate_password(pw, username=""):
    """Return an error message, or None when the password is acceptable."""
    if len(pw) < 8:
        return "Use at least 8 characters."
    if not (re.search(r"[A-Z]", pw) and re.search(r"[a-z]", pw) and re.search(r"\d", pw)):
        return "Include an uppercase letter, a lowercase letter and a number."
    if username and pw.lower() == username.lower():
        return "Your password can't be the same as your username."
    return None


def make_reset_token(user_id):
    token = secrets.token_urlsafe(24)
    execute("DELETE FROM reset_tokens WHERE user_id=?", (user_id,))
    execute("INSERT INTO reset_tokens(token_hash,user_id,expires) VALUES(?,?,?)",
            (hashlib.sha256(token.encode()).hexdigest(), user_id, time.time() + RESET_MINUTES * 60))
    return token


def _token_row(token):
    row = query("SELECT * FROM reset_tokens WHERE token_hash=?", (hashlib.sha256(token.encode()).hexdigest(),), one=True)
    return row if row and not row["used"] and row["expires"] > time.time() else None


def _safe_next(nxt):
    return nxt if nxt.startswith("/") and not nxt.startswith("//") else url_for("dashboard")


def register(app):
    @app.route("/")
    def index():
        return redirect(url_for("dashboard" if current_user() else "login"))

    @app.route("/login", methods=["GET", "POST"])
    def login():
        if request.method == "GET" and current_user():
            return redirect(url_for("dashboard"))
        if request.method == "POST":
            username = request.form.get("username", "").strip()
            password = request.form.get("password", "")
            key = f"{request.remote_addr}|{username.lower()}"
            failed, locked_until = FAILS.get(key, [0, 0])
            if not username or not password:
                flash("Enter your username and password.", "error")
            elif locked_until > time.time():
                flash(f"Too many failed attempts. Try again in {math.ceil((locked_until - time.time()) / 60)} minute(s).", "error")
            else:
                acct = query("SELECT * FROM accounts WHERE username=?", (username.lower(),), one=True)
                good = check_password_hash(acct["password_hash"] if acct else _DUMMY_HASH, password)  # always hash-check
                user = query("SELECT * FROM users WHERE id=?", (acct["user_id"],), one=True) if acct else None
                if acct and good and user and user["status"] == "Active":
                    FAILS.pop(key, None)
                    session.clear()
                    session.permanent = True
                    session["uid"] = user["id"]
                    current_app.logger.info("Login OK: %s", username.lower())
                    return redirect(_safe_next(request.args.get("next", "")))
                failed += 1
                FAILS[key] = [0, time.time() + LOCK_SECONDS] if failed >= MAX_FAILS else [failed, 0]
                current_app.logger.warning("Login failed: %s from %s", username.lower()[:40], request.remote_addr)
                flash("Invalid username or password.", "error")
        return render_template("login.html")

    @app.route("/forgot", methods=["GET", "POST"])
    def forgot():
        link = None
        if request.method == "POST":
            ident = request.form.get("identifier", "").strip().lower()
            row = query("""SELECT u.id FROM users u LEFT JOIN accounts a ON a.user_id = u.id
                           WHERE u.status='Active' AND (a.username=? OR lower(u.email)=?)""", (ident, ident), one=True) if ident else None
            if row and current_app.config["DEMO_MODE"]:
                link = url_for("reset_password", token=make_reset_token(row["id"]))
            return render_template("forgot.html", sent=True, link=link, demo=current_app.config["DEMO_MODE"])
        return render_template("forgot.html", sent=False, link=None, demo=current_app.config["DEMO_MODE"])

    @app.route("/reset/<token>", methods=["GET", "POST"])
    def reset_password(token):
        row = _token_row(token)
        if not row:
            return render_template("reset.html", valid=False, error=None), 410
        error = None
        if request.method == "POST":
            pw, again = request.form.get("password", ""), request.form.get("confirm", "")
            user = query("SELECT * FROM users WHERE id=?", (row["user_id"],), one=True)
            acct = query("SELECT * FROM accounts WHERE user_id=?", (row["user_id"],), one=True)
            username = acct["username"] if acct else user["email"].split("@")[0]
            error = validate_password(pw, username) or (None if pw == again else "The two passwords don't match.")
            if not error:
                if acct:
                    execute("UPDATE accounts SET password_hash=? WHERE user_id=?", (generate_password_hash(pw, method="pbkdf2:sha256"), user["id"]))
                else:
                    execute("INSERT INTO accounts(username,user_id,password_hash) VALUES(?,?,?)",
                            (username, user["id"], generate_password_hash(pw, method="pbkdf2:sha256")))
                execute("UPDATE reset_tokens SET used=1 WHERE token_hash=?", (row["token_hash"],))
                for k in [k for k in FAILS if k.endswith("|" + username.lower())]:
                    FAILS.pop(k)
                flash(f"Password updated. Sign in as {username}.", "success")
                return redirect(url_for("login"))
        return render_template("reset.html", valid=True, error=error)

    @app.route("/logout", methods=["GET", "POST"])
    def logout():
        if request.method == "GET":
            return redirect(url_for("dashboard" if current_user() else "login"))
        session.clear()
        return redirect(url_for("login"))
