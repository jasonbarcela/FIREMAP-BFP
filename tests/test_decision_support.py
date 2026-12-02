import re

from bfp import services as S
from conftest import REPORT


def create(c, **over):
    r = c.post("/incidents/new", {**REPORT, **over})
    assert r.status_code == 302, r.get_data(as_text=True)[:300]
    return r.headers["Location"].rsplit("/", 1)[1]


def kpis(c):
    html = c.get("/dashboard").get_data(as_text=True)
    return re.findall(r'<div class="value">([^<]+)</div>', html)


def test_seed_matches_design_numbers(app):
    with app.app_context():
        rows = S.incidents()
        assert len(rows) == 128 and sum(r["status"] == "Open" for r in rows) == 7
        assert S.avg_response(rows) == 12.0
        assert {m["name"]: m["incidents"] for m in S.municipality_summary(rows)} == {"Naga City": 50, "Pili": 34, "Iriga": 26, "Tigaon": 18}


def test_dashboard_numbers_follow_the_data(commander):
    total, high, res, open_ = kpis(commander)[:4]
    assert total == "128" and open_ == "7"
    iid = create(commander)
    total2, _, _, open2 = kpis(commander)[:4]
    assert total2 == "129" and open2 == "8"
    commander.post(f"/incidents/{iid}/delete")
    assert kpis(commander)[0] == "128"


def test_available_resources_change_with_dispatch(commander):
    before = kpis(commander)[2]
    iid = create(commander, municipality="Pili", barangay="Anayan")
    commander.post(f"/incidents/{iid}/dispatch", {"station_id": "2"})
    after = kpis(commander)[2]
    a, t = (int(x) for x in before.split("/")); a2, t2 = (int(x) for x in after.split("/"))
    assert t == t2 == 24 and a2 == a - 2                    # one fire truck + one ambulance out
    commander.post(f"/incidents/{iid}/status", {"status": "Resolved"})
    assert kpis(commander)[2] == before                      # units returned


def test_average_response_time_updates_on_dispatch(app, commander):
    with app.app_context():
        before = S.avg_response(S.incidents())
    iid = create(commander, municipality="Tigaon", barangay="Poblacion")
    commander.post(f"/incidents/{iid}/dispatch", {"station_id": "4"})
    with app.app_context():
        after = S.avg_response(S.incidents())
        eta = S.get_incident(iid)["eta_min"]
    assert eta and after != before


def test_recommendation_skips_station_without_trucks_or_crew(app, commander):
    # Naga's trucks are already deployed in the seed data, so a Naga fire is routed to the next nearest ready station.
    iid = create(commander, municipality="Naga City", barangay="Abella")
    with app.app_context():
        rec = S.recommend(S.get_incident(iid))
    names = {s["name"]: s for s in rec["ranked"]}
    assert not names["Naga City Fire Station"]["eligible"] and names["Naga City Fire Station"]["reason"] == "No fire truck available"
    assert not names["Iriga Fire Station"]["eligible"] and names["Iriga Fire Station"]["reason"] == "No personnel on duty"
    assert rec["recommended"]["name"] == "Pili Fire Station"
    assert "Recommended" in commander.get(f"/incidents/{iid}").get_data(as_text=True)


def test_dispatch_rules(commander):
    iid = create(commander, municipality="Iriga", barangay="Poblacion")
    bad = commander.post(f"/incidents/{iid}/dispatch", {"station_id": "3"}, follow_redirects=True)   # Iriga has 0 personnel
    assert b"cannot respond" in bad.data
    assert commander.post(f"/incidents/{iid}/dispatch", {"station_id": "4"}).status_code == 302
    again = commander.post(f"/incidents/{iid}/dispatch", {"station_id": "4"}, follow_redirects=True)
    assert b"Only open reports can be dispatched" in again.data


def test_cancel_dispatch_and_delete_release_units(app, commander):
    iid = create(commander, municipality="Pili", barangay="Himaao")
    commander.post(f"/incidents/{iid}/dispatch", {"station_id": "2"})
    with app.app_context():
        deployed = S.resource_counts()[0]
    commander.post(f"/incidents/{iid}/status", {"status": "Open"})
    with app.app_context():
        assert S.resource_counts()[0] == deployed + 2
        assert S.get_incident(iid)["status"] == "Open"
    commander.post(f"/incidents/{iid}/dispatch", {"station_id": "2"})
    commander.post(f"/incidents/{iid}/delete")
    with app.app_context():
        assert S.resource_counts()[0] == deployed + 2


def test_risk_level_thresholds_and_formula(app):
    with app.app_context():
        assert S.level(70) == "High Risk" and S.level(69.9) == "Medium Risk" and S.level(45) == "Medium Risk" and S.level(44.9) == "Low Risk"
        rows = S.incidents()
        a = next(x for x in S.score_areas(rows, lambda r: r["municipality"]) if x["key"] == "Naga City")
        expected = round(S.W_FREQ * a["freq"] + S.W_SEV * a["severity"] + S.W_DELAY * a["delay"], 0)
        assert abs(a["score"] - expected) <= 1 and a["level"] == S.level(a["score"])


def test_risk_page_explains_method(commander):
    html = commander.get("/risk-assessment?tab=overview").get_data(as_text=True)
    assert "How risk levels are calculated" in html and "Frequency" in html and "Barangay hotspots" in html


def test_map_shows_new_report_and_last30_counts(commander):
    iid = create(commander, municipality="Tigaon", barangay="Poblacion")
    html = commander.get("/map").get_data(as_text=True)
    assert iid in html
    assert '"last30"' in html


def test_last30_counts_are_calculated(app, commander):
    with app.app_context():
        before = {m["name"]: m["last30"] for m in S.municipality_summary()}
    create(commander, municipality="Pili", barangay="Anayan")
    with app.app_context():
        after = {m["name"]: m["last30"] for m in S.municipality_summary()}
    assert after["Pili"] == before["Pili"] + 1 and after["Naga City"] == before["Naga City"]


def test_resources_page_measures_from_selected_incident(commander):
    iid = create(commander, municipality="Tigaon", barangay="Poblacion")
    html = commander.get(f"/resources?incident={iid}").get_data(as_text=True)
    assert f"from {iid}" in html and "resources available" in html
