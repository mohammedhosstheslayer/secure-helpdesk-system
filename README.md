# Helpdesk Ticket System

A web-based support ticket management system built with Flask. Users can create and track support tickets; admins can triage, update, and close them.

- **Live application:** <https://helpdesk-ticket-system-kncm.onrender.com/>
- **Source code:** <https://github.com/mohammedhosstheslayer/secure-helpdesk-system>

The live app uses free hosting, so the first visit after a quiet period can take about a minute to load.

---

## Features

- **Role-based accounts** — separate Admin and User roles with distinct dashboards
- **Ticket management** — create, update, delete, and comment on tickets
- **Category filtering** — users can filter their own tickets by category
- **Status at a glance** — users can see, but not change, the status of each ticket
- **Ticket statuses** — Open, In Progress or Closed. New user tickets start as Open; only admins can change the status, and they can choose any of the three at any time
- **CSRF protection** — every form is protected by Flask-WTF globally
- **Input validation** — server-side validation on all forms with inline error messages
- **Structured logging** — console and rotating file logs with security-event tagging; control characters are escaped and exception messages are left out
- **Custom error pages** — Bootstrap-styled 400 / 403 / 404 / 500 pages
- **Modular structure** — Flask Blueprints for auth, admin, user, and main routes, with ticket operations in a shared service
- **Automated tests** — 368 pytest tests covering auth, access control, CRUD, validation, logging, database setup, and security
- **CI pipeline** — GitHub Actions runs the full test suite on every push and PR
- **Docker support** — production container using Gunicorn

---

## Using the App

**Ordinary users:** choose **Register → User** and create an account, then sign in through **Login → User**. From the dashboard you can create tickets, filter them by category, edit or delete your own tickets, add remarks and see each ticket's status.

**Administrators:** sign in through **Login → Admin**. The admin dashboard shows every ticket and lets you change its details or status, add remarks and delete it. An admin account cannot sign in through the user login page, or the other way round.

**Creating an admin account:** **Register → Admin** asks for the private code set in `ADMIN_REGISTRATION_CODE`. If no code is set, admin registration is disabled. When running the app locally, choose your own code in `.env`.

**Assessment access:** login details for a demonstration administrator can be provided privately through the university submission if required. They are not published here.

For step-by-step instructions, see the [user manual](docs/USER_MANUAL.md).

---

## Security Features

| OWASP Category | Implementation |
|---|---|
| A01 Broken Access Control | `@admin_required` / `@user_required` decorators on every protected route; ownership check before any cross-user ticket operation |
| A02 Cryptographic Failures | Passwords hashed with Werkzeug's `generate_password_hash` (scrypt, with a random salt for each password); never stored or logged in plain text |
| A05 Security Misconfiguration | All config loaded from environment variables via `config.py`; `debug=False` in production; `SESSION_COOKIE_HTTPONLY=True`, `SESSION_COOKIE_SAMESITE=Lax`; HTTPS-only session cookies configurable via `SESSION_COOKIE_SECURE` |
| A07 Identification and Authentication Failures | Minimum 8-character password with uppercase, lowercase, digit, and special character enforced by a WTForms validator; admin registration gated behind `ADMIN_REGISTRATION_CODE`; failed login attempts logged with IP |
| CSRF | `CSRFProtect(app)` applied globally — every POST without a valid token returns 400 |

---

## Project Structure

```
secure-helpdesk-system/
├── app.py                  # Application factory (create_app) and flask commands
├── config.py               # Config loaded from environment variables
├── models.py               # SQLAlchemy models (User, Ticket, Comment, Category)
├── forms.py                # WTForms form classes and validators
├── init_categories.py      # Older category script, replaced by flask setup-db
├── routes/
│   ├── main.py             # Home, choose_role, dashboard redirect
│   ├── auth.py             # Login, register, logout (admin + user)
│   ├── admin.py            # Admin dashboard and ticket management
│   └── user.py             # User dashboard and ticket management
├── services/
│   └── tickets.py          # Ticket operations shared by the user and admin routes
├── utils/
│   ├── db_setup.py         # Database creation and upgrades (flask setup-db)
│   ├── logging_config.py   # Rotating file + console logging setup
│   └── security.py         # @admin_required / @user_required decorators
├── templates/              # Jinja2 HTML templates (Bootstrap 5)
├── static/css/
│   └── dashboard.css       # Dashboard colours
├── tests/                  # Pytest suite; conftest.py holds the fixtures and TestingConfig
├── migrations/             # Flask-Migrate (Alembic) migration scripts
├── docs/                   # Assessment documents
├── logs/                   # Runtime log files (git-ignored, directory tracked)
├── .github/workflows/
│   └── tests.yml           # GitHub Actions CI
├── render.yaml             # Render Blueprint used for the live deployment
├── RENDER_DEPLOYMENT.md    # Render and Neon deployment guide
├── SECURITY_EVIDENCE.md    # Security controls and how to demonstrate them
├── Dockerfile
├── .dockerignore
├── requirements.txt
├── pytest.ini
└── .env.example
```

---

## Prerequisites

- Python 3.10 or later (tested with Python 3.12)
- pip
- Git

---

## Local Setup (without Docker)

### 1. Clone the repository

```bash
git clone https://github.com/mohammedhosstheslayer/secure-helpdesk-system.git
cd secure-helpdesk-system
```

### 2. Create and activate a virtual environment

```bash
# Windows (PowerShell)
python -m venv venv
.\venv\Scripts\Activate.ps1

# macOS / Linux
python3 -m venv venv
source venv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Create your environment file

```bash
# Windows
copy .env.example .env

# macOS / Linux
cp .env.example .env
```

Edit `.env` and set a strong `SECRET_KEY` and an `ADMIN_REGISTRATION_CODE`. See the [Environment Variables](#environment-variables) section below.

### 5. Set up the database

```bash
flask setup-db
```

This creates the tables and adds the default categories. Starting the app no longer does either. The command is safe to run again.

### 6. Start the development server

```bash
python app.py
```

The app is now running at `http://127.0.0.1:5000`.

---

## Upgrading an Existing Database

1. Stop the app.
2. Back up the database. For SQLite, copy the file (by default `instance/support.db`). For PostgreSQL, use `pg_dump`.
3. Run `flask setup-db`. If the tables need changing, it stops and asks you to confirm the backup by running `flask setup-db --backed-up`.
4. Start the app and check that existing users can log in and see their tickets and comments.

Setup recognises databases made by earlier versions of this app. If the tables do not match a known version, it reports the differences and changes nothing.

> Run only one copy of `flask setup-db` at a time. Do not use `flask db downgrade` on real data: going back more than one version removes a column.

---

## Environment Variables

Copy `.env.example` to `.env` and fill in the values. Never commit `.env` to version control.

| Variable | Required | Default | Description |
|---|---|---|---|
| `SECRET_KEY` | **Yes** | `change-me-before-deploying` | Flask session signing key. Use a long random string (e.g. `python -c "import secrets; print(secrets.token_hex(32))"`) |
| `DATABASE_URL` | No | `sqlite:///support.db` | SQLAlchemy connection string. Use a PostgreSQL URL in production; `postgres://` and `postgresql://` both work |
| `ADMIN_REGISTRATION_CODE` | Recommended | *(empty — disabled)* | Secret code required to register an admin account. Leave empty to block admin self-registration entirely |
| `SESSION_COOKIE_SECURE` | Prod only | `false` | Set to `true` when serving over HTTPS to prevent session cookies being sent over plain HTTP |
| `LOG_DIR` | No | `logs/` in the project folder | Folder for `helpdesk.log`. See [Logging](#logging) |
| `FLASK_DEBUG` | No | `0` | Set to `1` for Werkzeug debugger in development. **Never set to 1 in production** |

---

## Logging

Every event is written on one line to the console and to `helpdesk.log` in `LOG_DIR`. The file is replaced at 1 MB and five older files are kept. If the file cannot be opened, the app logs a warning and continues with the console only.

- **Errors** are recorded by type, database error code, file, line and function. Exception messages and source code are left out because they can contain private data. To see the full message, reproduce the problem locally with made-up data and `FLASK_DEBUG=1`.
- **Security events** include usernames and IP addresses, so restrict access to the logs.
- **Deployed apps should use the console output as the main log** (`docker logs`, or the host's log viewer). Python's rotating log files are not safe when several processes share them, and the Docker image runs two Gunicorn workers, so entries can be lost from `helpdesk.log`. Files inside a container can also disappear when it is replaced.

---

## Running Tests

Tests use temporary SQLite databases and made-up credentials, set before the app is imported. They do not read your `.env` file or open the database it points to.

```bash
# Run all 368 tests
python -m pytest

# Verbose output (shows each test name)
pytest -v

# With coverage report
pytest --cov=. --cov-report=term-missing

# Run a single test file
pytest tests/test_auth.py -v
```

All 368 tests passed when last run locally, on Windows with Python 3.12. Test logs go to a temporary folder that is deleted afterwards, not to `logs/`.

### What is tested

| File | Tests | Coverage |
|---|---|---|
| `test_auth.py` | User/admin registration, login, wrong credentials, wrong role, logout | Auth routes, form validators |
| `test_access.py` | Unauthenticated redirects, role blocks (403), cross-user ticket attacks | `@admin_required`, `@user_required`, ownership checks |
| `test_tickets.py` | Create, update, delete, comment for both roles; status-change ignored for users | CRUD routes, DB writes |
| `test_validation.py` | Invalid email, weak passwords (4 variants), short or blank title/description, invalid status, separate admin edits | WTForms validators, server-side whitelist |
| `test_dashboard.py` | Status display, category filter, invalid filter values, ticket privacy | User and admin dashboards |
| `test_logging.py` | One line per event, escaped input, safe error details, console fallback, separate test logs | `utils/logging_config.py`, 500 handler |
| `test_database_setup.py` | New databases, upgrades that keep existing records, refusal of unknown databases, PostgreSQL driver | Migrations, `flask setup-db` |
| `test_deployment_config.py` | Free Render service, external database, setup before Gunicorn, no committed database passwords | `render.yaml`, deployment guides |
| `test_errors.py` | 404 page, 403 page, CSRF rejection (400), admin registration disabled | Error handlers, `CSRFProtect` |
| `test_security_headers.py` | Security headers on normal and error pages | `set_security_headers` in `app.py` |
| `test_ticket_service.py` | Rejected updates, including blank text, leave the ticket unchanged; new ticket defaults | `services/tickets.py` |
| `test_database.py` | Storage and retrieval, foreign keys, deletion of a ticket's comments, dropped connections | Models, database settings |
| `test_db_failures.py` | Failed saves are rolled back, with no private values in the logs | Ticket and registration error handling |
| `test_startup.py` | Test isolation, default categories, demo data | App startup, `flask seed-demo-data` |

---

## CI with GitHub Actions

The workflow at `.github/workflows/tests.yml` runs automatically on every push and pull request.

**What it does:**

1. Checks out the repository
2. Sets up Python 3.12 with pip caching
3. Installs all dependencies from `requirements.txt`
4. Runs `pytest --cov=. --cov-report=term-missing --cov-report=xml`
5. Uploads `coverage.xml` as a downloadable artifact (retained for 7 days)

**Environment variables in CI** are safe dummy values. `tests/conftest.py` replaces the secret key, admin code and database address with test values, so no real secrets are needed.

**Viewing results:** Go to your GitHub repository → **Actions** tab → click the latest run → expand "Run pytest with coverage" to see the test results and the coverage table.

---

## Docker

### Build the image

```bash
docker build -t helpdesk-app .
```

### Run the container

```bash
docker run -d \
  --name helpdesk \
  -p 8000:8000 \
  -e SECRET_KEY="your-long-random-secret-key" \
  -e ADMIN_REGISTRATION_CODE="your-admin-code" \
  -e DATABASE_URL="sqlite:////app/instance/support.db" \
  -v helpdesk-data:/app/instance \
  helpdesk-app
```

The app is now running at `http://localhost:8000`.

| Flag | Purpose |
|---|---|
| `-e SECRET_KEY=...` | Required — Flask session signing key |
| `-e ADMIN_REGISTRATION_CODE=...` | Code to gate admin self-registration |
| `-e DATABASE_URL=sqlite:////app/instance/support.db` | Stores the database inside the mounted volume |
| `-v helpdesk-data:/app/instance` | Named volume so the database survives container restarts |

The container runs `flask setup-db` before starting Gunicorn. If setup fails, the container stops and the reason appears in `docker logs helpdesk`.

### View logs

```bash
docker logs -f helpdesk
```

### Stop and remove

```bash
docker stop helpdesk && docker rm helpdesk
```

---

## Deployment

The live app is at <https://helpdesk-ticket-system-kncm.onrender.com/>. It has two parts:

| Part | Service | Region |
|---|---|---|
| Flask app, run by Gunicorn | [Render](https://render.com) Free web service | Frankfurt |
| PostgreSQL database | [Neon](https://neon.com) Free, outside Render | London |

Render's own files are temporary, so all records are kept in Neon. They remain when the web service restarts.

### Render Blueprint

[`render.yaml`](render.yaml) defines the web service. It uses Render's Python runtime, not the Dockerfile:

- **Build:** `pip install -r requirements.txt`
- **Start:** `flask setup-db && gunicorn app:app`, so the database is ready before the app accepts requests
- **Entered privately in Render:** `DATABASE_URL` and `ADMIN_REGISTRATION_CODE`
- **Generated by Render:** `SECRET_KEY`

See [RENDER_DEPLOYMENT.md](RENDER_DEPLOYMENT.md) for the full steps, backups and the free plans' limits.

### Important production settings

| Setting | Value | Why |
|---|---|---|
| `SECRET_KEY` | Long random string | Prevents session forgery |
| `SESSION_COOKIE_SECURE` | `true` | Ensures cookies are only sent over HTTPS |
| `FLASK_DEBUG` | `0` (or unset) | Prevents the debugger PIN from being exposed |
| `ADMIN_REGISTRATION_CODE` | A secret string | Controls who can create admin accounts |
| Database | PostgreSQL (not SQLite) | SQLite is single-file; not suitable for multi-worker or multi-instance deployments |

### SQLite vs PostgreSQL

This app defaults to SQLite, which is fine for local development and single-instance Docker deployments with one or two Gunicorn workers. For production on Render or any platform with multiple workers or auto-scaling, switch to PostgreSQL:

```
DATABASE_URL=postgresql://user:password@host:5432/dbname?sslmode=require
```

The PostgreSQL driver is already in `requirements.txt`, and no application code changes are needed.

---

## Demo / Sample Data

The `flask seed-demo-data` command creates clearly labelled demo accounts, tickets, and comments so the app can be demonstrated without manual data entry. It is **idempotent** — running it a second time prints a notice and changes nothing.

### What it creates

| Type | Records |
|---|---|
| Users | `demo_admin` (Admin), `demo_user1` (User), `demo_user2` (User) |
| Tickets | 4 tickets across Hardware, Network, Account, and Software categories |
| Comments | 3 admin comments on the tickets |

All tickets are prefixed `[DEMO]` so they are easy to identify and delete.

### Demo credentials

Passwords are **generated randomly at runtime** using Python's `secrets` module. They are printed once to the terminal when the command runs and are never stored in source code, configuration files, or logs. Copy them from the terminal output before proceeding.

> Delete or change the demo accounts before using this as a real system.

### Run locally (against local SQLite)

```bash
# Run `flask setup-db` first, so that the tables and categories exist.
flask seed-demo-data
```

### Run against the production PostgreSQL database

Because Render's free tier does not provide shell access, run the command locally while pointing at the production database:

1. In the Neon Console, copy the project's direct connection string.
2. In a terminal in the project folder, set it for that window only and run the command. For example, in Windows PowerShell:
   ```powershell
   $env:DATABASE_URL = Read-Host "Direct Neon connection string"
   flask seed-demo-data
   ```
3. Save the generated passwords somewhere private, then close the window.

> Never commit a production `DATABASE_URL` to version control.
