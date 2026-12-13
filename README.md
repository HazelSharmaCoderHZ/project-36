# Vibly — Project 36

**Share better. Connect smarter.**

Vibly is the provisional working product name for **Project 36 — Large-Scale Social Media Sentiment and Opinion Mining**, an academic project. Commercial name clearance is pending.

Vibly is an Instagram-inspired social platform with a clean white interface and `#635BDB` accent. The product direction includes image-based posts, profiles, likes, comments, follows, and user search. BeforePost and CommentPilot are planned AI differentiators. This repository currently provides a frontend preview and a FastAPI/SQLite persistence foundation; it does not implement registration, login, social API endpoints, or AI inference.

## Project constraints

- Budget: ₹0; no paid APIs or services
- Schedule: 30 days at 90 minutes per day (45 hours)
- Team: sole developer
- Development environment: Windows, 16 GB RAM, Intel UHD Graphics 620
- ML approach: CPU-first
- Hadoop is outside the current scope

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

If PowerShell blocks activation, invoke the virtual environment executable directly, for example `\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt`. Project dependencies are local; no global package or system setting is required.

## Database configuration and migrations

The backend uses SQLite, SQLAlchemy 2.x, and Alembic. By default, the local SQLite database path is `data/vibly.db`. The database is not created or seeded during installation. Set `DATABASE_PATH` before migration or server startup to select another file:

```powershell
$env:DATABASE_PATH = "data\vibly.db"
```

Create or update the configured local schema:

```powershell
python -m alembic upgrade head
```

Review the current revision:

```powershell
python -m alembic current
```

To use the optional backend sample environment file, copy it and start Uvicorn with dotenv loading enabled:

```powershell
Copy-Item backend\.env.example backend\.env
python -m alembic upgrade head
python -m uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000 --env-file backend\.env
```

The sample sets `DATABASE_PATH=data/vibly.db` and local CORS origins. `backend/.env` is ignored by Git.

The initial migration creates users, posts, comments, likes, follows, saved posts, reports, blocks, and analysis results. It inserts no users or demo content. The frontend demo identities are fictional preview data in `src/brand.js` and are not sent to or stored in the backend.

SQLite enables foreign key enforcement on application and migration connections. Generated database files are ignored by Git. The user model stores a `password_hash` field only; no password or authentication endpoints are implemented.

## Run locally

Run the API in one PowerShell window after migrating:

```powershell
python -m uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000
```

Run the frontend in another:

```powershell
npm run dev
```

Open <http://127.0.0.1:5173>. The development status indicator requests `GET http://127.0.0.1:8000/api/health`; the endpoint checks database connectivity and returns JSON status. Local CORS defaults to `127.0.0.1:5173` and `localhost:5173`. Configure `CORS_ORIGINS` as a comma-separated list if the frontend uses other local origins.

## Verify

```powershell
python -m pytest
npm run build
```

Backend tests apply the initial migration to isolated temporary SQLite files; they do not touch `data/vibly.db`.

## Project areas

- `backend/database/` — SQLite engine, session, and declarative base
- `backend/models/` — SQLAlchemy models
- `backend/migrations/` — Alembic environment and revisions
- `src/` — React interface and centralized fictional preview data
- `public/images/` — original local SVG demo illustrations
- `ml/`, `big_data/`, `federated_learning/` — reserved project areas
- `data/` — local database and datasets (ignored by Git)
- `tests/` — isolated backend tests
- `docs/` — project documentation

See [PROJECT_PROGRESS.md](PROJECT_PROGRESS.md) for implementation status, verification, and pending work.
## Verification and known issues

Most recent local verification for Day 2 Phase B:

- `python -m alembic upgrade head`: passed. The default `data/vibly.db` schema was applied; all 10 expected tables exist and the users/posts tables contain zero rows.
- `python -m alembic check`: passed with no new upgrade operations detected.
- `python -m pytest`: **6 passed**. Tests use isolated temporary SQLite databases for migration, persistence, foreign key enforcement, duplicate relationship rejection, self-follow/self-block rejection, unique username/email constraints, and the health endpoint.
- `npm run build`: **passed** with Vite 7.3.8.
- Starlette TestClient emits a deprecation warning for using `httpx` with `starlette.testclient`; tests still pass.
- Browser viewport checks at 375px, 768px, and 1440px and a live visual frontend/API status check remain outstanding.

See [PROJECT_PROGRESS.md](PROJECT_PROGRESS.md) for the full implementation checklist and project constraints.
