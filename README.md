# VolunteerConnect – Live Shift Planner

A real-time volunteer coordination web application built with **Python**, **Django**, **Bootstrap 5**, **SQLite** (local development), **PostgreSQL** (production on Render), and **AJAX polling** for live dashboard and shift vacancy updates.

---

## Key Features

- **4 Role-Based Access Levels (Server-Side Enforced)**:
  - **Volunteer**: Register, log in, browse live shift vacancies, sign up for shifts, cancel registrations, view personal schedule, and read announcements.
  - **Organizer**: Create, edit, and delete events and shifts, set shift capacities, view volunteer rosters, and publish announcements.
  - **Zone Lead**: View assigned operational zone(s), view volunteers in the zone, monitor zone shifts, and mark volunteer attendance (`Present` / `Absent`).
  - **Administrator**: Manage user accounts and assign roles, manage zones, oversee all events/shifts/attendance, and inspect full system audit history.
- **Transactional Conflict & Capacity Protection**:
  - Uses `django.db.transaction.atomic()`, row locking (`select_for_update()` + atomic shift version locking), and partial `UniqueConstraint` to block duplicate signups, overlapping time windows, and capacity oversubscription even under simultaneous requests.
- **Live Dashboard & Two-Browser Sync**:
  - Polls `/dashboard/api/live-stats/` and `/volunteers/api/shifts/` every 5 seconds.
  - Updates all 6 KPI cards, upcoming shifts, recent registrations, announcements, and Chart.js visualizations.
  - Displays the last successful sync timestamp and shows a **Live updates paused / stale data** warning banner if polling fails.
- **Immutable Audit History**:
  - Records actor, action type, timestamp, old state, new state, and `ACCEPTED` / `REJECTED` outcome for important state changes and unauthorized access attempts.

---

## Project Folder Structure

```text
volunteerconnect/
├── volunteerconnect/       # Django project settings, root URLs, WSGI/ASGI
├── accounts/               # Custom User (4 roles), AuditLog, auth, dashboards, user management
│   └── management/commands/seed_data.py
├── events/                 # Zone, Event, and Shift models, forms, and management views
├── volunteers/             # Signup model, transactional registration services, schedule views
├── attendance/             # Attendance model and Zone Lead attendance marking views
├── announcements/          # Announcement model and Organizer/Admin publishing views
├── templates/              # Bootstrap 5 HTML templates for all 16+ pages
├── static/
│   ├── css/style.css       # Custom blue/purple/green/white theme styles
│   ├── js/live_dashboard.js# AJAX polling, Chart.js updates, stale-data alert handling
│   └── images/logo.svg     # VolunteerConnect brand icon
├── manage.py
├── requirements.txt
├── build.sh                # Render build & migration script
├── render.yaml             # Render Blueprint (Web Service + PostgreSQL)
├── .env.example
├── .gitignore
└── README.md
```

---

## Demo Accounts (`seed_data`)

Run `python manage.py seed_data` to create sample zones, events, shifts, signups, attendance records, announcements, and demo accounts (password for all demo accounts: `DemoPass123!`):

| Role | Username | Password |
| :--- | :--- | :--- |
| Administrator | `admin_demo` | `DemoPass123!` |
| Organizer | `organizer_demo` | `DemoPass123!` |
| Zone Lead (North & East) | `lead_north` | `DemoPass123!` |
| Zone Lead (South) | `lead_south` | `DemoPass123!` |
| Volunteer | `vol_alice` | `DemoPass123!` |
| Volunteer | `vol_bob` | `DemoPass123!` |

---

## Local Setup & Running in VS Code

1. **Open the folder in VS Code**:
   - Open `volunteerconnect` as your workspace folder in VS Code.
2. **Create and activate a virtual environment** (recommended):
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```
3. **Create `.env` (optional for local SQLite)**:
   ```powershell
   Copy-Item .env.example .env
   ```
4. **Apply database migrations and seed demo data**:
   ```powershell
   python manage.py migrate
   python manage.py seed_data
   ```
5. **Run the automated test suite**:
   ```powershell
   python manage.py test -v 2
   ```
6. **Start the local development server**:
   ```powershell
   python manage.py runserver
   ```
   Open http://127.0.0.1:8000/ in your browser.

### Two-Browser Live Update Demo
1. Open **Browser 1** (e.g., Edge/Chrome normal window), sign in as `organizer_demo`, and open **Main Dashboard** (`/dashboard/`).
2. Open **Browser 2** (e.g., Incognito window), sign in as `vol_alice`, and go to **Available Shifts** (`/volunteers/shifts/`).
3. Register or cancel a shift in Browser 2 — within 5 seconds, Browser 1's KPI vacancy count, upcoming shifts table, charts, and recent registrations update automatically with a fresh timestamp.

---

## Uploading to GitHub

```powershell
git init
git add .
git commit -m "Initial commit: VolunteerConnect Live Shift Planner"
git branch -M main
git remote add origin https://github.com/<your-username>/volunteerconnect.git
git push -u origin main
```

---

## Deploying to Render (with Persistent PostgreSQL)

This repository includes `render.yaml` and `build.sh` for one-click Blueprint deployment on Render:

1. Push your repository to **GitHub** (ensure `.env` and `db.sqlite3` are NOT committed — `.gitignore` excludes them).
2. Log in to **Render** (https://render.com) and click **New +** -> **Blueprint**.
3. Connect your GitHub repository containing `render.yaml`.
4. Render will automatically provision:
   - A managed **PostgreSQL** database (`volunteerconnect-db`) so all data persists across deployments.
   - A Python **Web Service** (`volunteerconnect`) running `./build.sh` (`pip install`, `collectstatic`, `migrate`, and initial `seed_data`) and starting with `gunicorn volunteerconnect.wsgi:application`.
5. Wait for the first deploy to finish, then open the `.onrender.com` URL provided by Render.
6. *(Recommended after first deploy)*: Set `SEED_DEMO_DATA` to `false` in the Render Dashboard Environment tab if you do not want demo records re-checked on future deploys.
