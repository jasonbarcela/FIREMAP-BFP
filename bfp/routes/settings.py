"""Profile, password change, user roles and administration."""
import re

from flask import flash, redirect, render_template, request, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from .. import constants as C
from .. import services as S
from ..db import execute, query
from ..security import current_user, login_required, permission_required
from .auth import validate_password

EMAIL_RE = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")


def valid_phone(v):
    return bool(re.fullmatch(r"(\+63|0)9\d{9}", re.sub(r"[\s-]", "", v)))


def register(app):
    @app.route("/settings", methods=["GET", "POST"])
    @login_required
    def settings():
        me = current_user()
        p = {"full_name": me["name"], "position": me["title"], "station": me["station"], "email": me["email"], "phone": me["phone"]}
        errors = {}
        if request.method == "POST":
            p = {k: request.form.get(k, "").strip()[:120] for k in p}
            for k, label in (("full_name", "Full name"), ("position", "Rank/Position"), ("station", "Station")):
                if not p[k]:
                    errors[k] = f"{label} is required."
            if not EMAIL_RE.fullmatch(p["email"]):
                errors["email"] = "Enter a valid email address."
            elif query("SELECT 1 FROM users WHERE lower(email)=? AND id<>?", (p["email"].lower(), me["id"]), one=True):
                errors["email"] = "That email is already used by another account."
            if not valid_phone(p["phone"]):
                errors["phone"] = "Use a PH mobile number: 09XX XXX XXXX or +63 9XX XXX XXXX."
            if not errors:
                # Rank/Position is a display title only: it never changes the user's access role.
                execute("UPDATE users SET name=?, title=?, station=?, email=?, phone=? WHERE id=?",
                        (p["full_name"], p["position"], p["station"], p["email"], p["phone"], me["id"]))
                S.log("Updated official contact details", p["full_name"])
                flash("Profile saved.", "success")
                return redirect(url_for("settings"))
        return render_template("settings.html", p=p, errors=errors, pw_error=None)

    @app.post("/settings/password")
    @login_required
    def change_password():
        me = current_user()
        acct = query("SELECT * FROM accounts WHERE user_id=?", (me["id"],), one=True)
        cur, new, again = (request.form.get(k, "") for k in ("current", "new", "confirm"))
        error = None
        if not acct or not check_password_hash(acct["password_hash"], cur):
            error = "Your current password is incorrect."
        elif new == cur:
            error = "Choose a password that is different from your current one."
        else:
            error = validate_password(new, acct["username"]) or (None if new == again else "The two new passwords don't match.")
        if error:
            p = {"full_name": me["name"], "position": me["title"], "station": me["station"], "email": me["email"], "phone": me["phone"]}
            return render_template("settings.html", p=p, errors={}, pw_error=error), 400
        execute("UPDATE accounts SET password_hash=? WHERE user_id=?", (generate_password_hash(new, method="pbkdf2:sha256"), me["id"]))
        S.log("Changed own password", me["name"])
        flash("Password changed.", "success")
        return redirect(url_for("settings"))

    @app.route("/settings/roles")
    @permission_required("users.manage")
    def user_roles():
        users = query("SELECT id,name,email,role,station,status FROM users ORDER BY id")
        return render_template("roles.html", users=users, roles=C.ROLES, stations=C.STATION_OPTIONS, me_id=current_user()["id"])

    @app.route("/settings/admin")
    @permission_required("users.manage")
    def admin():
        users = query("SELECT * FROM users ORDER BY id")
        act = query("SELECT * FROM activity ORDER BY id DESC LIMIT 5")
        return render_template("admin.html", active=sum(u["status"] == "Active" for u in users),
                               invites=sum(u["status"] == "Invited" for u in users),
                               attention=[u for u in users if u["status"] in ("Invited", "Locked")],
                               activity=[{"time": a["ts"][11:16], "who": a["who"], "text": a["text"]} for a in act],
                               activity_date=(act[0]["ts"][:10] if act else ""))
