"""Sessions, CSRF protection, security headers and role-based access control."""
import hmac
import secrets
from functools import wraps

from flask import abort, g, jsonify, redirect, request, session, url_for
from werkzeug.routing import BuildError

from . import constants as C
from . import services
from .db import query

CSP = ("default-src 'self'; img-src 'self' data: https://tile.openstreetmap.org; "
       "script-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; "
       "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com https://cdn.jsdelivr.net; "
       "font-src https://fonts.gstatic.com; connect-src 'self' https://nominatim.openstreetmap.org; "
       "frame-ancestors 'none'; form-action 'self'")


def current_user():
    if "user" not in g:
        uid = session.get("uid")
        g.user = query("SELECT * FROM users WHERE id=?", (uid,), one=True) if uid else None
    return g.user


def can(perm):
    u = current_user()
    return bool(u and perm in C.PERMISSIONS.get(u["role"], set()))


def csrf_token():
    if "_csrf" not in session:
        session["_csrf"] = secrets.token_hex(16)
    return session["_csrf"]


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        u = current_user()
        if not u or u["status"] != "Active":
            session.clear()
            if request.path.startswith("/api/"):
                return jsonify(error="Please sign in again."), 401
            return redirect(url_for("login", next=request.path))
        return view(*args, **kwargs)
    return wrapped


def permission_required(perm):
    """Sign-in required, plus the given permission (otherwise 403)."""
    def deco(view):
        @wraps(view)
        @login_required
        def wrapped(*args, **kwargs):
            if not can(perm):
                abort(403)
            return view(*args, **kwargs)
        return wrapped
    return deco


def init_security(app):
    @app.before_request
    def protect_forms():
        if request.method in ("POST", "PUT", "PATCH", "DELETE"):
            sent = request.form.get("csrf_token") or request.headers.get("X-CSRF-Token") or ""
            expected = session.get("_csrf", "")
            if not expected or not sent or not hmac.compare_digest(sent, expected):
                abort(400)

    @app.after_request
    def security_headers(resp):
        resp.headers["X-Content-Type-Options"] = "nosniff"
        resp.headers["X-Frame-Options"] = "DENY"
        resp.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"  # map tile servers need a referrer
        resp.headers["Content-Security-Policy"] = CSP
        if request.endpoint != "static":
            resp.headers["Cache-Control"] = "no-store"  # never show cached pages after logout
        return resp

    @app.context_processor
    def inject_globals():
        def nav_url(endpoint):
            try:
                return url_for(endpoint)
            except BuildError:
                return "#"

        def is_active(endpoint):
            return request.endpoint in C.NAV_GROUPS.get(endpoint, {endpoint})

        def qurl(**kw):  # current URL with some query params changed
            args = request.args.to_dict()
            args.update(kw)
            return url_for(request.endpoint, **{k: v for k, v in args.items() if v not in ("", None)})

        u = current_user()
        shown = None
        if u:
            shown = {"name": ("Cmdr. " if u["role"] == "Station Commander" else "") + u["name"], "role": u["title"],
                     "station": u["station"], "initials": "".join(w[0] for w in u["name"].split()[:2]).upper()}
        return {"user": shown, "summary": services.summary() if u else {"incidents": 0, "open_reports": 0},
                "nav_items": C.NAV_ITEMS, "nav_url": nav_url, "is_active": is_active, "qurl": qurl,
                "notifications": services.active_incidents()[:3] if u else [], "csrf_token": csrf_token, "can": can}
