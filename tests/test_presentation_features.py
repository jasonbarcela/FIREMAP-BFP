"""Map pin, date ranges, resource controls, response timeline / alarm level and multi-unit dispatch."""
import sqlite3
from datetime import datetime, timedelta

from bfp import create_app
from bfp import services as S
from conftest import REPORT


def create(c, **over):
    r = c.post("/incidents/new", {**REPORT, **over})
    assert r.status_code == 302, r.get_data(as_text=True)[:300]
    return r.headers["Location"].rsplit("/", 1)[1]


def unit_id(app, station_id, label):
    with app.app_context():
        return next(u["id"] for s in S.stations_with_units() if s["id"] == station_id for u in s["units"] if u["label"] == label)


# 1. Pin the incident location
def test_pinned_location_is_saved_and_validated(app, commander):
    iid = create(commander, lat="13.58712", lng="123.28001")
    with app.app_context():
        inc = S.get_incident(iid)
    assert (inc["lat"], inc["lng"]) == (13.58712, 123.28001)
    assert "miniMap" in commander.get(f"/incidents/{iid}").get_data(as_text=True)
    assert commander.post("/incidents/new", {**REPORT, "lat": "10.0", "lng": "120.0"}).status_code == 200   # outside CamSur
    commander.post(f"/incidents/{iid}/edit", {**REPORT, "lat": "13.6", "lng": "123.3"})
    with app.app_context():
        assert (S.get_incident(iid)["lat"], S.get_incident(iid)["lng"]) == (13.6, 123.3)
    assert "pickMap" in commander.get("/incidents/new").get_data(as_text=True)


# 2. Date labels come from today's date and the data
def test_date_ranges_follow_today_and_data(app, commander):
    year = datetime.now().year
    html = commander.get("/incidents").get_data(as_text=True)
    assert f"This year ({year})" in html and "Last 30 days" in html and f"Q1 {year}" in html
    assert "Showing 1-7 of 128" in commander.get("/incidents?range=all").get_data(as_text=True)
    with app.app_context():
        rows = S.incidents()
        last30 = sum(1 for r in rows if r["dt"].date() >= (S.now() - timedelta(days=30)).date())
    assert f"of {last30}" in commander.get("/incidents?range=30d").get_data(as_text=True)
    risk = commander.get("/risk-assessment").get_data(as_text=True)
    assert "January–November 2026" not in risk and '"ranges"' in risk
    assert commander.get("/risk-assessment?tab=overview").status_code == 200


# 3. Resource status controls
def test_out_of_service_truck_makes_station_skipped(app, commander):
    iid = create(commander, municipality="Pili", barangay="Anayan")
    with app.app_context():
        assert S.recommend(S.get_incident(iid))["recommended"]["name"] == "Pili Fire Station"
    with app.app_context():
        before = S.resource_counts()[0]
    for label in ("Fire Truck 1", "Fire Truck 2"):
        r = commander.post(f"/resources/units/{unit_id(app, 2, label)}/status", {"status": "Out of service", "tab": "equipment"})
        assert r.status_code == 302 and "tab=equipment" in r.headers["Location"]
    with app.app_context():
        rec = S.recommend(S.get_incident(iid))
        assert S.resource_counts()[0] == before - 2
    pili = next(s for s in rec["ranked"] if s["name"] == "Pili Fire Station")
    assert not pili["eligible"] and rec["recommended"]["name"] != "Pili Fire Station"
    commander.post(f"/resources/units/{unit_id(app, 2, 'Fire Truck 1')}/status", {"status": "Available"})
    with app.app_context():
        assert S.recommend(S.get_incident(iid))["recommended"]["name"] == "Pili Fire Station"


def test_deployed_unit_cannot_change_and_personnel_update(app, commander):
    r = commander.post(f"/resources/units/{unit_id(app, 1, 'Fire Truck 1')}/status", {"status": "Out of service"}, follow_redirects=True)
    assert b"is deployed to INC-128" in r.data
    commander.post("/resources/stations/3/personnel", {"personnel": "8"})       # Iriga had 0 personnel
    iid = create(commander, municipality="Iriga", barangay="Poblacion")
    with app.app_context():
        assert S.recommend(S.get_incident(iid))["recommended"]["name"] == "Iriga Fire Station"
    assert b"whole number" in commander.post("/resources/stations/3/personnel", {"personnel": "-4"}, follow_redirects=True).data


def test_only_commanders_and_admins_manage_resources(app, client):
    client.login_as(2)                                                           # Dispatcher
    assert client.post(f"/resources/units/{unit_id(app, 2, 'Fire Truck 1')}/status", {"status": "Out of service"}).status_code == 403
    assert client.post("/resources/stations/2/personnel", {"personnel": "0"}).status_code == 403
    assert "Mark out of service" not in client.get("/resources").get_data(as_text=True)


# 4. Alarm level and response timeline
def test_alarm_level_arrival_and_fire_out(app, commander):
    alarm = (datetime.now() - timedelta(minutes=9)).strftime("%Y-%m-%dT%H:%M")
    iid = create(commander, municipality="Tigaon", barangay="Poblacion", alarm_at=alarm, alarm_level="Task Force Alpha")
    assert commander.post("/incidents/new", {**REPORT, "alarm_level": "6th Alarm"}).status_code == 200
    commander.post(f"/incidents/{iid}/dispatch", {"station_id": "4"})
    early = commander.post(f"/incidents/{iid}/fire-out", follow_redirects=True)
    assert b"Mark the units as arrived first" in early.data
    commander.post(f"/incidents/{iid}/arrived")
    with app.app_context():
        inc = S.get_incident(iid)
        expected = (datetime.fromisoformat(inc["arrived_at"]) - inc["dt"]).total_seconds() / 60
        free_before = S.resource_counts()[0]
    assert inc["alarm_level"] == "Task Force Alpha" and abs(inc["response_min"] - expected) < 0.1 and 8 <= inc["response_min"] <= 11
    page = commander.get(f"/incidents/{iid}").get_data(as_text=True)
    assert "Timeline" in page and "Mark Arrived" in page and "Fire Out" in page and "Task Force Alpha" in page
    commander.post(f"/incidents/{iid}/fire-out")
    with app.app_context():
        inc = S.get_incident(iid)
        assert inc["status"] == "Resolved" and inc["fire_out_at"] and S.resource_counts()[0] > free_before
        assert [s["done"] for s in S.timeline(inc)] == [True, True, True, True]


# 5. Several units from one or more stations
def test_dispatch_several_units_from_two_stations(app, commander):
    iid = create(commander, municipality="Pili", barangay="Anayan")
    with app.app_context():
        before = S.resource_counts()[0]
        rec = S.recommend(S.get_incident(iid))
    assert [o["station"]["eta"] for o in rec["options"]] == sorted(o["station"]["eta"] for o in rec["options"])
    assert len(rec["preselected"]) == 2
    picks = [unit_id(app, 2, "Fire Truck 1"), unit_id(app, 2, "Water Tanker 1"), unit_id(app, 4, "Fire Truck 1")]
    r = commander.post(f"/incidents/{iid}/dispatch", {"unit_id": [str(p) for p in picks]}, follow_redirects=True)
    assert b"3 unit(s) from 2 stations" in r.data
    with app.app_context():
        inc = S.get_incident(iid)
        assert S.resource_counts()[0] == before - 3 and inc["station_id"] == 2
        assert "Pili Fire Station: Fire Truck 1, Water Tanker 1" in inc["responders"] and "Tigaon Fire Station: Fire Truck 1" in inc["responders"]
        assert len(S.assigned_units(inc)) == 3
    assert iid in commander.get("/resources").get_data(as_text=True)


def test_dispatch_needs_a_fire_truck_and_free_units(app, commander):
    iid = create(commander, municipality="Pili", barangay="Anayan")
    amb = commander.post(f"/incidents/{iid}/dispatch", {"unit_id": str(unit_id(app, 2, "Ambulance 1"))}, follow_redirects=True)
    assert b"at least one fire truck" in amb.data
    busy = commander.post(f"/incidents/{iid}/dispatch", {"unit_id": str(unit_id(app, 1, "Fire Truck 1"))}, follow_redirects=True)
    assert b"cannot respond" in busy.data or b"not available" in busy.data


def test_old_database_gets_new_columns(tmp_path):
    path = tmp_path / "old.db"
    con = sqlite3.connect(path)
    con.execute("CREATE TABLE incidents(id INTEGER PRIMARY KEY, alarm_at TEXT NOT NULL)")
    con.execute("CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT)")
    con.execute("INSERT INTO users(name) VALUES('x')")       # not empty, so no reseed
    con.commit(); con.close()
    create_app({"TESTING": True, "DATABASE": str(path), "SECRET_KEY": "t"})
    cols = [r[1] for r in sqlite3.connect(path).execute("PRAGMA table_info(incidents)")]
    assert {"alarm_level", "arrived_at", "fire_out_at"} <= set(cols)
