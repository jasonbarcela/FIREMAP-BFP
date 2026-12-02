# BFP CAMSUR – Emergency Resource Decision Support System

Operations portal for the Bureau of Fire Protection – Camarines Sur (Flask, Jinja2, SQLite).
All data is fictional demonstration data.

## Run
```
python -m venv venv
venv\Scripts\activate          # macOS/Linux: source venv/bin/activate
pip install -r requirements.txt
python app.py
```
Open http://127.0.0.1:5000. The database (`instance/bfp.db`) is created and filled with demo data on first run.

## Demo accounts
| Username    | Password         | Role                 | Can do |
|-------------|------------------|----------------------|--------|
| `msantos`   | `Camsur@2026`    | Station Commander    | Everything, including user management |
| `jramirez`  | `Dispatch@2026`  | Dispatcher           | Create/edit reports, dispatch units |
| `lbautista` | `Encoder@2026`   | Report Encoder       | Create/edit reports only |
| `mlim`      | `Admin@2026`     | System Administrator | Everything |

Only these accounts can sign in. Five failed attempts lock a username for five minutes. Passwords are PBKDF2 hashes.
Forgotten passwords: use **Forgot Password?** on the login page (demo mode shows the reset link on screen).

## How the decision support works
- **Recommended station** (report page): stations are ranked by estimated distance and must have personnel and a free fire truck.
- **Dispatch**: assigns one fire truck (plus an ambulance when free), sets the report to *Dispatched* and updates resources.
  Marking it *Resolved* or cancelling returns the units.
- **Risk levels**: score = 50% frequency + 30% severity + 20% response delay (0–100). High ≥ 70, Medium ≥ 45. The full method and the
  barangay hotspot table are on **Risk Assessment → Risk overview**.
- **Calculated numbers**: total incidents, high-risk areas, available resources, average response time, "last 30 days" counts and the
  map pins all come from the database, so they change when reports are added, edited, dispatched or deleted.

## Project layout
```
app.py, wsgi.py            entry points
bfp/                       application package
  __init__.py              app factory          config.py   settings (environment variables)
  db.py, seed.py           SQLite + demo data   security.py CSRF, headers, role permissions
  services.py              risk scoring, statistics, recommendation, dispatch
  routes/                  auth, main (dashboard/map/risk/resources), incidents, settings, api
templates/, static/        pages, styles and scripts
tests/                     automated tests (pytest)
docs/                      prompt documentation and Figma screens
```

## Tests
```
pip install -r requirements-dev.txt
python -m pytest -q
```

## Reset the demo
Stop the server and run `flask --app app reset-demo` (or delete the `instance` folder).

## Deployment
See `DEPLOYMENT.md`.

## Notes
- The map, charts and fonts load Leaflet, Chart.js, OpenStreetMap map tiles and Google Fonts from the internet.
- Distances use straight-line distance × 1.3 and an assumed 25 km/h response speed; replace with a routing service for real use.
