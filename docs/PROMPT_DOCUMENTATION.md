# BFP CAMSUR – Prompt Documentation

**Project:** BFP CAMSUR – Emergency Resource Decision Support System
**Client / agency:** Bureau of Fire Protection – Camarines Sur
**Date prepared:** November 27, 2026
**Developed with:** Claude (Anthropic) as an AI coding assistant, directed through the prompts recorded below.
**Stack:** Python 3.11+, Flask, Jinja2, plain CSS, Chart.js, Leaflet.js (OpenStreetMap tiles)

This document records the prompts used to turn the high-fidelity Figma design into a working Python web
front end, what each prompt asked for, and what it produced. User messages are quoted exactly as typed.

---

## 1. Source design

Ten Figma screenshots were supplied as the visual specification. They are stored in `docs/figma-designs/`.

| # | File | Screen |
|---|------|--------|
| 01 | `01-login.png` | Login |
| 02 | `02-dashboard.png` | Dashboard |
| 03 | `03-map-view.png` | Map View |
| 04 | `04-incident-reports-older-version.png` | Incident Reports (older version, red "BFP" logo – reference only) |
| 05 | `05-incident-reports.png` | Incident Reports |
| 06 | `06-risk-assessment.png` | Risk Assessment |
| 07 | `07-emergency-resources.png` | Emergency Resources |
| 08 | `08-settings-profile.png` | Settings – Profile |
| 09 | `09-user-roles.png` | Settings – User Roles |
| 10 | `10-admin.png` | Settings – Administration |

---

## 2. Prompt log (in order)

| # | Prompt (as typed) | Purpose | Result |
|---|-------------------|---------|--------|
| 1 | "can you make a promt for this high fi figma so that i can put ity to python front end" (+ 10 screenshots) | Create a reusable master prompt for an AI coding tool | Master prompt (Section 3) with tech stack, design tokens, layout, pages, routes and consistency rules |
| 2 | "can you make the promt so that iwill promt it here im using vscode" | Adapt the prompt for VS Code with phased building | Phase-based prompt plus folder setup and follow-up prompts |
| 3 | "can you make a promt for that" | Shorter, standalone Phase 1 prompt | Phase 1 prompt (Section 4) |
| 4 | Phase 1 prompt pasted into the chat | Build Phase 1 | Project skeleton, design tokens, base layout, sidebar, top bar, login, empty dashboard |
| 5 | "can you make a step by step" | How to run the project in VS Code | Step-by-step run guide |
| 6 | "why it doesnt have a pictuew" / "why the image is not loading" | Explain placeholder images and troubleshoot loading | Image replacement instructions and checklist |
| 7 | "i need the graph can you add it" | Phase 2 – Dashboard chart | KPI cards, Incidents by Municipality bar chart (Chart.js), Recent Incidents table |
| 8 | "can you add the code nalang" | Provide the code to paste instead of a zip | File-by-file code for Phase 2 |
| 9 | "build the all phase with zip file with all working buttons and same as my figma" | Build every remaining page with working features | Incident Reports, Risk Assessment, Map View, Emergency Resources, Settings, User Roles, Admin |
| 10 | "can you edit it so that i can put it to the website" (+ seal image) | Prepare the seal image for the website | Transparent background, cropped, resized |
| 11 | "can you add this and the login should have specific user and if the username entered is worng you can sign it in and fix the the overall make it proffesional type website without changing the layout or the design put it on zip" (+ emblem and login photo) | Add real images, real login, and professional polish | Emblem and background applied, three accounts, lockout, CSRF protection, error pages |
| 12 | "IS THIS AUTO SAVE?" | Clarify saving behaviour | Explanation of editor auto-save vs. in-memory site data |
| 13 | "can you make the incident report like you the one will put just for the show so that if my prof i have something to show" | Keep demo data after restart | Changes saved to `instance/state.json` |
| 14 | "can you make the buttons enhance just paste the code and show me how to change" (+ screenshot) | Improve sidebar buttons | Paste-in CSS for hover, active and focus states, plus a change guide |
| 15 | "can you add delete button so that if the user of the webiste wront type it has a button so he can chabge" | Let users correct mistakes | Edit report and Delete report (with confirmation) |
| 16 | "containing the project files and documentation of the prompts used can you make this one" | Package everything | This document and the final zip |
| 17 | "i have a idea can you make the risk asessment like this" (+ screenshot of a consolidated report page) | Redesign Risk Assessment as a report builder | Report parameters panel, live report preview, CSV export and print layout; earlier charts kept on a "Risk overview" tab |
| 18 | "make the numbers follow the data ... decision support ... security and structure" (list of improvements) | Final-presentation upgrade | Calculated KPIs, recommended station and dispatch, explained risk formula, richer reports, CSV export, role-based access, password reset/change, SQLite, modular code, automated tests, demo banner, dismissible messages, loading states, sidebar styling, contrast fixes |

---

## 3. Prompt 1–2 – Master prompt (summary)

The master prompt instructed the AI to act as a senior full-stack developer and build a pixel-faithful
Python front end from the screenshots. Its main sections were:

- **Tech stack:** Flask + Jinja2 templates with a base layout and macros; plain CSS with CSS variables;
  Inter font; Chart.js; Leaflet.js; mock data in `data.py`.
- **Design tokens:** navy `#1B2A4E` (sidebar, primary buttons), active nav `#2C3F6B`, page background
  `#F3F6FB`, white cards with 12 px radius, risk pills (High `#FBE9EC/#B3263E`, Medium `#FDF0D5/#8A5A00`,
  Low `#E6F3EA/#2E7D4F`), chart colours (`#B94352`, `#A87614`, `#2D7D4F`).
- **Shared layout:** fixed navy sidebar with seal, nav items and user block; white top bar with breadcrumb,
  bell and user menu.
- **Pages and routes:** `/login`, `/dashboard`, `/map`, `/incidents`, `/risk-assessment`, `/resources`,
  `/settings`, `/settings/roles`, `/settings/admin`, each described with its exact content.
- **Consistency rules:** use the seal logo (not the red "BFP" square); the user title is always
  "Station Commander"; ignore the stray character in "Mark Lim".
- **Working process:** build in phases and stop after each phase for review.

---

## 4. Prompt 3–4 – Phase 1 prompt (full text)

```
You are a senior full-stack developer working in my VS Code workspace.

PROJECT
"BFP CAMSUR – Emergency Resource Decision Support System", a Bureau of Fire Protection portal for Camarines Sur. The hi-fi Figma screenshots are in /design. Open and study ALL of them before writing code.

TASK: PHASE 1 ONLY
Set up the project, shared layout, and login. Do not build the other pages yet.

STACK
- Python 3.11+, Flask + Jinja2, plain CSS with CSS variables, Inter font (Google Fonts)
- No heavy UI framework
- Structure: app.py, data.py, requirements.txt, templates/ (base.html, macros.html, partials/), static/css/, static/js/, static/img/

DESIGN TOKENS (verify against the screenshots)
- Navy #1B2A4E (sidebar, primary buttons); active nav #2C3F6B, rounded
- Page bg #F3F6FB; cards white, 12px radius, soft shadow, 24px padding
- Headings navy, secondary text #6B7280
- Risk pills: High #FBE9EC/#B3263E, Medium #FDF0D5/#8A5A00, Low #E6F3EA/#2E7D4F
- Status pills: bg #E8EEF6, dark text
- Inputs and secondary buttons: white, 1px light-gray border, 8px radius

BUILD
1. Virtual environment setup commands and requirements.txt (Flask only).
2. static/css/styles.css with the tokens above as CSS variables, plus base styles for cards, buttons, inputs, and pills.
3. templates/macros.html with: risk_pill, status_pill, kpi_card, page_header.
4. templates/base.html with:
   - Fixed navy left sidebar (~225px): seal logo, "BFP CAMSUR", subtitle "Emergency Resource Decision Support System", nav items with icons (Dashboard, Map View, Incident Reports, Risk Assessment, Emergency Resources, Settings), and a bottom user block (avatar, Cmdr. Maria Santos, Station Commander, Naga City Fire Station, "128 incidents • 7 open reports")
   - White top bar: breadcrumb "Camarines Sur / {Page}", bell icon, user dropdown with avatar, name, role, and chevron
   - {% block content %}; the active nav item is set from the current route
5. /login page matching design/01-login.png (full-bleed photo with navy overlay, "OPERATIONS PORTAL" label, headline "Fire safety. Coordinated response.", white login card, "Forgot Password?" link, "Authorized personnel access" footer). Use a placeholder image if I haven't added the photo.
6. Simple session-based fake login: any non-empty username and password works, it redirects to /dashboard, and all other routes require login. Add /logout.
7. An empty /dashboard that extends base.html and shows only the page header ("Dashboard" and "Operational overview • Jan–Nov 2026").

RULES
- Use the seal logo, not the red "BFP" square logo.
- The user title is always "Station Commander".
- Match the screenshots exactly in spacing, font sizes, and colors.
- Don't invent features that aren't in the screenshots.

WHEN DONE
1. Summarize the design system you extracted (colors, fonts, spacing) in a few lines.
2. Give me the exact commands to run it (venv, install, flask run).
3. Stop and wait for me to say "next".
```

---

## 5. Prompts 7–16 – Follow-up prompts (as typed)

**Prompt 7 – Dashboard chart**
> i need the graph can you add it

**Prompt 9 – All remaining pages**
> build the all phase with zip file with all working buttons and same as my figma

**Prompt 11 – Real images, real login, professional polish**
> can you add this and the login should have specific user and if the username entered is worng you can sign it in and fix the the overall make it proffesional type website without changing the layout or the design put it on zip

**Prompt 13 – Keep demo data**
> can you make the incident report like you the one will put just for the show so that if my prof i have something to show

**Prompt 14 – Sidebar buttons**
> can you make the buttons enhance just paste the code and show me how to change

**Prompt 15 – Edit and delete**
> can you add delete button so that if the user of the webiste wront type it has a button so he can chabge

**Prompt 16 – Packaging**
> containing the project files and documentation of the prompts used can you make this one

---

## 6. What was built

| Phase | Page | Key features |
|-------|------|--------------|
| 1 | Layout and Login | Sidebar, top bar, breadcrumb, notifications, user menu, session login |
| 2 | Dashboard | KPI cards, Incidents by Municipality bar chart, Recent Incidents table |
| 3 | Incident Reports | Search, date range, severity/status filters, sortable columns, pagination (7 per page), New Report, View, Edit, Delete |
| 4 | Risk Assessment | Consolidated report builder (report type, date range and municipality filters, live preview, CSV export, print layout) plus a Risk overview tab with KPIs, bars, monthly trend chart and priorities table |
| 5 | Map View | Leaflet map, incident markers, risk zones, station/resource/hydrant layers, layer toggles, Selected Area card, search |
| 6 | Emergency Resources | Fire Stations / Equipment / Personnel tabs, municipality filter, search, sort, details dialog, warning state |
| 7 | Settings, User Roles, Administration | Profile form with PH mobile validation, role changes, add/suspend/remove users, account actions with disabled-state rules, admin activity log |

**Data consistency with the Figma design:** 128 incidents (50 / 34 / 26 / 18 by municipality), 7 open reports,
incident types 41 / 34 / 29 / 24, monthly trend 8, 9, 12, 10, 11, 13, 15, 10, 12, 14, 14, and 24 active users.

---

## 7. Security and quality measures

- Login accepts only defined accounts; passwords are stored as PBKDF2 hashes; generic error message.
- Five failed attempts lock a username for five minutes; suspended users cannot sign in.
- CSRF protection on all forms and API calls; POST-only logout; safe post-login redirects.
- HttpOnly, SameSite session cookies; no-store caching on signed-in pages; CSP and clickjacking headers.
- Users cannot suspend or remove their own account; duplicate user emails are rejected.
- Styled 400/404/405/500 error pages.
- Data is stored in a SQLite database (`instance/bfp.db`) so it survives restarts; `flask --app app reset-demo` restores the demo data.
- Role-based access: Report Encoders cannot open user management; only commanders and administrators can delete reports and manage users. Passwords can be changed or reset.
- 34 automated tests cover login, lockout, access control, dispatch logic, calculated numbers, exports and validation.

**Testing:** every route and every user action (login, wrong login, lockout, CSRF rejection, create/edit/delete
report, user management, persistence across restarts) was exercised with Flask's test client. Visual accuracy
against the Figma screens should be confirmed in a browser.

---

## 8. Running the project

```
cd bfp-camsure-final-web
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
flask run
```
Open http://127.0.0.1:5000

| Username | Password | Role |
|----------|----------|------|
| `msantos` | `Camsur@2026` | Station Commander |
| `jramirez` | `Dispatch@2026` | Dispatcher |
| `mlim` | `Admin@2026` | System Administrator |

## 9. Known limitations

- SQLite suits a demonstration or a single server; PostgreSQL is the next step for many users.
- Accounts are demo accounts defined in `data.py`.
- The map, charts and fonts need an internet connection (Leaflet, Chart.js, OpenStreetMap, Google Fonts).
- The BFP emblem file supplied is 50 px, so it appears slightly soft on high-resolution screens.
