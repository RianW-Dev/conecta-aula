# DEPLOY.md

Deployment notes for conecta-aula

This file documents recommended environment variables and commands to run the app in production-like environments.

## Required environment variables
- `SECRET_KEY` — A strong, random secret used by Flask. Example value: `$(python -c "import secrets; print(secrets.token_hex(32))")`
- `RATELIMIT_STORAGE_URL` — Storage backend for Flask-Limiter. In production use Redis. Example: `redis://:password@redis-host:6379/0`.
- `FLASK_ENV` — Use `production` in production. For local testing you may use `development`.
- `SESSION_COOKIE_SECURE` — Should be `True` in production (requires HTTPS). In code this is `app.config['SESSION_COOKIE_SECURE'] = True` when `FLASK_ENV=production`.

Optional / recommended
- `EMAIL_HOST` / `EMAIL_PORT` / `EMAIL_USERNAME` / `EMAIL_PASSWORD` — SMTP settings used for password-reset emails or notifications.

## Running Redis (local / testing)
If you want to test the rate-limiter backed by Redis locally, the simplest is to run Redis via Docker:

```powershell
# Run a Redis container (no password, for local testing only)
docker run -d --name redis-local -p 6379:6379 redis:7

# Example RATELIMIT_STORAGE_URL value for the app (PowerShell)
$env:RATELIMIT_STORAGE_URL = 'redis://localhost:6379/0'
```

If you use a managed Redis service, set `RATELIMIT_STORAGE_URL` to the provided URL (include password if required):
```
redis://:mypassword@redis.example.com:6379/0
```

## Example: Set env vars and run app (PowerShell)
```powershell
# Activate virtualenv
.\venv\Scripts\Activate

# Install requirements
python -m pip install -r requirements.txt

# Set required env vars (example values)
$env:SECRET_KEY = 'replace-with-strong-secret'
$env:RATELIMIT_STORAGE_URL = 'redis://localhost:6379/0'
$env:FLASK_ENV = 'development' # or 'production'

# Run the app
python -m flask run
# or directly (the repository's app.py supports running with python app.py)
python app.py
```

Notes:
- When `RATELIMIT_STORAGE_URL` is not set, the app falls back to in-memory limiter (not suitable for production).
- Always set `SESSION_COOKIE_SECURE = True` in production and serve the app over HTTPS.

## Production recommendations
- Use a proper secrets manager / environment configuration to store `SECRET_KEY` and any SMTP/Redis credentials.
- Use Redis or another shared storage backend for Flask-Limiter so rate limits are consistent across instances.
- Front the app with a reverse proxy (nginx, load balancer, or platform-provided TLS) to terminate TLS/HTTPS.
- Use process managers (systemd, gunicorn, or platform service) to run the Flask app in production; do not use the built-in Flask dev server in production.
- For email, use a transactional email provider (SendGrid, Mailgun, Amazon SES) and store credentials as env vars.

## Database
- The app uses SQLite by default (`teachers.db`). For production, consider a managed database (Postgres/MySQL) and update `SQLALCHEMY_DATABASE_URI` accordingly.
- If you switch to a different DB, migrate schema using a proper migration tool (Alembic / Flask-Migrate).

## Security checklist
- Set `SESSION_COOKIE_SECURE = True` and ensure HTTPS is used.
- Ensure `SECRET_KEY` is stable (not dynamically generated each start) and kept secret.
- Configure `RATELIMIT_STORAGE_URL` to point to Redis in production.
- Remove or restrict any public information that could assist attackers (we removed admin panel hints from the public `como_funciona` page).
- Validate and scan any uploaded files; the app already checks PDF header and size, but consider additional virus scanning for production.

## If you want me to commit this file
I can add `DEPLOY.md` to git and push it for you — tell me to `commita` (commit + push) or I can just leave the file for you to review and commit locally.
