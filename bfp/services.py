"""Domain logic: risk scoring, statistics, station recommendation and dispatch.

All numbers shown on the dashboard, map, risk and resources pages are calculated here from the database.
"""
import math
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta

from . import constants as C
from .db import execute, get_db, query

# ---- Documented method (shown to users on the Risk Assessment page) ----
W_FREQ, W_SEV, W_DELAY = 0.5, 0.3, 0.2      # weights of the three indices
HIGH_AT, MEDIUM_AT = 70, 45                  # score thresholds
WORST_MIN = 20                               # response time that scores 100 on the delay index
TARGET_MIN = 10                              # response-time target
SEV_POINTS = {"High Risk": 3, "Medium Risk": 2, "Low Risk": 1}
SPEED_KMH, ROAD_FACTOR = 25, 1.3             # assumed average response speed and road/straight-line ratio


def now():
    return datetime.now()


def log(text, who):
    execute("INSERT INTO activity(ts,who,text) VALUES(?,?,?)", (now().strftime("%Y-%m-%d %H:%M"), who, text))


def _log(db, text, who):  # same as log(), inside an open transaction
    db.execute("INSERT INTO activity(ts,who,text) VALUES(?,?,?)", (now().strftime("%Y-%m-%d %H:%M"), who, text))


def fmt_dt(iso):
    return datetime.fromisoformat(iso).strftime("%b %d, %Y · %H:%M") if iso else ""


def fmt_minutes(m):
    m = round(m)
    return f"{m // 60} h {m % 60:02d} min" if m >= 60 else f"{m} min"


def minutes_between(start_iso, end_iso):
    return max(0.0, round((datetime.fromisoformat(end_iso) - datetime.fromisoformat(start_iso)).total_seconds() / 60, 1))


# ---------------- Incidents ----------------
def _inc(row):
    r = dict(row)
    r["pk"], r["id"] = r["id"], f"INC-{r['id']}"
    r["dt"] = datetime.fromisoformat(r["alarm_at"])
    r["when"] = r["dt"].strftime("%b %d, %Y · %H:%M")
    r["risk"] = r["severity"]
    return r


def incidents():
    return [_inc(r) for r in query("SELECT * FROM incidents ORDER BY alarm_at DESC, id DESC")]


def get_incident(iid):
    try:
        pk = int(str(iid).split("-")[1])
    except (IndexError, ValueError):
        return None
    row = query("SELECT * FROM incidents WHERE id=?", (pk,), one=True)
    return _inc(row) if row else None


def active_incidents(rows=None):
    return [i for i in (rows if rows is not None else incidents()) if i["status"] in ("Open", "Dispatched")]


def summary():
    r = query("SELECT COUNT(*) AS n, SUM(status='Open') AS o FROM incidents", one=True)
    return {"incidents": r["n"], "open_reports": r["o"] or 0}


# ---------------- Date ranges and labels (built from today's date and the data) ----------------
def span_label(rows):
    """Months covered by the records, e.g. 'Jan–Nov 2026' or 'Dec 2025 – Nov 2026'."""
    if not rows:
        return "No records yet"
    a, b = min(r["dt"] for r in rows), max(r["dt"] for r in rows)
    if (a.year, a.month) == (b.year, b.month):
        return f"{b:%b %Y}"
    return f"{a:%b}–{b:%b %Y}" if a.year == b.year else f"{a:%b %Y} – {b:%b %Y}"


def date_ranges(rows):
    """Range options for filters. start/end are dates (end not included); None means open-ended."""
    today = now().date()
    month1 = today.replace(day=1)
    prev1 = (month1 - timedelta(days=1)).replace(day=1)
    out = [{"key": "all", "label": f"All records ({span_label(rows)})", "start": None, "end": None},
           {"key": "30d", "label": "Last 30 days", "start": today - timedelta(days=30), "end": None},
           {"key": "month", "label": f"This month ({today:%b %Y})", "start": month1, "end": None},
           {"key": "prev", "label": f"Last month ({prev1:%b %Y})", "start": prev1, "end": month1},
           {"key": "year", "label": f"This year ({today.year})", "start": date(today.year, 1, 1), "end": None}]
    for q in range(1, 5):                       # quarters of the current year that have started
        first = date(today.year, 3 * q - 2, 1)
        if first > today:
            break
        out.append({"key": f"q{q}", "label": f"Q{q} {today.year} ({C.MONTHS[3 * q - 3]}–{C.MONTHS[3 * q - 1]})",
                    "start": first, "end": date(today.year + (q == 4), 3 * q % 12 + 1, 1)})
    for y in sorted({r["dt"].year for r in rows if r["dt"].year < today.year}, reverse=True):
        out.append({"key": f"y{y}", "label": f"Year {y}", "start": date(y, 1, 1), "end": date(y + 1, 1, 1)})
    return out


def in_range(dt, rng):
    d = dt.date()
    return (rng["start"] is None or d >= rng["start"]) and (rng["end"] is None or d < rng["end"])


def ranges_json(ranges):
    """Same ranges for the browser, with dates as 'YYYY-MM-DD' text ('' = open-ended)."""
    return [{"key": r["key"], "label": r["label"], "start": r["start"].isoformat() if r["start"] else "",
             "end": r["end"].isoformat() if r["end"] else ""} for r in ranges]


# ---------------- Risk scoring ----------------
def level(score):
    return "High Risk" if score >= HIGH_AT else "Medium Risk" if score >= MEDIUM_AT else "Low Risk"


def score_areas(rows, key):
    """Score each group of incidents: 50% frequency + 30% average severity + 20% response delay (0-100 each)."""
    groups = defaultdict(list)
    for r in rows:
        groups[key(r)].append(r)
    if not groups:
        return []
    top = max(len(v) for v in groups.values())
    out = []
    for name, items in groups.items():
        n = len(items)
        freq = n / top * 100
        sev = sum(SEV_POINTS[i["risk"]] for i in items) / (3 * n) * 100
        times = [i["response_min"] for i in items if i["response_min"] is not None]
        avg = sum(times) / len(times) if times else None
        delay = min(100, (avg if avg is not None else TARGET_MIN) / WORST_MIN * 100)
        score = round(W_FREQ * freq + W_SEV * sev + W_DELAY * delay, 1)
        out.append({"key": name, "incidents": n, "freq": round(freq), "severity": round(sev), "delay": round(delay),
                    "avg_response": round(avg, 1) if avg is not None else None, "score": score, "level": level(score)})
    return sorted(out, key=lambda a: (-a["score"], -a["incidents"]))


def barangay_scores(rows):
    out = score_areas(rows, lambda r: (r["municipality"], r["barangay"]))
    for a in out:
        a["municipality"], a["barangay"] = a["key"]
        a["name"] = f"{a['barangay']}, {a['municipality']}"
    return out


def high_risk_area_count(rows):
    return sum(a["level"] == "High Risk" for a in barangay_scores(rows))


def municipality_summary(rows=None, stations=None):
    rows = incidents() if rows is None else rows
    stations = stations if stations is not None else stations_with_units()
    scored = {a["key"]: a for a in score_areas(rows, lambda r: r["municipality"])}
    cutoff = now() - timedelta(days=30)
    st = {s["municipality"]: s for s in stations}
    out = []
    for m in C.MUNICIPALITIES:
        a = scored.get(m) or {"incidents": 0, "freq": 0, "severity": 0, "delay": 0, "avg_response": None,
                              "score": 0.0, "level": "Low Risk"}
        s = st.get(m)
        covered = s is not None and s["personnel"] > 0 and s["trucks_available"] > 0
        action = ("Pre-position crews" if a["level"] == "High Risk"
                  else ("Inspect hotspots" if covered else "Verify coverage") if a["level"] == "Medium Risk"
                  else "Routine patrols")
        out.append({**a, "name": m, "risk": a["level"].split()[0].lower(), "action": action,
                    "last30": sum(1 for r in rows if r["municipality"] == m and r["dt"] >= cutoff)})
    return sorted(out, key=lambda a: (-a["incidents"], a["name"]))


def avg_response(rows):
    times = [r["response_min"] for r in rows if r["response_min"] is not None]
    return round(sum(times) / len(times), 2) if times else None


def type_counts(rows):
    c = Counter(r["type"] for r in rows)
    return [{"name": t, "incidents": c[t]} for t in sorted(C.TYPES, key=lambda t: (-c[t], t))]


def monthly_counts(rows):
    """Incidents per month for the 12 months up to this month (or the newest record, if later).
    Returns (labels, values, title)."""
    last = max([now()] + [r["dt"] for r in rows])
    y, m, keys = last.year, last.month, []
    for _ in range(12):
        keys.append((y, m))
        y, m = (y - 1, 12) if m == 1 else (y, m - 1)
    keys.reverse()
    c = Counter((r["dt"].year, r["dt"].month) for r in rows)
    (y1, m1), (y2, m2) = keys[0], keys[-1]
    one_year = y1 == y2
    labels = [C.MONTHS[mm - 1] if one_year else f"{C.MONTHS[mm - 1]} {yy % 100:02d}" for yy, mm in keys]
    title = f"{C.MONTHS[m1 - 1]}–{C.MONTHS[m2 - 1]} {y2}" if one_year else f"{C.MONTHS[m1 - 1]} {y1} – {C.MONTHS[m2 - 1]} {y2}"
    return labels, [c[k] for k in keys], title


# ---------------- Stations, units and distances ----------------
def stations_with_units():
    stations = query("SELECT * FROM stations ORDER BY id")
    by = defaultdict(list)
    for u in query("SELECT * FROM units ORDER BY id"):
        u["incident"] = f"INC-{u['incident_id']}" if u["incident_id"] else None
        by[u["station_id"]].append(u)
    for s in stations:
        us = by[s["id"]]
        usable = [u for u in us if u["status"] == "Available"] if s["personnel"] > 0 else []
        s["units"] = us
        s["units_total"] = len(us)
        s["units_available"] = len(usable)
        s["units_deployed"] = sum(u["status"] == "Deployed" for u in us)
        s["units_out"] = sum(u["status"] == "Out of service" for u in us)
        for key, kind in (("trucks", "Fire Truck"), ("ambulances", "Ambulance")):
            s[key] = sum(u["kind"] == kind for u in us)
            s[key + "_available"] = sum(u["kind"] == kind for u in usable)
        s["status"] = ("Out of service" if s["personnel"] == 0 else "Deployed" if s["units_deployed"] else "Available")
    return stations


def resource_counts(stations=None):
    stations = stations if stations is not None else stations_with_units()
    return sum(s["units_available"] for s in stations), sum(s["units_total"] for s in stations)


def road_km(lat1, lng1, lat2, lng2):
    p1, p2 = math.radians(lat1), math.radians(lat2)
    a = math.sin((p2 - p1) / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(math.radians(lng2 - lng1) / 2) ** 2
    return round(12742 * math.asin(math.sqrt(a)) * ROAD_FACTOR, 1)


def eta_minutes(km):
    return max(1, round(km / SPEED_KMH * 60))


def rank_stations(lat, lng, stations=None):
    """Every station with distance, ETA and whether it can respond; nearest first."""
    out = []
    for s in (stations if stations is not None else stations_with_units()):
        km = road_km(lat, lng, s["lat"], s["lng"])
        reason = ("No personnel on duty" if s["personnel"] == 0
                  else "No fire truck available" if s["trucks_available"] == 0 else "")
        out.append({**s, "km": km, "eta": eta_minutes(km), "eligible": not reason, "reason": reason,
                    "eta_label": "Unavailable" if s["personnel"] == 0 else f"{eta_minutes(km)} min"})
    return sorted(out, key=lambda s: s["km"])


def default_crew(station):
    """Units pre-selected for a station: its first free fire truck and, if free, an ambulance."""
    avail = [u for u in station["units"] if u["status"] == "Available"]
    truck = next((u for u in avail if u["kind"] == "Fire Truck"), None)
    amb = next((u for u in avail if u["kind"] == "Ambulance"), None)
    return [u for u in (truck, amb) if u]


def recommend(incident):
    ranked = rank_stations(incident["lat"], incident["lng"])
    eligible = sorted((s for s in ranked if s["eligible"]), key=lambda s: (s["eta"], s["km"]))
    best = eligible[0] if eligible else None
    # Free units of every station that can respond, nearest (lowest ETA) station first.
    options = [{"station": s, "units": [u for u in s["units"] if u["status"] == "Available"]} for s in eligible]
    return {"ranked": ranked, "recommended": best, "options": options,
            "preselected": {u["id"] for u in default_crew(best)} if best else set()}


def assigned_units(inc):
    """Units currently out on this incident, with their station's distance and ETA."""
    ranked = {s["id"]: s for s in rank_stations(inc["lat"], inc["lng"])}
    out = []
    for u in query("SELECT * FROM units WHERE incident_id=? ORDER BY station_id, id", (inc["pk"],)):
        s = ranked[u["station_id"]]
        out.append({**u, "station": s["name"], "km": s["km"], "eta": s["eta"]})
    return sorted(out, key=lambda u: (u["eta"], u["id"]))


# ---------------- Response workflow ----------------
def release_units(db, pk):
    db.execute("UPDATE units SET status='Available', incident_id=NULL WHERE incident_id=?", (pk,))


def dispatch(pk, unit_ids, who, station_id=None):
    """Send the chosen units (one or more stations). With only a station_id, send that station's default crew."""
    inc = get_incident(f"INC-{pk}")
    if not inc:
        raise ValueError("Report not found.")
    if inc["status"] != "Open":
        raise ValueError("Only open reports can be dispatched.")
    ranked = {s["id"]: s for s in rank_stations(inc["lat"], inc["lng"])}
    if not unit_ids and station_id is not None:
        st = ranked.get(station_id)
        if not st:
            raise ValueError("Unknown station.")
        if not st["eligible"]:
            raise ValueError(f"{st['name']} cannot respond: {st['reason'].lower()}.")
        unit_ids = [u["id"] for u in default_crew(st)]
    if not unit_ids:
        raise ValueError("Select at least one unit to send.")
    units = {u["id"]: (s, u) for s in ranked.values() for u in s["units"]}
    chosen = []
    for uid in dict.fromkeys(unit_ids):            # ignore duplicates, keep order
        if uid not in units:
            raise ValueError("Unknown unit.")
        s, u = units[uid]
        if not s["eligible"]:
            raise ValueError(f"{s['name']} cannot respond: {s['reason'].lower()}.")
        if u["status"] != "Available":
            raise ValueError(f"{u['label']} ({s['name']}) is not available.")
        chosen.append((s, u))
    if not any(u["kind"] == "Fire Truck" for _, u in chosen):
        raise ValueError("Send at least one fire truck.")
    chosen.sort(key=lambda su: (su[0]["eta"], su[0]["km"], su[1]["id"]))
    lead = chosen[0][0]                            # nearest station: its ETA is the first arrival
    groups = defaultdict(list)
    for s, u in chosen:
        groups[s["name"]].append(u["label"])
    responders = "; ".join(f"{name}: {', '.join(labels)}" for name, labels in groups.items())
    db = get_db()
    for _, u in chosen:
        db.execute("UPDATE units SET status='Deployed', incident_id=? WHERE id=?", (pk, u["id"]))
    db.execute("""UPDATE incidents SET status='Dispatched', station_id=?, dispatched_at=?, eta_min=?, response_min=?,
                  responders=?, arrived_at=NULL, fire_out_at=NULL WHERE id=?""",
               (lead["id"], now().isoformat(timespec="minutes"), lead["eta"], float(lead["eta"]), responders, pk))
    _log(db, f"Dispatched {len(chosen)} unit(s) to INC-{pk}: {responders}", who)
    db.commit()
    return {"lead": lead, "count": len(chosen), "stations": len(groups), "eta": lead["eta"]}


def mark_arrived(pk, who):
    """Save the arrival time. Response time = arrival − alarm."""
    inc = get_incident(f"INC-{pk}")
    if not inc or inc["status"] != "Dispatched" or inc["arrived_at"]:
        raise ValueError("Arrival can only be recorded once, on a dispatched report.")
    arrived = now().isoformat(timespec="seconds")
    resp = minutes_between(inc["alarm_at"], arrived)
    db = get_db()
    db.execute("UPDATE incidents SET arrived_at=?, response_min=? WHERE id=?", (arrived, resp, pk))
    _log(db, f"Units arrived at INC-{pk} ({fmt_minutes(resp)} after alarm)", who)
    db.commit()
    return resp


def fire_out(pk, who):
    """Save the fire-out time, resolve the report and return its units."""
    inc = get_incident(f"INC-{pk}")
    if not inc or inc["status"] != "Dispatched":
        raise ValueError("Only a dispatched report can be marked Fire Out.")
    if not inc["arrived_at"]:
        raise ValueError("Mark the units as arrived first.")
    db = get_db()
    release_units(db, pk)
    db.execute("UPDATE incidents SET fire_out_at=?, status='Resolved' WHERE id=?", (now().isoformat(timespec="minutes"), pk))
    _log(db, f"Fire out at INC-{pk}; units returned", who)
    db.commit()


def timeline(inc):
    """Alarm → Dispatched → Arrived → Fire Out, with the time and minutes after the alarm."""
    steps = [("Alarm", inc["alarm_at"]), ("Dispatched", inc["dispatched_at"]),
             ("Arrived", inc["arrived_at"]), ("Fire Out", inc["fire_out_at"])]
    out = []
    for label, iso in steps:
        item = {"label": label, "done": bool(iso), "when": fmt_dt(iso), "note": ""}
        if label == "Alarm":
            item["note"] = inc["alarm_level"]
        elif iso:
            item["note"] = f"+{fmt_minutes(minutes_between(inc['alarm_at'], iso))} after alarm"
            if label == "Arrived":
                item["note"] += " (response time)"
        else:
            item["when"] = "Not recorded" if inc["status"] == "Resolved" else "Pending"
        out.append(item)
    return out


def set_status(pk, new, who):
    inc = get_incident(f"INC-{pk}")
    if not inc or new not in ("Open", "Resolved") or inc["status"] == new:
        raise ValueError("That status change is not allowed.")
    db = get_db()
    release_units(db, pk)
    if new == "Open":      # cancel dispatch / reopen
        db.execute("""UPDATE incidents SET status='Open', station_id=NULL, dispatched_at=NULL, eta_min=NULL,
                      response_min=NULL, responders=NULL, arrived_at=NULL, fire_out_at=NULL WHERE id=?""", (pk,))
    else:
        db.execute("UPDATE incidents SET status='Resolved' WHERE id=?", (pk,))
    _log(db, f"Marked INC-{pk} as {new}", who)
    db.commit()


def delete_incident(pk, who):
    db = get_db()
    release_units(db, pk)
    db.execute("DELETE FROM incidents WHERE id=?", (pk,))
    _log(db, f"Deleted report INC-{pk}", who)
    db.commit()


# ---------------- Resource status controls ----------------
def set_unit_status(uid, status, who):
    u = query("SELECT u.*, s.name AS station FROM units u JOIN stations s ON s.id = u.station_id WHERE u.id=?", (uid,), one=True)
    if not u:
        raise ValueError("Unit not found.")
    if status not in ("Available", "Out of service"):
        raise ValueError("Choose Available or Out of service.")
    if u["status"] == "Deployed":
        raise ValueError(f"{u['label']} is deployed to INC-{u['incident_id']}. It returns when the incident is resolved.")
    if u["status"] == status:
        return u
    execute("UPDATE units SET status=? WHERE id=?", (status, uid))
    log(f"Marked {u['label']} ({u['station']}) as {status.lower()}", who)
    return u


def set_personnel(sid, n, who):
    s = query("SELECT * FROM stations WHERE id=?", (sid,), one=True)
    if not s:
        raise ValueError("Station not found.")
    if not 0 <= n <= 500:
        raise ValueError("Personnel on duty must be a whole number from 0 to 500.")
    execute("UPDATE stations SET personnel=? WHERE id=?", (n, sid))
    log(f"Set personnel on duty at {s['name']} to {n}", who)
    return s


# ---------------- Map ----------------
def map_areas(rows=None, stations=None):
    rows = incidents() if rows is None else rows
    stations = stations if stations is not None else stations_with_units()
    out = []
    for m in municipality_summary(rows, stations):
        lat, lng = C.MUNI_CENTERS[m["name"]]
        ranked = rank_stations(lat, lng, stations)
        pick = next((s for s in ranked if s["eligible"]), ranked[0])
        out.append({"name": m["name"], "risk": m["level"], "color": C.RISK_COLORS[m["risk"]], "last30": m["last30"],
                    "lat": lat, "lng": lng, "station": pick["name"], "km": pick["km"],
                    "eta": pick["eta_label"], "score": m["score"]})
    return out
