# Deploying to Render

This guide deploys the Helpdesk Ticket System using two free services:

| Part | Service | Region |
|---|---|---|
| Flask web app | [Render](https://render.com) Free web service, defined in `render.yaml` | Frankfurt (`frankfurt`) |
| PostgreSQL database | [Neon](https://neon.com) Free plan, created separately | AWS London (`eu-west-2`) |

The live app is at <https://helpdesk-ticket-system-kncm.onrender.com/>.

Render has no London region, so the web service uses Frankfurt, the nearest one available.

The database is kept outside Render because Render's own free databases expire after 30 days. Render-managed PostgreSQL and Supabase are not used.

---

## Prerequisites

- The repository must be pushed to GitHub (or GitLab).
- A Render account — sign up free at [render.com](https://render.com).
- A Neon account on the Free plan — sign up at [neon.com](https://neon.com).
- **Before deploying**, decide on an `ADMIN_REGISTRATION_CODE`. This is the secret your admins will type when creating their accounts. Keep it offline or in a password manager — it is never committed to the repository.

---

## Prepare the Neon database

1. In the Neon Console, open the project on the **Free** plan in **AWS Europe (London)**. If there isn't one yet, create it with those settings.
2. Click **Connect**.
3. Turn **off** the **Connection pooling** toggle, which is on by default. This changes the string from the pooled address to the direct one.
4. Check the host name: a direct address does **not** contain `-pooler`.
5. Copy the string and keep it in a password manager. It has this form:
   ```
   postgresql://USER:PASSWORD@HOST/DATABASE?sslmode=require&channel_binding=require
   ```

Keep everything after the `?`, because it makes the connection encrypted. The direct connection is used because the app and its migrations share one setting, and Neon advises against running migrations or `pg_dump` through its pooler.

> **The connection string contains the database password.** Enter it yourself, only in Render's private environment settings (see Step 3). Never put it in `render.yaml` or any other file in the repository, a screenshot, your report or a chat. If it is exposed, reset the password in Neon and update `DATABASE_URL` in Render.

---

## Method A — Blueprint deploy via render.yaml (recommended)

This approach uses `render.yaml` to provision everything automatically.

### Step 1 — Push the repository to GitHub

```bash
git add .
git commit -m "Add Render deployment files"
git push origin main
```

### Step 2 — Create a new Blueprint on Render

1. Log in to Render → click **New** → **Blueprint**.
2. Connect your GitHub account if prompted.
3. Select your repository.
4. Render reads `render.yaml` and shows that it will create one free **Web Service** (`helpdesk-ticket-system`). It should not list a database. If it does, stop and check that you are using the latest `render.yaml`.
5. Enter the private values described in Step 3, then apply the Blueprint.

### Step 3 — Set the private values

`render.yaml` marks two values as `sync: false`, so they are never stored in the repository. Render asks for them when you first create the Blueprint:

| Key | Value |
|---|---|
| `DATABASE_URL` | Your direct Neon connection string |
| `ADMIN_REGISTRATION_CODE` | Your chosen secret |

To change them later, or if you were not asked, go to your **Web Service** → **Environment**, edit the value and save it with a redeploy. Render ignores `sync: false` entries when it updates an existing Blueprint, so add them there yourself.

> `SECRET_KEY` is generated automatically by Render (`generateValue: true`). You do not need to set it.

### Step 4 — Wait for the deploy to finish

Render will:
1. Install Python dependencies (`pip install -r requirements.txt`)
2. Set up the database (`flask setup-db`)
3. Start Gunicorn (`gunicorn app:app`)

Watch the deploy log in the Render dashboard. A successful deploy includes:

```
Database is ready.
[INFO] Listening at: http://0.0.0.0:10000
```

### Step 5 — Check the database setup

There is nothing to run by hand. The start command runs `flask setup-db` once, before any Gunicorn worker starts. It creates or updates the tables and adds the default categories. If it fails, the web service does not start and the reason appears in the deploy log.

This is part of the start command because Render's free plan has no [Shell access](https://render.com/docs/free) and no [pre-deploy command](https://render.com/docs/deploys).

---

## Method B — Manual dashboard setup (no render.yaml)

If you prefer to configure everything through the Render UI:

1. **New → Web Service** → connect your GitHub repo.
2. Set **Runtime** to `Python 3`.
3. Set **Build Command**:
   ```
   pip install -r requirements.txt
   ```
4. Set **Start Command**:
   ```
   flask setup-db && gunicorn app:app
   ```
5. Set **Region** to **Frankfurt** and **Instance Type** to **Free**. A service's region cannot be changed after it is created.
6. Under **Environment Variables**, add:

   | Key | Value |
   |---|---|
   | `FLASK_APP` | `app` |
   | `SECRET_KEY` | *(generate: click "Generate" in the Render UI)* |
   | `ADMIN_REGISTRATION_CODE` | *(your chosen secret)* |
   | `SESSION_COOKIE_SECURE` | `true` |
   | `FLASK_DEBUG` | `0` |
   | `DATABASE_URL` | *(your direct Neon connection string)* |

7. Click **Deploy Web Service**.

The start command sets up the database, so nothing else needs to be run.

---

## Environment variable reference

| Variable | Where set | Required | Description |
|---|---|---|---|
| `FLASK_APP` | render.yaml / dashboard | Yes | Tells `flask setup-db` where the app is |
| `SECRET_KEY` | Auto-generated by Render | **Yes** | Flask session signing key — must be long and random |
| `ADMIN_REGISTRATION_CODE` | Dashboard only | Recommended | Secret code required to register admin accounts. Leave empty to disable admin self-registration. |
| `SESSION_COOKIE_SECURE` | render.yaml | Yes (on Render) | `true` — Render serves over HTTPS, so session cookies must be HTTPS-only |
| `FLASK_DEBUG` | render.yaml | Yes | `0` — debugger must be off in production |
| `DATABASE_URL` | Dashboard only | **Yes** | Direct Neon connection string, including `sslmode=require`. Without it the app would use a temporary SQLite file |

---

## Database notes

### Why PostgreSQL and not SQLite?

Render's filesystem is **ephemeral** — any file written to disk (including `support.db`) is lost when the service restarts, redeploys or spins down. The Neon database is separate, so its records remain.

SQLAlchemy uses the driver appropriate for the URL scheme automatically:
- `sqlite:///...` → SQLite (local dev)
- `postgresql://...` → PostgreSQL (production)

`config.py` selects the installed PostgreSQL driver for `postgres://` and `postgresql://` URLs and keeps the rest of the address unchanged, including `sslmode`.

### Migrations

New migrations are applied by `flask setup-db` when the service next starts. If existing tables need changing, setup stops until you confirm a backup:

1. [Back up the database](#backups).
2. In the same terminal, run `flask setup-db --backed-up`.
3. Redeploy the service, then close the terminal so that the connection string is forgotten.

> Setup is not protected against two deployments running it at the same moment. Let one deployment finish before starting another.

### Backups

Export the demonstration data before a presentation, before any migration and before marking. You need PostgreSQL's `pg_dump` tool, in the same major version as the Neon database or newer.

```powershell
# Windows PowerShell. The value lasts only until this window is closed.
$env:DATABASE_URL = Read-Host "Direct Neon connection string"
pg_dump --format=custom --file=helpdesk-backup.dump $env:DATABASE_URL
```

Keep the backup file outside the repository, because it contains account details and password hashes. Neon's own restore history on the Free plan covers up to 6 hours, so it does not replace a backup.

### Free plan limits

Checked on 30 December 2026. Both providers can change their plans, so check [Render](https://render.com/docs/free) and [Neon](https://neon.com/docs/introduction/plans) again before you deploy.

| Service | Limit | Effect |
|---|---|---|
| Render | Stops after 15 minutes without visitors | The next visit takes about a minute to load |
| Render | 750 running hours per month for each workspace | Free services are suspended until the next month |
| Render | May restart a free service at any time | A short interruption; records in Neon remain |
| Neon | Database sleeps after 5 minutes without use | A short delay on the next request |
| Neon | 100 compute-hours per month, 1 GB of storage and 5 GB of outgoing data for each project | The database can become unavailable until the limit resets or the plan is upgraded |

Neon Free has no 30-day expiry, but neither service promises permanent availability. Open the app a few minutes before a demonstration, and check it again shortly before marking.

---

## Verification checklist

After deployment, test the following in the browser at <https://helpdesk-ticket-system-kncm.onrender.com/>, or at your own Render URL if you deploy another copy:

| Test | Expected result |
|---|---|
| Visit `/` | Home page loads with Login and Register buttons |
| Register a User account | Redirected to User Login page with success flash |
| Log in as User | User Dashboard shown |
| Navigate to `/admin/dashboard` while logged in as User | 403 Access Denied page |
| Navigate to `/this-does-not-exist` | 404 Page Not Found page |
| Register an Admin account | Requires `ADMIN_REGISTRATION_CODE` to succeed |
| Log in as Admin | Admin Dashboard shown with all tickets visible |
| Check response headers via `curl -I https://helpdesk-ticket-system-kncm.onrender.com/` | `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, `Content-Security-Policy` all present |
| Check Render logs | `[AUTH]`, `[TICKET]` events visible in the Render log stream |
| Create a ticket and a comment, then use **Manual Deploy** to restart the service and log in again | The account, ticket, status and comment are still there |
| Leave the app idle for 20 minutes, then open it | It loads after a delay of about a minute, without an error page |

---

## Common issues

| Symptom | Likely cause | Fix |
|---|---|---|
| Service stops with "The database does not match a known version" | The tables were not made by this app, or are incomplete | Nothing was changed. Check that `DATABASE_URL` is correct |
| Service stops with "This database needs an upgrade" | A new migration is waiting | Follow [Migrations](#migrations) |
| Service stops with an `OperationalError` about the connection | `DATABASE_URL` is wrong, incomplete or out of date | Copy the direct connection string from Neon again |
| Registered accounts disappear after a restart | `DATABASE_URL` is not set, so a temporary SQLite file is being used | Set it in the Environment tab and redeploy |
| "Admin registration is disabled" | `ADMIN_REGISTRATION_CODE` is empty | Set it in Environment tab and redeploy |
| Static files / Bootstrap not loading | CSP issue | Check browser console; Bootstrap loads from `cdn.jsdelivr.net` which is whitelisted |
| App shows Render's default error page | Gunicorn failed to start | Check the deploy log for a Python import error |
