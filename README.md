# BuildHub

Web-based renovation project management for homeowners and small contractors.
Phase 1 (Project Development 1): **Account Feature** — registration, login/logout,
role-based dashboards (Homeowner / Contractor), and user profile.

**Stack:** Django (templates for the frontend) + PostgreSQL / Supabase.

## Quick start (development, no PostgreSQL needed)

The included `.env` has `USE_SQLITE=True`, so you can run the app right away:

```bash
python -m venv venv
venv\Scripts\activate          # macOS / Linux: source venv/bin/activate
pip install -r requirements.txt
python manage.py makemigrations accounts projects
python manage.py migrate
python manage.py runserver
```

Open http://127.0.0.1:8000/. **SQLite is for development only.** The final
submission must use PostgreSQL / Supabase: set `USE_SQLITE=False` in `.env`,
fill in the `DB_*` values, and run `python manage.py migrate` again.

## Setup (PostgreSQL / Supabase)

1. Create and activate a virtual environment, then install the packages:

   ```bash
   python -m venv venv
   venv\Scripts\activate          # Windows
   source venv/bin/activate       # macOS / Linux
   pip install -r requirements.txt
   ```

2. Copy `.env.example` to `.env` and fill in your secret key and database
   credentials (local PostgreSQL, or the connection details from your Supabase
   project; use `DB_SSLMODE=require` for Supabase). **Never commit `.env`.**

3. Create the database tables and run the server:

   ```bash
   python manage.py makemigrations accounts projects
   python manage.py migrate
   python manage.py runserver
   ```

4. Open http://127.0.0.1:8000/ and register a Homeowner and a Contractor account.
   (Optional) create an admin for `/admin/` with `python manage.py createsuperuser`.

## Run the tests

The test runner creates a temporary test database, so your PostgreSQL user needs
permission to create databases.

```bash
python manage.py test accounts
```

## Pages

| URL | Who | What |
| --- | --- | --- |
| `/register/` | Anyone | Create an account (choose Homeowner or Contractor) |
| `/login/` | Anyone | Log in |
| `/logout/` | Logged in (POST) | End the session |
| `/dashboard/` | Logged in | Redirects to the dashboard for your role |
| `/dashboard/homeowner/` | Homeowners only | Homeowner dashboard |
| `/dashboard/contractor/` | Contractors only | Contractor dashboard |
| `/profile/` | Logged in | View your own profile |
| `/profile/edit/` | Logged in | Edit your own profile (name, email, contact number, photo) |
| `/projects/` | Logged in | Homeowners: own projects. Contractors: assigned projects (read-only) |
| `/projects/new/` | Homeowners only | Create a renovation project |
| `/projects/<id>/` | Owner or assigned contractor | Project details |
| `/projects/<id>/edit/` | Owner only | Update a project |
| `/projects/<id>/delete/` | Owner only | Delete a project (confirmation page) |
| `/projects/budget/` | Owner or assigned contractor | View total budgets and recorded expenses |
| `/projects/<id>/budget/` | Owner or assigned contractor | Record and delete project expenses |
| `/projects/materials/` | Owner or assigned contractor | View projects available for materials tracking |
| `/projects/<id>/materials/` | Owner or assigned contractor | Add materials, update purchase status, and delete materials |
| `/projects/progress/` | Owner or assigned contractor | View project completion percentages |
| `/projects/<id>/progress/` | Owner or assigned contractor | Update project status and manage tasks/milestones |

## Deployment

**Deployment Link:** https://buildhub-bullo-0uts.onrender.com

Test accounts:

| Role | Username | Password |
| --- | --- | --- |
| Homeowner | `demo_homeowner` | `BuildHubTest#2026` |
| Contractor | `demo_contractor` | `BuildHubTest#2026` |

Deployment steps followed:

1. Created a hosted PostgreSQL database in Supabase and selected transaction pooler port `6543`.
2. Created a Render Web Service from the repository using `render.yaml`.
3. Configured `DJANGO_SECRET_KEY`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT`, and `DB_SSLMODE` as Render environment variables.
4. Set `DJANGO_DEBUG=False`, HTTPS cookie settings, `DJANGO_ALLOWED_HOSTS`, and `DJANGO_CSRF_TRUSTED_ORIGINS` for the Render domain.
5. Render runs `build.sh` to install dependencies, collect static files with WhiteNoise, and apply migrations.
6. Gunicorn starts the Django WSGI application instead of Django's development server.
7. Before submission, verify the public URL, HTTPS response, login, core project features, migration state, static assets, and custom 404 page in an incognito browser.

### Production email and profile-photo storage

Password-reset messages use SMTP in production (local development continues to
print email to the console). In Render, set `DJANGO_EMAIL_HOST`,
`DJANGO_EMAIL_HOST_USER`, `DJANGO_EMAIL_HOST_PASSWORD`, and
`DJANGO_DEFAULT_FROM_EMAIL` to the values supplied by your SMTP provider.
`DJANGO_EMAIL_PORT` defaults to `587` and `DJANGO_EMAIL_USE_TLS` to `True`.
Keep provider credentials in Render environment variables, not in this
repository. Until SMTP is configured, password-reset emails cannot be delivered.

Static files continue to use WhiteNoise. To make profile photos persistent,
create a private bucket in Supabase Storage and enable S3 access in the Supabase
Storage settings. Add all five `DJANGO_STORAGE_*` variables in Render:

| Variable | Value |
| --- | --- |
| `DJANGO_STORAGE_BUCKET` | The bucket name |
| `DJANGO_STORAGE_ENDPOINT_URL` | The S3 endpoint shown in Supabase (typically `https://<project-ref>.storage.supabase.co/storage/v1/s3`) |
| `DJANGO_STORAGE_ACCESS_KEY_ID` | Supabase server-side S3 access key |
| `DJANGO_STORAGE_SECRET_ACCESS_KEY` | Matching S3 secret key |
| `DJANGO_STORAGE_REGION` | The region shown in Supabase S3 settings |

These S3 keys have broad storage permissions; keep them only in Render's
environment and never expose them in browser code. Storage remains local during
development unless all five variables are set. A partial configuration causes
Django startup to fail with the missing variable names rather than silently
falling back to ephemeral storage. Existing uploaded files are not copied
automatically; re-upload or migrate them when switching storage backends.
