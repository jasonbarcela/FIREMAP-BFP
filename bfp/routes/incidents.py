"""Incident reports: list, export, create, edit, delete, dispatch, arrival / fire out and status changes."""
import csv
import io
import math
from datetime import datetime, timedelta

from flask import Response, abort, flash, redirect, render_template, request, url_for

from .. import constants as C
from .. import services as S
from ..db import execute
from ..security import current_user, login_required, permission_required
from ..seed import barangay_coords

RISK_ORDER = {"High Risk": 0, "Medium Risk": 1, "Low Risk": 2}
SORTS = {"id": lambda i: i["pk"], "dt": lambda i: i["dt"], "municipality": lambda i: i["municipality"],
         "risk": lambda i: RISK_ORDER[i["risk"]], "status": lambda i: i["status"]}


def filtered(args):
    q = args.get("q", "").strip().lower()
    sev, stat = args.get("severity", ""), args.get("status", "")
    sort = args.get("sort") if args.get("sort") in SORTS else "dt"
    direction = "asc" if args.get("dir") == "asc" else "desc"
    everything = S.incidents()
    ranges = S.date_ranges(everything)               # built from today's date and the data
    rng = next((r for r in ranges if r["key"] == args.get("range")), ranges[0])
    rows = [i for i in everything if S.in_range(i["dt"], rng) and (not sev or i["risk"] == sev)
            and (not stat or i["status"] == stat)
            and (not q or q in f'{i["id"]} {i["municipality"]} {i["barangay"]} {i["type"]} {i["status"]}'.lower())]
    rows.sort(key=SORTS[sort], reverse=direction == "desc")
    return rows, dict(q=q, rng=rng["key"], ranges=ranges, sev=sev, stat=stat, sort=sort, dir=direction)


def _int(value, lo, hi):
    n = int(str(value).strip() or 0)
    if not lo <= n <= hi:
        raise ValueError
    return n


def parse_report(f, existing=None):
    """Validate the report form. Returns (values, error)."""
    try:
        muni, brgy = f.get("municipality"), f.get("barangay")
        if muni not in C.MUNICIPALITIES or brgy not in C.BARANGAYS.get(muni, []):
            return None, "Choose a municipality and barangay from the lists."
        alarm_level = f.get("alarm_level") or C.ALARM_LEVELS[0]
        if f.get("type") not in C.TYPES or f.get("risk") not in C.RISKS or f.get("cause") not in C.CAUSES \
                or alarm_level not in C.ALARM_LEVELS:
            return None, "Please complete all required fields."
        alarm = datetime.strptime(f.get("alarm_at", ""), "%Y-%m-%dT%H:%M")
        if alarm > S.now() + timedelta(hours=1):
            return None, "The time of alarm can't be in the future."
        vals = dict(municipality=muni, barangay=brgy, address=f.get("address", "").strip()[:120], type=f["type"],
                    severity=f["risk"], cause=f["cause"], alarm_at=alarm.isoformat(timespec="minutes"), alarm_level=alarm_level,
                    injured=_int(f.get("injured"), 0, 999), fatalities=_int(f.get("fatalities"), 0, 999),
                    damage_php=_int(f.get("damage_php"), 0, 10_000_000_000), notes=f.get("notes", "").strip()[:1000])
    except ValueError:
        return None, "Check the date and the numbers: casualties and damage must be whole numbers, zero or more."
    # Location: the pin from the form map. Without a pin, keep the old point or use the barangay's demo point.
    if f.get("lat") or f.get("lng"):
        try:
            lat, lng = round(float(f.get("lat")), 6), round(float(f.get("lng")), 6)
        except (TypeError, ValueError):
            return None, "Click the map to pin the incident location."
        b = C.MAP_BOUNDS
        if not (b["south"] <= lat <= b["north"] and b["west"] <= lng <= b["east"]):
            return None, "The pin must be inside Camarines Sur. Move it on the map."
        vals["lat"], vals["lng"] = lat, lng
    elif existing and (existing["municipality"], existing["barangay"]) == (muni, brgy):
        vals["lat"], vals["lng"] = existing["lat"], existing["lng"]
    else:
        vals["lat"], vals["lng"] = barangay_coords(muni, brgy)
    return vals, None


def _safe(v):  # stop spreadsheet formula injection in exported CSV
    v = "" if v is None else str(v)
    return "'" + v if v[:1] in ("=", "+", "-", "@") else v


def register(app):
    @app.route("/incidents")
    @login_required
    def incidents():
        rows, p = filtered(request.args)
        per = 7
        pages = max(1, math.ceil(len(rows) / per))
        page = min(max(request.args.get("page", 1, type=int), 1), pages)
        start = (page - 1) * per
        return render_template("incidents.html", rows=rows[start:start + per], total=S.summary()["incidents"], count=len(rows),
                               start=start, page=page, pages=pages, window=range(max(1, page - 2), min(pages, page + 2) + 1),
                               q=p["q"], rng=p["rng"], ranges=p["ranges"], sev=p["sev"], stat=p["stat"], sort=p["sort"], dir=p["dir"],
                               risks=C.RISKS, statuses=C.STATUSES)

    @app.route("/incidents/export.csv")
    @login_required
    def export_incidents():
        rows, _ = filtered(request.args)
        out = io.StringIO()
        w = csv.writer(out)
        w.writerow(["Bureau of Fire Protection - Camarines Sur"])
        w.writerow(["DEMONSTRATION DATA - NOT OFFICIAL BFP RECORDS"])
        w.writerow(["Exported", S.now().strftime("%Y-%m-%d %H:%M"), "Records", len(rows)])
        w.writerow([])
        w.writerow(["ID", "Time of alarm", "Municipality", "Barangay", "Address", "Incident type", "Severity", "Status", "Cause",
                    "Injured", "Fatalities", "Estimated damage (PHP)", "Responding units", "ETA (min)",
                    "Alarm level", "Arrived", "Fire out", "Response time (min)", "Latitude", "Longitude"])
        for i in rows:
            w.writerow([_safe(x) for x in (i["id"], i["alarm_at"].replace("T", " "), i["municipality"], i["barangay"], i["address"],
                                           i["type"], i["risk"], i["status"], i["cause"], i["injured"], i["fatalities"],
                                           i["damage_php"], i["responders"], i["eta_min"], i["alarm_level"],
                                           (i["arrived_at"] or "")[:16].replace("T", " "), (i["fire_out_at"] or "").replace("T", " "),
                                           i["response_min"] if i["arrived_at"] else "", i["lat"], i["lng"])])
        name = f"bfp-incident-reports-{S.now():%Y%m%d}.csv"
        return Response("\ufeff" + out.getvalue(), mimetype="text/csv",
                        headers={"Content-Disposition": f'attachment; filename="{name}"'})

    def render_form(inc, error=None):
        if error:
            flash(error, "error")
        points = {m: {b: barangay_coords(m, b) for b in bs} for m, bs in C.BARANGAYS.items()}   # where the pin starts
        return render_template("incident_form.html", inc=inc, munis=C.MUNICIPALITIES, barangays=C.BARANGAYS, types=C.TYPES,
                               risks=C.RISKS, causes=C.CAUSES, alarm_levels=C.ALARM_LEVELS, points=points, bounds=C.MAP_BOUNDS,
                               now=S.now().strftime("%Y-%m-%dT%H:%M"), form=request.form if request.method == "POST" else None)

    @app.route("/incidents/new", methods=["GET", "POST"])
    @permission_required("incident.create")
    def new_incident():
        if request.method == "POST":
            v, err = parse_report(request.form)
            if not err:
                cur = execute("""INSERT INTO incidents(alarm_at,municipality,barangay,address,type,severity,status,cause,injured,
                    fatalities,damage_php,notes,lat,lng,created_by,alarm_level) VALUES(?,?,?,?,?,?,'Open',?,?,?,?,?,?,?,?,?)""",
                              (v["alarm_at"], v["municipality"], v["barangay"], v["address"], v["type"], v["severity"], v["cause"],
                               v["injured"], v["fatalities"], v["damage_php"], v["notes"] or "No additional notes.", v["lat"], v["lng"],
                               current_user()["name"], v["alarm_level"]))
                S.log(f"Created report INC-{cur.lastrowid}", current_user()["name"])
                flash(f"Report INC-{cur.lastrowid} created. Review the recommended station below.", "success")
                return redirect(url_for("incident_detail", iid=f"INC-{cur.lastrowid}"))
            return render_form(None, err)
        return render_form(None)

    @app.route("/incidents/<iid>/edit", methods=["GET", "POST"])
    @permission_required("incident.edit")
    def edit_incident(iid):
        inc = S.get_incident(iid) or abort(404)
        if request.method == "POST":
            v, err = parse_report(request.form, inc)
            if not err:
                # if the arrival was recorded, a corrected alarm time also corrects the response time
                resp = S.minutes_between(v["alarm_at"], inc["arrived_at"]) if inc["arrived_at"] else inc["response_min"]
                execute("""UPDATE incidents SET alarm_at=?,municipality=?,barangay=?,address=?,type=?,severity=?,cause=?,injured=?,
                    fatalities=?,damage_php=?,notes=?,lat=?,lng=?,alarm_level=?,response_min=? WHERE id=?""",
                        (v["alarm_at"], v["municipality"], v["barangay"], v["address"], v["type"], v["severity"], v["cause"],
                         v["injured"], v["fatalities"], v["damage_php"], v["notes"] or "No additional notes.", v["lat"], v["lng"],
                         v["alarm_level"], resp, inc["pk"]))
                S.log(f"Edited report {iid}", current_user()["name"])
                flash(f"Report {iid} updated.", "success")
                return redirect(url_for("incident_detail", iid=iid))
            return render_form(inc, err)
        return render_form(inc)

    @app.post("/incidents/<iid>/delete")
    @permission_required("incident.delete")
    def delete_incident(iid):
        inc = S.get_incident(iid) or abort(404)
        S.delete_incident(inc["pk"], current_user()["name"])
        flash(f"Report {iid} deleted.", "success")
        return redirect(url_for("incidents"))

    @app.route("/incidents/<iid>")
    @login_required
    def incident_detail(iid):
        inc = S.get_incident(iid) or abort(404)
        rec = S.recommend(inc) if inc["status"] == "Open" else None
        assigned = S.assigned_units(inc) if inc["status"] == "Dispatched" else []
        return render_template("incident_detail.html", i=inc, rec=rec, assigned=assigned, steps=S.timeline(inc),
                               risk_colors=C.RISK_COLORS)

    @app.post("/incidents/<iid>/dispatch")
    @permission_required("incident.dispatch")
    def dispatch_incident(iid):
        inc = S.get_incident(iid) or abort(404)
        try:
            d = S.dispatch(inc["pk"], request.form.getlist("unit_id", type=int), current_user()["name"],
                           station_id=request.form.get("station_id", type=int))
            where = d["lead"]["name"] if d["stations"] == 1 else f"{d['stations']} stations"
            flash(f"{d['count']} unit(s) from {where} dispatched to {iid}. First arrival ETA {d['eta']} min.", "success")
        except ValueError as e:
            flash(str(e), "error")
        return redirect(url_for("incident_detail", iid=iid))

    @app.post("/incidents/<iid>/arrived")
    @permission_required("incident.dispatch")
    def incident_arrived(iid):
        inc = S.get_incident(iid) or abort(404)
        try:
            resp = S.mark_arrived(inc["pk"], current_user()["name"])
            flash(f"Arrival recorded for {iid}. Response time {S.fmt_minutes(resp)}.", "success")
        except ValueError as e:
            flash(str(e), "error")
        return redirect(url_for("incident_detail", iid=iid))

    @app.post("/incidents/<iid>/fire-out")
    @permission_required("incident.dispatch")
    def incident_fire_out(iid):
        inc = S.get_incident(iid) or abort(404)
        try:
            S.fire_out(inc["pk"], current_user()["name"])
            flash(f"Fire out at {iid}. Report resolved and units returned to their stations.", "success")
        except ValueError as e:
            flash(str(e), "error")
        return redirect(url_for("incident_detail", iid=iid))

    @app.post("/incidents/<iid>/status")
    @permission_required("incident.dispatch")
    def incident_status(iid):
        inc = S.get_incident(iid) or abort(404)
        try:
            S.set_status(inc["pk"], request.form.get("status"), current_user()["name"])
            flash(f"{iid} marked as {request.form['status']}. Units returned to their stations.", "success")
        except ValueError as e:
            flash(str(e), "error")
        return redirect(url_for("incident_detail", iid=iid))
