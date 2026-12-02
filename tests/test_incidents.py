import csv
import io

from conftest import REPORT


def test_create_edit_delete_report(commander):
    r = commander.post("/incidents/new", REPORT)
    iid = r.headers["Location"].rsplit("/", 1)[1]
    page = commander.get(f"/incidents/{iid}").get_data(as_text=True)
    for text in ("Anayan", "12 Rizal St.", "Cooking / LPG", "1 injured", "250,000", "Test report"):
        assert text in page
    ed = commander.post(f"/incidents/{iid}/edit", {**REPORT, "barangay": "Himaao", "cause": "Faulty appliance", "damage_php": "300000"})
    assert ed.status_code == 302 and "Himaao" in commander.get(f"/incidents/{iid}").get_data(as_text=True)
    assert commander.post(f"/incidents/{iid}/delete").status_code == 302
    assert commander.get(f"/incidents/{iid}").status_code == 404


def test_form_validation(commander):
    for bad in ({"barangay": "Nowhere"}, {"municipality": "Atlantis"}, {"injured": "-1"}, {"damage_php": "abc"},
                {"alarm_at": "2999-01-01T00:00"}, {"cause": "Magic"}):
        data = {**REPORT, "alarm_at": "2026-11-20T10:00", **bad}
        r = commander.post("/incidents/new", data)
        assert r.status_code == 200, bad          # form shown again with an error, nothing saved


def test_search_filter_sort_and_pagination(commander):
    html = commander.get("/incidents?q=pili&sort=risk&dir=asc").get_data(as_text=True)
    assert "Pili" in html and "Showing 1-7 of 34" in html
    assert "Showing 1-7 of 128" in commander.get("/incidents").get_data(as_text=True)
    assert commander.get("/incidents?page=999").status_code == 200


def test_export_csv_respects_filters_and_blocks_formula_injection(commander):
    commander.post("/incidents/new", {**REPORT, "address": "=HYPERLINK(\"http://evil\")"})
    r = commander.get("/incidents/export.csv?q=pili")
    assert r.status_code == 200 and r.mimetype == "text/csv" and "attachment" in r.headers["Content-Disposition"]
    rows = list(csv.reader(io.StringIO(r.get_data(as_text=True).lstrip("\ufeff"))))
    assert rows[1][0].startswith("DEMONSTRATION DATA") and rows[4][0] == "ID"
    body = rows[5:]
    assert body and all(row[2] == "Pili" for row in body)
    assert any(row[4].startswith("'=") for row in body)


def test_every_page_loads(commander):
    for url in ["/dashboard", "/incidents", "/incidents/new", "/incidents/INC-128", "/incidents/INC-128/edit", "/map",
                "/risk-assessment", "/risk-assessment?tab=overview", "/resources", "/settings", "/settings/roles", "/settings/admin"]:
        assert commander.get(url).status_code == 200, url


def test_error_pages_and_security_headers(commander):
    r = commander.get("/nope")
    assert r.status_code == 404 and b"Page not found" in r.data
    h = commander.get("/dashboard").headers
    assert h["X-Frame-Options"] == "DENY" and "Content-Security-Policy" in h and h["Cache-Control"] == "no-store"
    assert b"Demonstration data. Not official BFP records." in commander.get("/dashboard").data


def test_admin_reset_link_and_user_management(commander):
    r = commander.api("/api/users/4/action", {"action": "reset"})
    assert r.status_code == 200 and r.get_json()["link"].startswith("/reset/")
    assert commander.api("/api/users/12/action", {"action": "reset"}).status_code == 200
    added = commander.api("/api/users", {"name": "New Person", "email": "n.person@bfp.gov.ph", "role": "Dispatcher"})
    assert added.status_code == 200 and added.get_json()["status"] == "Invited"
    assert commander.api("/api/users", {"name": "Dup", "email": "n.person@bfp.gov.ph", "role": "Dispatcher"}).status_code == 400
