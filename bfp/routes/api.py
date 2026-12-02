"""JSON endpoints used by the User Roles and Administration pages (user managers only)."""
import re
import sqlite3

from flask import abort, jsonify, request, url_for

from .. import constants as C
from .. import services as S
from ..db import execute, get_db, query
from ..security import current_user, permission_required
from .auth import make_reset_token

EMAIL_RE = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")


def _user(uid):
    return query("SELECT id,name,email,role,station,status FROM users WHERE id=?", (uid,), one=True) or abort(404)


def register(app):
    @app.post("/api/users")
    @permission_required("users.manage")
    def api_add_user():
        p = request.get_json(silent=True) or {}
        name, email = str(p.get("name", "")).strip()[:80], str(p.get("email", "")).strip()[:120]
        if not name or not EMAIL_RE.fullmatch(email) or p.get("role") not in C.ROLES:
            return jsonify(error="Enter a name, valid email and role."), 400
        station = p.get("station") if p.get("station") in C.STATION_OPTIONS else C.STATION_OPTIONS[0]
        try:
            cur = execute("INSERT INTO users(name,email,role,title,station,status) VALUES(?,?,?,?,?,'Invited')",
                          (name, email, p["role"], p["role"], station))
        except sqlite3.IntegrityError:
            return jsonify(error="A user with that email already exists."), 400
        S.log(f"Invited {name}", current_user()["name"])
        return jsonify(_user(cur.lastrowid))

    @app.post("/api/users/<int:uid>/role")
    @permission_required("users.manage")
    def api_role(uid):
        role = (request.get_json(silent=True) or {}).get("role")
        if role not in C.ROLES:
            return jsonify(error="Unknown role"), 400
        u = _user(uid)
        if u["id"] == current_user()["id"]:
            return jsonify(error="You can't change your own role."), 400
        execute("UPDATE users SET role=?, title=? WHERE id=?", (role, role, uid))
        S.log(f"Changed role of {u['name']} to {role}", current_user()["name"])
        return jsonify(_user(uid))

    @app.post("/api/users/<int:uid>/action")
    @permission_required("users.manage")
    def api_action(uid):
        act, u, me = (request.get_json(silent=True) or {}).get("action"), _user(uid), current_user()
        st, link = u["status"], None
        if u["id"] == me["id"] and act in ("suspend", "remove"):
            return jsonify(error="You can't suspend or remove your own account."), 400
        if act == "reset" and st in ("Active", "Locked"):
            link = url_for("reset_password", token=make_reset_token(uid))
            S.log(f"Created a password reset link for {u['name']}", me["name"])
        elif act == "unlock" and st == "Locked":
            execute("UPDATE users SET status='Active' WHERE id=?", (uid,))
            S.log(f"Unlocked {u['name']}", me["name"])
        elif act == "suspend" and st != "Suspended":
            execute("UPDATE users SET status='Suspended' WHERE id=?", (uid,))
            S.log(f"Suspended {u['name']}", me["name"])
        elif act == "reactivate" and st == "Suspended":
            execute("UPDATE users SET status='Active' WHERE id=?", (uid,))
            S.log(f"Reactivated {u['name']}", me["name"])
        elif act == "remove":
            execute("DELETE FROM users WHERE id=?", (uid,))
            S.log(f"Removed {u['name']}", me["name"])
        else:
            return jsonify(error="Action not allowed"), 400
        return jsonify({**(query("SELECT id,name,email,role,station,status FROM users WHERE id=?", (uid,), one=True) or u), "link": link})
