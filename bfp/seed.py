"""Demo data loaded the first time the app runs. All records are fictional."""
import math
import random
from datetime import datetime, timedelta

from . import constants as C

# Demo account passwords are stored as PBKDF2 hashes (see README for the demo logins).
ACCOUNT_HASHES = {'msantos': 'pbkdf2:sha256:1000000$FPHw8WACeFNbBGqc$5154b964e2c85f8ca153c85fee6a5b95df069f0c93c48950572a18db31bbf578', 'jramirez': 'pbkdf2:sha256:1000000$nkI2hBbZWUQnrJM9$5e28682cc762ae9aad90aa9b58834e35226b668f8f410b939c48cb4c2795f635', 'lbautista': 'pbkdf2:sha256:1000000$C00hlQX5Yc4FBVyF$586a0d3a3d964b82a4a0483e2c959aee323c1ab30f12470560e3b4ceefb748d7', 'mlim': 'pbkdf2:sha256:1000000$BBDr4YGrUGZ5fCp1$6a83000d808007408479b16b57f2e26ef081581d2e2a075deecf48ad97e14efd'}

ACCOUNT_USER_IDS = {"msantos": 1, "jramirez": 2, "lbautista": 5, "mlim": 8}
FT, AMB, WT, RU = "Fire Truck", "Ambulance", "Water Tanker", "Rescue Unit"


def barangay_coords(muni, name):
    """Approximate demo coordinates for a barangay (deterministic offset around the town center)."""
    r = random.Random(f"{muni}/{name}")
    lat, lng = C.MUNI_CENTERS[muni]
    return round(lat + r.uniform(-.022, .022), 5), round(lng + r.uniform(-.022, .022), 5)


def _users(rnd):
    given = [("Maria Santos", "Station Commander", "Naga City Fire Station", "Active"),
             ("Jose Ramirez", "Dispatcher", "Provincial Operations Center", "Active"),
             ("Ana Villanueva", "Fire Investigator", "Pili Fire Station", "Active"),
             ("Pedro Reyes", "Station Commander", "Iriga Fire Station", "Active"),
             ("Liza Bautista", "Report Encoder", "Tigaon Fire Station", "Active"),
             ("Carlo Mendoza", "Dispatcher", "Provincial Operations Center", "Suspended"),
             ("Rhea Dizon", "Provincial Administrator", "Provincial Office", "Active"),
             ("Mark Lim", "System Administrator", "IT Unit", "Active")]
    firsts = ["Ramon", "Elena", "Jun", "Carmela", "Dante", "Marites", "Noel", "Grace", "Allan", "Joy", "Rico",
              "Tessa", "Vic", "Lorna", "Ben", "Nina", "Oscar"]
    lasts = ["Aquino", "Flores", "Garcia", "Lopez", "Navarro", "Ocampo", "Pascual", "Rivera", "Salazar", "Tan",
             "Uy", "Valdez", "Yap", "Zamora", "Bernal", "Castro", "Delos Reyes"]
    extra = [(f"{f} {l}", rnd.choice(C.ROLES), rnd.choice(C.STATION_OPTIONS), "Active") for f, l in zip(firsts, lasts)]
    tail = [("Paolo Garcia", "Report Encoder", "Naga City Fire Station", "Invited"),
            ("Celine Torres", "Dispatcher", "Pili Fire Station", "Invited"),
            ("Miguel Ramos", "Report Encoder", "Iriga Fire Station", "Invited"),
            ("Antonio Cruz", "Fire Investigator", "Tigaon Fire Station", "Locked"),
            ("Grace Navarro", "Report Encoder", "Naga City Fire Station", "Locked")]
    out = []
    for i, (n, r, s, st) in enumerate(given + extra + tail, 1):
        a, b = n.lower().split()[0], n.lower().split()[-1].replace(" ", "")
        phone = f"09{rnd.randint(10, 99)} {rnd.randint(100, 999)} {rnd.randint(1000, 9999)}"
        out.append((i, n, f"{a[0]}.{b}@bfp.gov.ph", r, r, s, st, phone))
    out[0] = (1, "Maria Santos", "m.santos@bfp.gov.ph", "Station Commander", "Station Commander",
              "Naga City Fire Station", "Active", "0917 123 4567")
    return out


def _incidents(rnd):
    first = [(128, (11, 25, 9, 10), "Naga City", "High Risk", "Dispatched"),
             (127, (11, 25, 8, 42), "Pili", "Medium Risk", "Open"),
             (126, (11, 25, 8, 15), "Iriga", "Low Risk", "Resolved"),
             (125, (11, 24, 18, 50), "Tigaon", "Medium Risk", "Open"),
             (124, (11, 24, 16, 25), "Naga City", "High Risk", "Dispatched"),
             (123, (11, 24, 14, 5), "Pili", "Low Risk", "Resolved"),
             (122, (11, 24, 10, 40), "Iriga", "Medium Risk", "Open")]
    counts = {11: 7, 10: 14, 9: 12, 8: 10, 7: 15, 6: 13, 5: 11, 4: 10, 3: 12, 2: 9, 1: 8}
    stamps = []
    for m in range(11, 0, -1):
        ms = [datetime(2026, m, rnd.randint(1, 23 if m == 11 else 28), rnd.randint(6, 22),
                       rnd.choice(range(0, 60, 5))) for _ in range(counts[m])]
        stamps += sorted(ms, reverse=True)
    munis = ["Naga City"] * 48 + ["Pili"] * 32 + ["Iriga"] * 24 + ["Tigaon"] * 17
    rnd.shuffle(munis)
    types = ["Structure Fire"] * 41 + ["Grass Fire"] * 34 + ["Electrical Fire"] * 29 + ["Other"] * 24
    rnd.shuffle(types)
    rows = [(n, datetime(2026, mo, d, h, mi), mu, risk, st) for n, (mo, d, h, mi), mu, risk, st in first]
    for k, ts in enumerate(stamps):
        num, mu = 121 - k, munis[k]
        base = {"Naga City": "High Risk", "Pili": "Medium Risk", "Iriga": "Medium Risk", "Tigaon": "Low Risk"}[mu]
        risk = base if rnd.random() < .7 else rnd.choice(C.RISKS)
        rows.append((num, ts, mu, risk, "Open" if num >= 118 else "Resolved"))
    out = []
    for idx, (num, ts, mu, risk, st) in enumerate(rows):
        t = types[idx]
        weights = [max(1, 6 - i) for i in range(len(C.BARANGAYS[mu]))]
        brgy = rnd.choices(C.BARANGAYS[mu], weights)[0]
        lat, lng = barangay_coords(mu, brgy)
        lat, lng = round(lat + rnd.uniform(-.004, .004), 5), round(lng + rnd.uniform(-.004, .004), 5)
        cause = {"Electrical Fire": "Electrical short circuit", "Grass Fire": "Grass / waste burning"}.get(t) or \
            rnd.choice(["Cooking / LPG", "Unattended open flame", "Faulty appliance", "Cigarette / smoking",
                        "Arson (suspected)", "Under investigation"])
        big = t == "Structure Fire" and risk != "Low Risk"
        injured = rnd.choices([0, 1, 2, 3], [60, 25, 10, 5] if big else [92, 6, 2, 0])[0]
        fatal = 1 if big and risk == "High Risk" and rnd.random() < .06 else 0
        lo, hi = {"Structure Fire": (80, 4500), "Grass Fire": (0, 40), "Electrical Fire": (30, 700), "Other": (5, 250)}[t]
        damage = int(round(rnd.uniform(lo, hi), -1)) * 1000
        addr = f"{rnd.randint(1, 120)} {rnd.choice(['Rizal St.', 'Mabini St.', 'Magsaysay Ave.', 'Del Pilar St.', 'Purok 3', 'Purok 5'])}"
        out.append(dict(id=num, dt=ts, muni=mu, brgy=brgy, addr=addr, type=t, risk=risk, status=st, cause=cause,
                        injured=injured, fatal=fatal, damage=damage, lat=lat, lng=lng))
    # response times (minutes): realistic spread, adjusted so the average is 12 min
    done = [o for o in out if o["status"] != "Open"]
    vals = [min(26, max(5, rnd.gauss(12, 3.5))) for _ in done]
    shift = 12 - sum(vals) / len(vals)
    for o, v in zip(done, vals):
        o["resp"] = round(min(28, max(4, v + shift)), 1)
    return out


def _alarm_level(r, o):
    """Bigger alarms for serious structure fires; most other incidents stay at 1st Alarm."""
    if o["type"] == "Structure Fire" and o["risk"] == "High Risk":
        return r.choices(["1st Alarm", "2nd Alarm", "3rd Alarm", "Task Force Alpha"], [3, 4, 2, 1])[0]
    if o["type"] == "Structure Fire" and o["risk"] == "Medium Risk":
        return r.choices(["1st Alarm", "2nd Alarm"], [3, 1])[0]
    return "1st Alarm"


def seed(con):
    rnd = random.Random(7)
    stations = [("Naga City Fire Station", "Naga City", 22), ("Pili Fire Station", "Pili", 10),
                ("Iriga Fire Station", "Iriga", 0), ("Tigaon Fire Station", "Tigaon", 6)]
    for i, (n, m, p) in enumerate(stations, 1):
        la, ln = C.MUNI_CENTERS[m]
        con.execute("INSERT INTO stations(id,name,municipality,lat,lng,personnel) VALUES(?,?,?,?,?,?)", (i, n, m, la, ln, p))
    plan = {1: {FT: 2, AMB: 1, WT: 2, RU: 2}, 2: {FT: 2, AMB: 1, WT: 2, RU: 1},
            3: {FT: 2, AMB: 1, WT: 1, RU: 1}, 4: {FT: 1, AMB: 1, WT: 2, RU: 2}}
    uid = 0
    for sid, kinds in plan.items():
        for kind, n in kinds.items():
            for k in range(1, n + 1):
                uid += 1
                con.execute("INSERT INTO units(id,station_id,kind,label) VALUES(?,?,?,?)", (uid, sid, kind, f"{kind} {k}"))

    for u in _users(random.Random(3)):
        con.execute("INSERT INTO users(id,name,email,role,title,station,status,phone) VALUES(?,?,?,?,?,?,?,?)", u)
    for name, h in ACCOUNT_HASHES.items():
        con.execute("INSERT INTO accounts(username,user_id,password_hash) VALUES(?,?,?)", (name, ACCOUNT_USER_IDS[name], h))

    muni_station = {m: i for i, (_, m, _) in enumerate(stations, 1)}
    extra = random.Random(11)   # separate generator, so the numbers above stay the same
    for o in _incidents(rnd):
        station = muni_station[o["muni"]] if o["status"] != "Open" else None
        resp = o.get("resp")
        responders = f"{stations[station - 1][0]}: Fire Truck 1" if station else None
        disp = (o["dt"] + timedelta(minutes=3)).isoformat(timespec="minutes") if station else None
        alarm_level = _alarm_level(extra, o)
        # Timeline: arrival = alarm + response time; fire out some time later. INC-128 is still on the way.
        arrived = o["dt"] + timedelta(minutes=resp) if resp and o["id"] != 128 else None
        fire_out = arrived + timedelta(minutes=extra.randint(15, 110)) if arrived and o["status"] == "Resolved" else None
        con.execute("""INSERT INTO incidents(id,alarm_at,municipality,barangay,address,type,severity,status,cause,injured,
            fatalities,damage_php,notes,lat,lng,station_id,dispatched_at,eta_min,response_min,responders,created_by,
            alarm_level,arrived_at,fire_out_at)
            VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (o["id"], o["dt"].isoformat(timespec="minutes"), o["muni"], o["brgy"], o["addr"], o["type"], o["risk"],
             o["status"], o["cause"], o["injured"], o["fatal"], o["damage"],
             f"{o['type']} reported in Brgy. {o['brgy']}, {o['muni']}.", o["lat"], o["lng"], station, disp,
             round(resp) if resp else None, resp, responders, "Seed data", alarm_level,
             arrived.isoformat(timespec="seconds") if arrived else None,
             fire_out.isoformat(timespec="minutes") if fire_out else None))
    # two incidents are still being responded to: their units are out
    deployed = {128: [(1, "Fire Truck 1"), (1, "Ambulance 1")], 124: [(1, "Fire Truck 2")]}
    for inc_id, units in deployed.items():
        for sid, label in units:
            con.execute("UPDATE units SET status='Deployed', incident_id=? WHERE station_id=? AND label=?", (inc_id, sid, label))
        names = ", ".join(l for _, l in units)
        con.execute("UPDATE incidents SET responders=? WHERE id=?", (f"Naga City Fire Station: {names}", inc_id))

    log = [("2026-11-25 09:14", "Rhea Dizon", "Reviewed role permissions"),
           ("2026-11-25 09:10", "Mark Lim", "Sent a password reset to Antonio Cruz"),
           ("2026-11-25 09:05", "Maria Santos", "Updated official contact details"),
           ("2026-11-25 09:00", "Rhea Dizon", "Invited Celine Torres"),
           ("2026-11-25 08:52", "Mark Lim", "Reviewed failed sign-in attempts")]
    for ts, who, text in reversed(log):
        con.execute("INSERT INTO activity(ts,who,text) VALUES(?,?,?)", (ts, who, text))
