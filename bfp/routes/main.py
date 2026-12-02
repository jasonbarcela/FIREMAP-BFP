"""Dashboard, map, risk assessment and emergency resources."""
from flask import flash, redirect, render_template, request, url_for

from .. import constants as C
from .. import services as S
from ..security import current_user, login_required, permission_required


def register(app):
    @app.route("/dashboard")
    @login_required
    def dashboard():
        rows, stations = S.incidents(), S.stations_with_units()
        avail, total = S.resource_counts(stations)
        kpis = {"total_incidents": len(rows), "high_risk_areas": S.high_risk_area_count(rows),
                "resources_available": f"{avail}/{total}", "open_reports": sum(r["status"] == "Open" for r in rows)}
        munis = [{"name": m["name"], "incidents": m["incidents"], "risk": m["risk"]} for m in S.municipality_summary(rows, stations)]
        return render_template("dashboard.html", kpis=kpis, municipalities=munis, risk_colors=C.RISK_COLORS, recent=rows[:4],
                               span=S.span_label(rows), today=S.now().strftime("%b %d, %Y"))

    @app.route("/map")
    @login_required
    def map_view():
        rows, stations = S.incidents(), S.stations_with_units()
        pins = [{"id": i["id"], "type": i["type"], "barangay": i["barangay"], "municipality": i["municipality"],
                 "status": i["status"], "risk": i["risk"], "lat": i["lat"], "lng": i["lng"], "when": i["when"],
                 "color": C.RISK_COLORS[i["risk"].split()[0].lower()]} for i in S.active_incidents(rows)]
        sts = [{"name": s["name"], "municipality": s["municipality"], "status": s["status"], "lat": s["lat"], "lng": s["lng"]} for s in stations]
        return render_template("map.html", areas=S.map_areas(rows, stations), stations=sts, hydrants=C.HYDRANTS, pins=pins)

    @app.route("/risk-assessment")
    @login_required
    def risk_assessment():
        rows, stations = S.incidents(), S.stations_with_units()
        munis, types = S.municipality_summary(rows, stations), S.type_counts(rows)
        months, monthly, trend_title = S.monthly_counts(rows)
        total = len(rows)
        avg = S.avg_response(rows)
        records = [{"id": i["id"], "d": i["dt"].strftime("%Y-%m-%d"), "t": i["dt"].strftime("%H:%M"), "m": i["municipality"],
                    "ty": i["type"], "r": i["risk"], "s": i["status"]} for i in rows]
        brgy = S.barangay_scores(rows)
        return render_template(
            "risk.html", tab="overview" if request.args.get("tab") == "overview" else "reports", total=total, munis=munis,
            types=types, monthly=monthly, months=months, trend_title=trend_title, span=S.span_label(rows),
            top=types[0], top_pct=round(types[0]["incidents"] / total * 100) if total else 0,
            records=records, ranges=S.ranges_json(S.date_ranges(rows)), now=S.now().strftime("%Y-%m-%d"),
            municipalities=C.MUNICIPALITIES,
            risk_of={m["name"]: m["level"] for m in munis}, action_of={m["name"]: m["action"] for m in munis},
            avg_response=avg, target=S.TARGET_MIN, hotspots=brgy[:6], high_risk_areas=sum(a["level"] == "High Risk" for a in brgy),
            method={"w": (S.W_FREQ, S.W_SEV, S.W_DELAY), "high": S.HIGH_AT, "medium": S.MEDIUM_AT, "worst": S.WORST_MIN,
                    "speed": S.SPEED_KMH})

    @app.route("/resources")
    @login_required
    def resources():
        rows = S.incidents()
        active = S.active_incidents(rows)
        ref = (S.get_incident(request.args.get("incident")) if request.args.get("incident") else None) or \
              (active[0] if active else (rows[0] if rows else None))
        stations = S.stations_with_units()
        ranked = S.rank_stations(ref["lat"], ref["lng"], stations) if ref else [
            {**s, "km": 0, "eta": 0, "eta_label": "Unavailable" if s["personnel"] == 0 else "n/a"} for s in stations]
        avail, total = S.resource_counts(stations)
        details = [{"name": s["name"], "municipality": s["municipality"], "status": s["status"], "km": s["km"],
                    "eta": s["eta_label"], "personnel": s["personnel"],
                    "units": [{"label": u["label"], "status": u["status"], "incident": u["incident"]} for u in s["units"]]}
                   for s in ranked]
        deployed = sum(s["units_deployed"] for s in stations)
        return render_template("resources.html", stations=ranked, details=details, munis=C.MUNICIPALITIES, ref=ref,
                               choices=(active + [r for r in rows if r not in active])[:15], avail=avail, total=total,
                               deployed=deployed)

    def back_to_resources():
        """Return to the Resources page on the same tab and reference incident."""
        args = {k: request.form.get(k) for k in ("incident", "tab") if request.form.get(k)}
        return redirect(url_for("resources", **args))

    @app.post("/resources/units/<int:uid>/status")
    @permission_required("resources.manage")
    def unit_status(uid):
        status = request.form.get("status", "")
        try:
            u = S.set_unit_status(uid, status, current_user()["name"])
            flash(f"{u['label']} ({u['station']}) is now {status.lower()}.", "success")
        except ValueError as e:
            flash(str(e), "error")
        return back_to_resources()

    @app.post("/resources/stations/<int:sid>/personnel")
    @permission_required("resources.manage")
    def station_personnel(sid):
        try:
            n = int(request.form.get("personnel", "").strip())
        except ValueError:
            n = -1
        try:
            s = S.set_personnel(sid, n, current_user()["name"])
            flash(f"{s['name']}: {n} personnel on duty.", "success")
        except ValueError as e:
            flash(str(e), "error")
        return back_to_resources()
