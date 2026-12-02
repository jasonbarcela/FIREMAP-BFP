import re

from bfp.routes import auth
from conftest import csrf_from


def login(c, user, pw, nxt=""):
    token = csrf_from(c.get("/login").get_data(as_text=True))
    return c.post("/login" + nxt, data={"username": user, "password": pw, "csrf_token": token})


def test_wrong_username_cannot_sign_in(app):
    c = app.test_client()
    r = login(c, "nobody", "Camsur@2026")
    assert r.status_code == 200 and b"Invalid username or password." in r.data
    assert c.get("/dashboard").status_code == 302


def test_wrong_password_and_success(app):
    c = app.test_client()
    assert b"Invalid username or password." in login(c, "msantos", "wrong").data
    r = login(c, "msantos", "Camsur@2026", "?next=//evil.com")
    assert r.status_code == 302 and r.headers["Location"] == "/dashboard"   # unsafe redirect ignored
    assert c.get("/dashboard").status_code == 200


def test_lockout_after_five_failures(app):
    auth.FAILS.clear()
    c = app.test_client()
    for _ in range(5):
        login(c, "mlim", "bad")
    assert b"Too many failed attempts" in login(c, "mlim", "Admin@2026").data


def test_suspended_user_cannot_sign_in(app, client):
    auth.FAILS.clear()
    client.login_as(1).api("/api/users/8/action", {"action": "suspend"})
    assert b"Invalid username or password." in login(app.test_client(), "mlim", "Admin@2026").data


def test_post_requires_csrf(app):
    assert app.test_client().post("/login", data={"username": "msantos", "password": "Camsur@2026"}).status_code == 400


def test_forgot_and_reset_password_flow(app):
    auth.FAILS.clear()
    c = app.test_client()
    token = csrf_from(c.get("/forgot").get_data(as_text=True))
    r = c.post("/forgot", data={"identifier": "jramirez", "csrf_token": token})
    link = re.search(r'href="(/reset/[^"]+)"', r.get_data(as_text=True)).group(1)
    assert c.get(link).status_code == 200
    token = csrf_from(c.get(link).get_data(as_text=True))
    weak = c.post(link, data={"password": "short", "confirm": "short", "csrf_token": token})
    assert b"at least 8" in weak.data
    ok = c.post(link, data={"password": "Newpass#2026", "confirm": "Newpass#2026", "csrf_token": token})
    assert ok.status_code == 302
    assert c.get(link).status_code == 410                                 # single use
    assert login(app.test_client(), "jramirez", "Newpass#2026").status_code == 302
    assert b"Invalid" in login(app.test_client(), "jramirez", "Dispatch@2026").data


def test_unknown_account_gets_no_link(app):
    c = app.test_client()
    token = csrf_from(c.get("/forgot").get_data(as_text=True))
    r = c.post("/forgot", data={"identifier": "ghost", "csrf_token": token})
    assert b"/reset/" not in r.data and b"If that account exists" in r.data


def test_change_password(commander):
    bad = commander.post("/settings/password", {"current": "wrong", "new": "Another#2026", "confirm": "Another#2026"})
    assert bad.status_code == 400 and b"current password is incorrect" in bad.data
    mismatch = commander.post("/settings/password", {"current": "Camsur@2026", "new": "Another#2026", "confirm": "nope"})
    assert b"don&#39;t match" in mismatch.data or b"don't match" in mismatch.data
    assert commander.post("/settings/password", {"current": "Camsur@2026", "new": "Another#2026", "confirm": "Another#2026"}).status_code == 302
