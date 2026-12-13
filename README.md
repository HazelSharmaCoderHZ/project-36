# Vibly — Project 36

**Share better. Connect smarter.**

Vibly is the provisional working product name for **Project 36 — Large-Scale Social Media Sentiment and Opinion Mining**, an academic project. Commercial name clearance is pending.

Vibly is an Instagram-inspired social platform with a clean white interface and `#635BDB` accent. The product direction includes image posts, profiles, likes, comments, follows, and user search. BeforePost and CommentPilot are planned AI differentiators. The current frontend contains an authenticated social UI preview with fictional posts; the backend provides session authentication and SQLite persistence. Social publishing, discovery, AI inference, and password recovery are not implemented.

## Constraints

- Budget ₹0; no paid APIs or services
- 30 days at 90 minutes per day (45 hours total), sole developer
- Windows, 16 GB RAM, Intel UHD Graphics 620; CPU-first ML
- No Hadoop

## Requirements

- Windows 10 or 11, PowerShell
- Node.js 20.19+ or 22.12+ and npm
- Python 3.11+

## Setup

From the project directory:

```powershell
cd C:\Users\Dell\Documents\project-36
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r backend\requirements.txt
npm install
```

If PowerShell blocks activation, invoke `.venv\Scripts\python.exe` directly. Project dependencies are local; no global packages or system settings are required.

## Database setup

SQLite uses SQLAlchemy 2.x and Alembic. The default path is `data/vibly.db`; `DATABASE_PATH` can point to another file. Configure and migrate before starting the API:

```powershell
$env:DATABASE_PATH = "data\vibly.db"
python -m alembic upgrade head
python -m alembic current
```

The migration creates the schema only. It does not create accounts or seed demo content. The default local database currently contains zero users and posts. Frontend sample identities and posts are centralized in `src/brand.js`, are labeled fictional in the UI, and are never sent to or stored by the backend.

## Authentication configuration

### One-time local authentication setup

Create a persistent local environment file and generate a random 48-byte JWT signing secret into it. Run these commands once from the project directory; the secret is written directly to the ignored file and is not printed:

```powershell
Copy-Item backend\.env.example backend\.env
.\.venv\Scripts\python.exe -c "from pathlib import Path; import secrets; p=Path(r'backend\.env'); t=p.read_text(encoding='utf-8-sig'); marker='VIBLY_JWT_SECRET='; assert t.count(marker)==1; p.write_text(t.replace(marker, marker+secrets.token_urlsafe(48), 1), encoding='utf-8')"
```

Keep `backend/.env` private and do not commit or share it. It is ignored by Git. `backend/.env.example` contains placeholders only. Uvicorn loads the local settings from `backend/.env` when started with `--env-file`; the signing secret therefore persists across API restarts. If you intentionally need to rotate it, rerun the one-time setup with a fresh local file; existing sessions will then stop validating.

The local file sets `APP_ENV=development`, `AUTH_COOKIE_SECURE=false` for HTTP localhost, `AUTH_COOKIE_SAMESITE=lax`, and explicit localhost `CORS_ORIGINS`. Production requirements remain strict: `APP_ENV=production` forces Secure cookies, production must set a strong `VIBLY_JWT_SECRET` and explicit trusted `CORS_ORIGINS`, and wildcard origins are rejected. Authentication is never disabled when configuration is missing; requests requiring a session fail with 503 until a valid secret is configured.

Authentication returns a safe user profile and sets a 30-minute JWT session cookie (`HttpOnly`, `SameSite=Lax`; `Secure` is forced in production). A separate CSRF cookie/token is required with the `X-CSRF-Token` header for registration, login, and logout. Credentialed CORS accepts only explicitly configured origins.

Passwords are hashed with Argon2id. Login failures are rate-limited to five requests per source IP per minute in each API process. No password, email, hash, or JWT is returned in the public profile response. Email verification and password recovery are not implemented, and no email delivery service is configured.

## Run locally

For each new local database, run migrations from the project directory:

```powershell
.\.venv\Scripts\python.exe -m alembic upgrade head
```

Start the API in one PowerShell window. The `--env-file` option loads the persistent local secret and other settings on every start:

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000 --env-file backend\.env
```

In another PowerShell window, start the frontend:

```powershell
npm run dev
```

Open <http://127.0.0.1:5173>. Unauthenticated visitors see login or registration. After authentication, the browser restores the account with `GET /api/auth/me`; logout clears the browser's session cookie. For later restarts, use the API command again; do not regenerate the secret unless you intend to invalidate existing sessions.

Auth routes:

- `GET /api/auth/csrf` — issue a CSRF token for a trusted frontend origin
- `POST /api/auth/register`
- `POST /api/auth/login`
- `POST /api/auth/logout`
- `GET /api/auth/me`

Sessions expire after 30 minutes and there is no refresh token. Logout removes the browser cookie; as JWTs are stateless, a separately copied token cannot be revoked and remains usable only until its expiry. Login rate limits are process-local and reset when the API restarts. Use a shared rate-limit store and token revocation if deployment later needs multi-worker enforcement or immediate revocation.

The authenticated feed labels its sample identities and posts as fictional preview data. Search, follow, likes, comments, saving, posting, BeforePost, CommentPilot, and report/block actions are not connected to backend endpoints. No public messaging or user discovery is enabled. Email verification and password recovery are not available.

## Verify

```powershell
python -m pytest
npm run build
git diff --check
```

Backend tests apply migrations to isolated temporary SQLite databases.

## Project areas

- `backend/auth/` — auth routes, request schemas, JWT/password/CSRF helpers
- `backend/database/`, `backend/models/`, `backend/migrations/` — SQLite configuration, models, Alembic
- `src/` — React application, auth pages/client, and centralized fictional preview content
- `public/images/` — original local SVG illustrations
- `tests/` — temporary-database backend tests
- `data/` — ignored local database and datasets
- `docs/` — project notes and asset provenance

See [PROJECT_PROGRESS.md](PROJECT_PROGRESS.md) for actual test results and remaining work.
- `python -m pytest`: **22 passed**. Tests use isolated temporary SQLite databases for migration, persistence, foreign-key enforcement, duplicate relationship rejection, self-follow/self-block rejection, unique username/email constraints, authentication flows, CSRF/CORS, and login rate limiting.
- `npm run build`: **passed** with Vite 7.3.8.
- Starlette TestClient still warns that using httpx with starlette.testclient is deprecated; tests pass.
- Chrome checks exercised registration, login, logout, and session restoration and measured login/register plus feed layouts at 375px, 768px, and 1440px. No horizontal overflow or JavaScript exceptions were observed.
