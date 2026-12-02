from conftest import REPORT


def test_report_encoder_cannot_manage_users(encoder):
    assert encoder.get("/settings/roles").status_code == 403
    assert encoder.get("/settings/admin").status_code == 403
    assert encoder.api("/api/users/3/role", {"role": "Dispatcher"}).status_code == 403
    assert encoder.api("/api/users/3/action", {"action": "suspend"}).status_code == 403
    html = encoder.get("/settings").get_data(as_text=True)
    assert "User Roles" not in html and "Administration" not in html


def test_report_encoder_can_create_but_not_delete_or_dispatch(encoder):
    r = encoder.post("/incidents/new", REPORT)
    assert r.status_code == 302
    iid = r.headers["Location"].rsplit("/", 1)[1]
    page = encoder.get(f"/incidents/{iid}").get_data(as_text=True)
    assert "Delete report" not in page and "Dispatch selected station" not in page
    assert encoder.post(f"/incidents/{iid}/delete").status_code == 403
    assert encoder.post(f"/incidents/{iid}/dispatch", {"station_id": "2"}).status_code == 403


def test_dispatcher_can_dispatch_but_not_manage_users(client):
    client.login_as(2)
    iid = client.post("/incidents/new", REPORT).headers["Location"].rsplit("/", 1)[1]
    assert client.post(f"/incidents/{iid}/dispatch", {"station_id": "2"}).status_code == 302
    assert client.get("/settings/roles").status_code == 403


def test_commander_can_manage_users(commander):
    assert commander.get("/settings/roles").status_code == 200
    assert commander.get("/settings/admin").status_code == 200


def test_position_field_cannot_change_access_role(encoder):
    encoder.post("/settings", {"full_name": "Liza Bautista", "position": "Provincial Administrator", "station": "Tigaon Fire Station",
                               "email": "l.bautista@bfp.gov.ph", "phone": "0917 123 4567"})
    assert encoder.get("/settings/roles").status_code == 403


def test_cannot_suspend_or_change_own_account(commander):
    assert commander.api("/api/users/1/action", {"action": "suspend"}).status_code == 400
    assert commander.api("/api/users/1/role", {"role": "Report Encoder"}).status_code == 400


def test_signed_out_users_are_redirected(client):
    assert client.get("/dashboard").status_code == 302
    assert client.get("/api/x").status_code == 404
    assert client.api("/api/users", {}).status_code == 400            # no session at all: CSRF check fails first
    with client.c.session_transaction() as s:
        s["_csrf"] = "tok"                                              # has a token but is not signed in
    assert client.api("/api/users", {}).status_code == 401
