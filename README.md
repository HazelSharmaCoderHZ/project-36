# Vibly — Project 36

**Share better. Connect smarter.**

Vibly is the provisional working product name for **Project 36 — Large-Scale Social Media Sentiment and Opinion Mining**, an academic project. Commercial name clearance is pending.

Vibly is an Instagram-inspired social platform with a clean white interface and `#635BDB` accent. Essential product features are image posts, profiles, likes, comments, follows, and user search. BeforePost and CommentPilot are planned AI differentiators. The authenticated frontend has real private image posts, likes, comments, profiles, follow requests, accepted-follow access, and opt-in local account search alongside a separate fictional preview mode. The backend provides session authentication and SQLite persistence. Search is restricted to local development, includes explicitly opted-in accounts (and explicitly seeded local fixtures), and is disabled in production. Public profiles, unrestricted discovery, messaging, AI inference, and password recovery are not implemented.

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
Set-Location (Join-Path $env:USERPROFILE 'Documents\project-36')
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

Migrations create the schema only, including accepted-by-default status for historical follow rows so previously stored relationships retain their access. They do not create accounts or seed data. Normal accounts are created only through registration. Fictional preview and optional local test fixtures share the clearly labelled `data/demo_accounts.json`; the default database is never seeded automatically.

The current migration head is `c42ef8610a97`. It replaces local discoverability with account privacy and creates persistent notifications. Accounts default to private and approved-followers-only comments. The migration preserves users, posts, comments, likes, and follows.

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
- `GET /api/profile/picture` - retrieve your own picture
- `GET /api/profile/users/{user_id}` - retrieve an authorized profile
- `GET /api/profile/users/{user_id}/picture` - retrieve a picture only when profile access is authorized
- `DELETE /api/profile/picture` — remove the signed-in account's picture

Profile writes require the same trusted-origin CSRF token as authentication. Inputs are normalized and checked as plain text. Image content is decoded (the filename and claimed MIME type are not trusted), limited to 6,000 pixels per side and 24 megapixels, and re-encoded to strip EXIF and other embedded metadata. Animated images, malformed files, and SVG are rejected. Generated random filenames are stored in `data/profile_uploads/`, which is excluded from Git. A profile avatar is available in an authenticated local basic-profile preview; other profile/post content follows the account visibility rules. Blocks always prevent access. The frontend fetches private images with session credentials and uses in-memory object URLs.

Post API (all reads require the signed-in user's session; writes also require a trusted-origin CSRF token):

- `POST /api/posts` — multipart `file` plus optional `caption` (up to 2,200 characters); one image per post
- `GET /api/posts/feed?limit=12&offset=0` - paginated home feed with your posts, accepted follows, and locally public accounts
- `GET /api/posts/users/{user_id}` - paginated posts for an authorized profile
- `GET /api/posts/me?limit=12&offset=0` - paginated posts for the signed-in account
- `GET /api/posts/{id}` and `GET /api/posts/{id}/image` - retrieve when you own the post, have accepted follow access, or the author is locally public
- `PATCH /api/posts/{id}` — update the caption
- `DELETE /api/posts/{id}` — delete the post and its stored image

Post images use the same JPEG/PNG/WebP decoding and metadata-stripping pipeline and the same 5 MiB, 6,000-pixel-per-side, 24-megapixel limits as profile pictures. They are stored under the ignored `data/profile_uploads/posts/` directory with random filenames. Post visibility is checked in the database for every feed, post, image, like, and comment request. Accepted follow access is revoked immediately by unfollow, follower removal, or blocking. Only post owners may edit or delete posts. Real post responses show database-derived like/comment counts and whether the signed-in user has liked the post. The eight fictional accounts and synthetic engagement appear only after selecting **Fictional preview** and are never mixed into real profile counts or feed data.

Engagement endpoints (all are session-authenticated and scoped to posts visible through ownership or an accepted follow; state-changing requests require CSRF):

- `PUT /api/posts/{id}/like` and `DELETE /api/posts/{id}/like` — idempotently like/unlike; response includes the database count and `liked_by_current_user`
- `GET /api/posts/{id}/comments?limit=20&offset=0` — paginated comments on an authorized post
- `POST /api/posts/{id}/comments` — create a comment with a plain-text body of 1–1,000 characters
- `PATCH /api/posts/comments/{comment_id}` - edit only your own comment
- `DELETE /api/posts/comments/{comment_id}` - delete your own comment or a comment on your own post

Comment responses include a stable comment ID, safe author fields, body, and created/updated timestamps; email, password data, and tokens are never included. Comment text is rendered as plain text by React, not interpreted as markup. CommentPilot can later retrieve an authorized post's comments through the paginated GET endpoint and use their stable IDs/timestamps to associate future analysis results. No sentiment analysis endpoint or external AI service is used in this phase.

Sessions expire after 30 minutes and there is no refresh token. Logout removes the browser cookie; as JWTs are stateless, a separately copied token cannot be revoked and remains usable only until its expiry. Login rate limits are process-local and reset when the API restarts. Use a shared rate-limit store and token revocation if deployment later needs multi-worker enforcement or immediate revocation.

The signed-in user's profile, image posts, likes, comments, follow graph, notifications, and authorized feed are persistent and separate from sample accounts. The **Fictional preview** feed labels synthetic identities, posts, comments, and engagement. New accounts are private by default but searchable by authenticated accounts inside the explicitly enabled local environment. Settings controls private/public visibility, comment permissions, blocked accounts, profile editing, and logout. No unauthenticated profile or post access is enabled. No public messaging, external AI processing, email verification, or password recovery is available.


## Account privacy, local search, and follows

Private accounts require follow approval before posts and engagement are visible. Their basic profile preview and profile avatar are visible to authenticated local accounts unless blocked. Public accounts expose posts only to authenticated users inside the enabled local environment, and new follows are accepted immediately. Switching private to public automatically accepts pending incoming requests; switching public to private preserves existing accepted followers while future requests require approval. Follow rows remain private and blocking overrides all access in both directions. Unblocking never restores removed follow relationships. Follower/following counts include accepted relationships only. Mutations require the trusted origin and CSRF token.

Social API (all routes require authentication):

- `PUT /api/social/follows/{user_id}` - send a pending request
- `DELETE /api/social/follows/{user_id}` - cancel a pending request or unfollow an accepted account
- `POST /api/social/follows/{user_id}/accept` and `/decline` - recipient decisions
- `DELETE /api/social/followers/{user_id}` - remove a follower
- `GET /api/social/requests` - incoming requests
- `GET /api/social/users/{user_id}/followers` and `/following` - paginated lists for an authorized profile
- `GET /api/social/users/{user_id}/relationship` - current relationship state
- `PUT/DELETE /api/social/users/{user_id}/block` - block/unblock; `GET /api/social/blocks` lists your blocked accounts
- `GET /api/social/search?q=...&limit=20&offset=0` - case-insensitive partial search across registered local accounts by username/display name

Search returns 404 while disabled or in production, is limited to 30 requests per account per minute per API process, and never returns emails, biographies, profile pictures, or other sensitive fields. Enable the local directory by setting `VIBLY_ENABLE_LOCAL_TEST_SEARCH=true` in `backend\.env` (or the API process environment) and restarting the backend. Registered accounts are searchable by default within that gated directory; the frontend has no independent search flag. Search results open a basic profile preview. Private post access still requires an accepted follow. Search limiting is process-local and intended for the single-developer local setup.

Settings API (authenticated; writes require CSRF): `GET /api/settings/privacy` returns `is_private`, whether public mode is available in the current environment, and `comment_permission`; `PATCH /api/settings/privacy` updates `is_private` and/or `comment_permission` (`followers` or `no_one`). Public mode can only be enabled in the explicitly configured local environment, requires sign-in for profile/post access, and is forcibly disabled in production. Comment creation is backend-enforced: the owner may comment on their own post, while another authorized viewer may comment only when the owner selects `followers`. Existing comments remain readable to authorized followers when new comments are disabled.

Notifications API (authenticated; writes require CSRF): `GET /api/notifications` returns paginated activity, `GET /api/notifications/unread-count` returns the authorization-filtered unread count, `PATCH /api/notifications/{id}/read` marks one notification read, and `PATCH /api/notifications/read-all` marks all currently visible notifications read. Likes, comments, incoming private follow requests, accepted requests, and new followers create persistent notifications. Repeated idempotent likes/follows do not create duplicates. Blocking, post access, follow state, and deleted engagement are rechecked when listing or opening notification activity. The frontend polls the unread count every 15 seconds; no WebSockets are used.

### Two-account local manual verification

After applying migrations and starting the API and Vite, use two separate browser profiles (or one regular and one private window) and register one account in each. Search each username without changing settings; both should appear. Open the other account's profile. Before following, verify username, display name, avatar, bio and counts appear with “This account is private,” while post images, captions, engagement and follower identities remain inaccessible. Send a follow request and verify its notification; accept it from Notifications and confirm post access and follower lists. Like and comment on the post; verify the owner receives one notification for each action and the unread badge updates. Set comments to **No one** and verify commenting is rejected. Change the account to public, confirm the warning, and verify a third signed-in local account can see posts and follow immediately. Switch back to private: previously accepted followers retain access, while a new request waits for approval; verify blocking hides both profile/content and activity. Unblock and confirm removed relationships are not restored. Check desktop navigation at 1366×768 and 1440×900 (Settings remains visible without scrolling the page), 768px tablet, and 375px mobile (Notifications and Settings are reachable).

### Optional isolated fictional test dataset

The default database is never seeded. To try multi-account interactions, stop any API using the test database, apply migrations to an explicitly named test database, and invoke the seed script. It refuses production mode, the default database path, paths outside `data/`, missing opt-in flags, non-test filenames, and non-test accounts with conflicting demo usernames. It prompts for a test-only password without echoing it and stores only Argon2id hashes. It creates eight fictional accounts, generated initials avatars and placeholder images, synthetic posts and comments, plus an accepted-follow ring. Generated files stay under ignored `data/` paths.

```powershell
$env:APP_ENV = "development"
$env:VIBLY_ENABLE_LOCAL_TEST_SEARCH = "true"
$env:DATABASE_PATH = "data\vibly-test-day7.sqlite3"
python -m alembic upgrade head
python -m backend.scripts.seed_test_accounts `
  --database data\vibly-test-day7.sqlite3 `
  --uploads data\test_uploads\vibly-test-day7 `
  --confirm-isolated-test-db
```

In the API PowerShell window, set the same test database, its separate image directory, and the local search opt-in before starting Uvicorn:

```powershell
$env:APP_ENV = "development"
$env:DATABASE_PATH = "data\vibly-test-day7.sqlite3"
$env:VIBLY_UPLOAD_DIR = "data\test_uploads\vibly-test-day7"
$env:VIBLY_ENABLE_LOCAL_TEST_SEARCH = "true"
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000 --env-file backend\.env
```

In the frontend PowerShell window, start Vite normally; the backend is the authority for enabling local search:

```powershell
npm run dev
```

To remove the disposable test data, stop the API first, verify both paths, and remove only the named test database and upload directory:

```powershell
$testDatabase = (Resolve-Path -LiteralPath "data\vibly-test-day7.sqlite3").Path
$defaultDatabase = [IO.Path]::GetFullPath("data\vibly.db")
if ($testDatabase -eq $defaultDatabase -or [IO.Path]::GetFileName($testDatabase) -notmatch "test") { throw "Refusing to remove a non-test database." }
Remove-Item -LiteralPath $testDatabase
$testUploads = (Resolve-Path -LiteralPath "data\test_uploads\vibly-test-day7").Path
$testUploadRoot = (Resolve-Path -LiteralPath "data\test_uploads").Path
if (-not $testUploads.StartsWith($testUploadRoot + [IO.Path]::DirectorySeparatorChar, [StringComparison]::OrdinalIgnoreCase)) { throw "Refusing to remove a path outside test uploads." }
Remove-Item -LiteralPath $testUploads -Recurse
```

## Verify

```powershell
python -m pytest
npm run build
git diff --check
```

Latest automated and manual verification status, migration state, and remaining browser QA are recorded in [PROJECT_PROGRESS.md](PROJECT_PROGRESS.md). Do not treat untested workflows as verified.

## Project areas

- `backend/auth/` — auth routes, request schemas, JWT/password/CSRF helpers
- `backend/profiles/` — authenticated profile API and private image validation/storage
- `backend/posts/` - private image-post APIs and authorized paginated feed
- `backend/social/` and `backend/access.py` - follow graph, private/public access rules, controlled local search, and shared access checks
- `backend/notifications/` - persistent activity events, visibility filtering, and unread/read APIs
- `backend/scripts/seed_test_accounts.py` - explicit isolated development seed utility
- `backend/database/`, `backend/models/`, `backend/migrations/` — SQLite configuration, models, Alembic
- `src/` - React application, auth pages/client, social search and relationship UI, and fictional preview
- `data/demo_accounts.json` - shared fictional preview and seed fixture data, not default database data
- `docs/DATASET_REGISTRY.md` - researched dataset sources, label schemas, permissions, and limitations
- `requirements-ml.txt` - pinned dependencies for the separate CPU-first NLP/Spark environment in `.venv-ml`; not part of the FastAPI environment
- `public/images/` — original local SVG illustrations
- `tests/` — temporary-database backend tests
- `data/` — ignored local database and datasets
- `docs/` — project notes and asset provenance

See [PROJECT_PROGRESS.md](PROJECT_PROGRESS.md) for actual test results and remaining work.

Before downloading any corpus, review [the dataset registry](docs/DATASET_REGISTRY.md). Dataset access, research use, and commercial reuse have different terms. The optional ML environment uses its own `.venv-ml` and the installed per-user JDK 21; do not install ML dependencies into the application `.venv` or commit dataset/model files.

## Day 9 - Local Spark research environment

The ML/Spark environment is intentionally isolated from FastAPI. The verified environment uses Python 3.11.9 and Eclipse Temurin JDK/Javac 21.0.13.1 from `%LOCALAPPDATA%\Programs\EclipseAdoptium\jdk-21`; the previous Java 24 installation remains untouched. [Spark 4.3.0 documents Java 17, 21, and 25 and Python 3.11+](https://spark.apache.org/docs/latest/). The launcher discovers paths dynamically and changes environment variables only in its current PowerShell process.

### Install JDK 21 for this user (one-time manual step)

JDK 21.0.13.1 has been installed and verified for this project. For another Windows development machine, use the official [Eclipse Temurin JDK 21 releases page](https://adoptium.net/temurin/releases/?version=21), select Windows x64 / JDK / ZIP, verify its published SHA-256, and extract it per-user under `%LOCALAPPDATA%\Programs\EclipseAdoptium\jdk-21` so `bin\java.exe` and `bin\javac.exe` are directly inside. This does not require changing global environment variables.

```powershell
$jdk = Join-Path $env:LOCALAPPDATA 'Programs\EclipseAdoptium\jdk-21'
if (-not (Test-Path (Join-Path $jdk 'bin\java.exe'))) { throw "JDK 21 not found at $jdk" }
$env:JAVA_HOME = $jdk
$env:PATH = "$jdk\bin;$env:PATH"
& "$jdk\bin\java.exe" -version
& "$jdk\bin\javac.exe" -version
```

Both version commands should report 21. Do not use `setx` or change system/user environment settings. The current `.venv-ml` is already installed; only on a fresh clone, create it if absent and install its pinned dependencies:

```powershell
if (-not (Test-Path .\.venv-ml\Scripts\python.exe)) { python -m venv .venv-ml }
$env:PIP_DISABLE_PIP_VERSION_CHECK = '1'
.\.venv-ml\Scripts\python.exe -m pip install --no-cache-dir --no-build-isolation -r requirements-ml.txt
```

Pinned packages: setuptools 65.5.0 and wheel 0.45.1 (PySpark's source-build helpers), PySpark 4.3.0, NumPy 2.2.6, pandas 2.2.3, scikit-learn 1.6.1, and matplotlib 3.10.0. The Spark and pipeline tasks need PySpark; the CPU-focused analysis packages are reserved for later ML phases. No model is trained here. PyPI publishes PySpark 4.3.0 as a 455.9 MB source archive; its wheel build can take several minutes on a CPU-first Windows machine. `--no-cache-dir` avoids a user-profile pip-cache permission issue observed on the inspected machine, and `--no-build-isolation` uses the pinned build helpers above.

### Day 9 smoke test and synthetic pipeline

From the repository root, use the reusable PowerShell launcher. It derives the ML interpreter from `.venv-ml`, finds the per-user JDK 21 under `%LOCALAPPDATA%`, validates both runtimes, temporarily sets `JAVA_HOME`, `PYSPARK_PYTHON`, and `PYSPARK_DRIVER_PYTHON` for the run, then restores their previous values. It does not change global settings:

```powershell
.\big_data\run_spark.ps1 -Task Smoke
.\big_data\run_spark.ps1 -Task Tests
.\big_data\run_spark.ps1 -Task Pipeline -OutputPath data\processed\synthetic_comments_run
```

Available tasks are `Smoke`, `Tests`, and `Pipeline`; Day 10 adds a local-only `Ingest` task. The smoke test reports the live JVM version and executes an RDD task that verifies the actual Spark worker executable, Python version, and PySpark version. Spark runs only `local[2]`, starts with a 2 GiB driver-memory setting and two shuffle partitions, disables the Spark UI, binds the driver to loopback, and stores scratch/warehouse data under ignored `data/processed/.spark-tmp/`. The `Pipeline` task reads only the original fictional fixture at `data/samples/synthetic_comments.jsonl`, validates its schema and labels, drops exact duplicates, excludes null/empty text, collapses whitespace while retaining `original_text`, and writes partitioned JSONL plus aggregate-only JSON under `data/processed/`. The supplied labels are demonstration ground truth, never model predictions. This pipeline does not connect to SQLite or use private Vibly data. Partition writing uses local Spark Python workers because Hadoop's default Windows file output path requires `winutils.exe`; this local-only writer is not intended for a remote cluster. Output folders must be empty; choose a fresh output path for subsequent runs.

The fixture is original synthetic text created for Project 36 and contains no real identities; it was not copied from an external dataset and uses no external image/text assets or runtime service. Its reuse follows whatever license is ultimately selected for this repository. Raw public datasets are not downloaded by this phase.

JDK 21.0.13.1 verification now passes: the smoke test reports the Spark JVM's actual `21.0.13.1` and the actual worker as `.venv-ml\Scripts\python.exe` / Python 3.11.9 / PySpark 4.3.0. Windows still warns that `winutils.exe` and Hadoop's native library are absent and prints `ERROR: Access denied` during shutdown despite a successful exit code. The pipeline avoids the affected Hadoop-backed writer/listing path. See [PROJECT_PROGRESS.md](PROJECT_PROGRESS.md) for exact verification results.

## Day 10 - Dataset clearance and local Spark ingestion

TweetEval sentiment acquisition is currently **blocked pending written rights clarification**. Cardiff NLP/Hugging Face report CC BY 3.0 for the sentiment subset but also defer to the original SemEval and Twitter/X terms; SemEval requires ongoing terms compliance and deletion of Tweets that are no longer public. Current X policy has researcher-specific access and approval conditions. The available sources do not establish that this standalone academic prototype may acquire and process the archived text for later sentiment modeling. We did not download it and no downloader is provided. See [the registry's Day 10 clearance review](docs/DATASET_REGISTRY.md#day-10---tweeteval-sentiment-permissions-review-2026-12-17).

The source-agnostic Spark ingestion accepts one local UTF-8 JSONL file with the explicit `source_ordinal` (long), `split` (string), `text` (nullable string), and `source_label` (string) schema. It maps `0/1/2` to negative/neutral/positive, assigns a stable split/ordinal ID, retains original text, normalizes Unicode whitespace only, preserves negation, punctuation and emojis, and flags missing/empty/invalid records. It measures exact duplicates, normalized-text overlap across splits, counts and text lengths without collecting text rows to the driver. All rows stay in their original split, including flagged rows. No fitting or test-split tuning occurs. Each run writes separate local JSONL split folders and aggregate `quality_report.json` / `quality_report.md`; generated input/output under `data/raw/` and `data/processed/` is ignored by Git. The included fixture is synthetic: its labels are neither model predictions nor real benchmark ground truth, and both reports state this. The local partition writer is single-machine only because of the existing Windows Hadoop limitation.

Example for an **already authorized and converted** local dataset (the paths below are placeholders; this does not download TweetEval):

```powershell
.\big_data\run_spark.ps1 -Task Ingest `
  -InputPath data\raw\authorized\records.jsonl `
  -MetadataPath data\raw\authorized\manifest.json `
  -OutputPath data\processed\authorized_sentiment_run
```

To reproduce the currently permitted synthetic-only ingestion end to end:

```powershell
.\big_data\run_spark.ps1 -Task Ingest `
  -InputPath data\samples\synthetic_sentiment_ingestion.jsonl `
  -MetadataPath docs\synthetic_ingestion_manifest.json `
  -OutputPath data\processed\day10_synthetic_ingestion
```

The manifest records dataset name, source URL/citation, immutable revision, expected counts and source artifact checksums. The report computes SHA-256 over the exact local JSONL input bytes and records supplied source checksums without claiming to validate the original download. For current TweetEval, a paired-file-to-JSONL adapter, official artifact checksums, observed counts and original-download integrity verification remain blocked until clearance. Run all Spark regression tests with `.\big_data\run_spark.ps1 -Task Tests`; they use authored small records only. Do not put raw posts in console logs or Git.
