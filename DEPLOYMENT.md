# Deployment notes

The built-in `flask run` / `python app.py` server is for development. For a real deployment:

## 1. Production server
- **Windows:** `pip install waitress` then `waitress-serve --listen=0.0.0.0:8000 wsgi:app`
- **Linux:** `pip install gunicorn` then `gunicorn -w 2 -b 0.0.0.0:8000 wsgi:app`
- **Docker:** `docker build -t bfp-camsur .` then `docker run -p 8000:8000 -v bfp-data:/app/instance -e BFP_SECRET_KEY=<long random value> bfp-camsur`

## 2. Required settings (environment variables)
| Variable | Purpose |
|---|---|
| `BFP_SECRET_KEY` | Signs login sessions. Set a long random value (`python -c "import secrets; print(secrets.token_hex(32))"`); keep it secret. |
| `BFP_HTTPS=1` | Marks cookies Secure. Set it when the site is served over HTTPS. |
| `BFP_DEMO_MODE=0` | Stops showing password-reset links on screen. Connect an email service before disabling. |
| `BFP_DATABASE` | Optional path to the SQLite file (default `instance/bfp.db`). |

## 3. HTTPS
Put a reverse proxy (nginx, Caddy or IIS) in front of the app and use a TLS certificate. Never expose the app over plain HTTP.

## 4. Data and backups
- Data is stored in the SQLite file `instance/bfp.db`. Back it up regularly by copying the file while the app is idle.
- For many simultaneous users or several servers, move to PostgreSQL (the SQL in `bfp/` is standard and isolated in `db.py` and `services.py`).

## 5. Before real use
1. Replace the demo accounts in `bfp/seed.py` with real users (or add a user-invite flow) and delete the demo data.
2. Connect email so password-reset links are sent instead of displayed.
3. Replace the straight-line distance estimate with a road-routing service and real station coordinates.
4. Review the risk formula weights and thresholds (`bfp/services.py`) with BFP planners.
5. Run `python -m pytest -q` after every change.
