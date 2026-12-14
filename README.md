# Vibly — Project 36

**Share better. Connect smarter.**

Vibly is the provisional working product name for **Project 36 — Large-Scale Social Media Sentiment and Opinion Mining**, an academic project. Commercial name clearance is pending.

Vibly is an Instagram-inspired social platform with a clean white interface and `#635BDB` accent. The product direction includes image posts, profiles, likes, comments, follows, and user search. BeforePost and CommentPilot are planned AI differentiators. The authenticated frontend has real private image posts and a current-account profile alongside a separate fictional preview mode; the backend provides session authentication and SQLite persistence. Likes, comments, follows, public discovery, AI inference, and password recovery are not implemented.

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

The migration creates the schema only. It does not create accounts or seed demo content; accounts are created only through registration. Frontend sample identities and posts are centralized in `src/brand.js`, are labeled fictional in the UI, and are never sent to or stored by the backend.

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

## Current-account profile and posts

The authenticated profile screen displays the account's real username, display name, biography, creation date, and database-derived post/follower/following counts. It also displays that user's real image-post grid. Edit Profile updates only the signed-in account. Existing `users` columns support these fields, so Day 4 required no Alembic migration. New accounts begin with their username as display name, no biography, no profile picture, and zero real posts/follows unless those records exist in SQLite.

Profile API (all endpoints require the signed-in user's HttpOnly session cookie):

- `GET /api/profile/me` — current account and actual relationship/content counts
- `PATCH /api/profile/me` — update `display_name` (1–80 characters) and/or `bio` (up to 300 characters)
- `PUT /api/profile/picture` — multipart field `file`; JPEG, PNG, or WebP only, maximum 5 MiB
- `GET /api/profile/picture` — retrieve only the signed-in account's own picture
- `DELETE /api/profile/picture` — remove the signed-in account's picture

Profile writes require the same trusted-origin CSRF token as authentication. Inputs are normalized and checked as plain text. Image content is decoded (the filename and claimed MIME type are not trusted), limited to 6,000 pixels per side and 24 megapixels, and re-encoded to strip EXIF and other embedded metadata. Animated images, malformed files, and SVG are rejected. Generated random filenames are stored in `data/profile_uploads/`, which is excluded from Git. Profile pictures are private and retrievable only by their owner; no public profile route exists. The frontend fetches private images with session credentials and uses in-memory object URLs.

Post API (all reads require the signed-in user's session; writes also require a trusted-origin CSRF token):

- `POST /api/posts` — multipart `file` plus optional `caption` (up to 2,200 characters); one image per post
- `GET /api/posts/feed?limit=12&offset=0` — paginated home feed; currently returns only the signed-in user's posts
- `GET /api/posts/me?limit=12&offset=0` — paginated posts for the signed-in account
- `GET /api/posts/{id}` and `GET /api/posts/{id}/image` — retrieve only a post owned by the signed-in account
- `PATCH /api/posts/{id}` — update the caption
- `DELETE /api/posts/{id}` — delete the post and its stored image

Post images use the same JPEG/PNG/WebP decoding and metadata-stripping pipeline and the same 5 MiB, 6,000-pixel-per-side, 24-megapixel limits as profile pictures. They are stored under the ignored `data/profile_uploads/posts/` directory with random filenames. The owner check applies to the post row and its image route. Until follow and privacy permissions exist, no other account's posts appear in the real feed or can be retrieved. Real post responses show database-derived like/comment counts (currently zero unless rows exist); likes, comments, saves, and sharing remain disabled. The eight fictional accounts and synthetic engagement appear only after selecting **Fictional preview** and are never mixed into real profile counts or feed data.

Sessions expire after 30 minutes and there is no refresh token. Logout removes the browser cookie; as JWTs are stateless, a separately copied token cannot be revoked and remains usable only until its expiry. Login rate limits are process-local and reset when the API restarts. Use a shared rate-limit store and token revocation if deployment later needs multi-worker enforcement or immediate revocation.

The signed-in user's profile and image posts are real and separate from sample accounts. The **Fictional preview** feed labels all synthetic identities and engagement. Search, follow, likes, comments, saving, BeforePost analysis, CommentPilot analysis, and report/block actions are not connected to backend endpoints. No public messaging, profile sharing, or user discovery is enabled. Email verification and password recovery are not available.

## Verify

```powershell
python -m pytest
npm run build
git diff --check
```

Backend tests apply migrations to isolated temporary SQLite databases and store test uploads in temporary directories. The Starlette TestClient/httpx deprecation warning is known; tests still pass. Browser automation is unavailable in the local environment, so Day 5 feed/composer behavior has not been browser-verified.

Latest Day 5 verification is recorded in [PROJECT_PROGRESS.md](PROJECT_PROGRESS.md). Browser layout and interaction checks remain unverified because no browser tool/package is available in the local environment.

## Project areas

- `backend/auth/` — auth routes, request schemas, JWT/password/CSRF helpers
- `backend/profiles/` — authenticated profile API and private image validation/storage
- `backend/posts/` — private image-post APIs and paginated current-user feed
- `backend/database/`, `backend/models/`, `backend/migrations/` — SQLite configuration, models, Alembic
- `src/` — React application, auth pages/client, and centralized fictional preview content
- `public/images/` — original local SVG illustrations
- `tests/` — temporary-database backend tests
- `data/` — ignored local database and datasets
- `docs/` — project notes and asset provenance

See [PROJECT_PROGRESS.md](PROJECT_PROGRESS.md) for actual test results and remaining work.
