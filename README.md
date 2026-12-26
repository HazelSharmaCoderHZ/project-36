# Vibly — Project 36

**Share better. Connect smarter.**

Vibly is the provisional working product name for **Project 36 — Large-Scale Social Media Sentiment and Opinion Mining**, an academic project. Commercial name clearance is pending.

Vibly is an Instagram-inspired social platform with a clean white interface and `#635BDB` accent. Essential product features are image posts, profiles, likes, comments, follows, and user search. The authenticated frontend and FastAPI backend support image posts, profiles, likes, comments, private follow requests, approved follower access, settings, notifications, and gated local account search alongside a separate fictional preview mode. Accounts are private by default; locally public accounts remain behind authenticated, development-only access controls. BeforePost provides a private, on-demand VADER caption preview in the composer. CommentPilot provides owner-requested sentiment and rule-based intent summaries for up to 500 authorized comments on the owner's post. Neither sends data to an external AI service. The experimental supervised TF-IDF/Logistic Regression baseline was trained only on authored synthetic data and is research-only. Unrestricted public discovery, messaging, and password recovery are not implemented.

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

Comment responses include a stable comment ID, safe author fields, body, and created/updated timestamps; email, password data, and tokens are never included. Comment text is rendered as plain text by React, not interpreted as markup. CommentPilot can later retrieve an authorized post's comments through the paginated GET endpoint and use their stable IDs/timestamps to associate future analysis results. This was the Day 6 status; BeforePost caption analysis is documented separately in Day 13 below.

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
.\.venv\Scripts\python.exe -m pytest tests
npm run test:ui
npm run build
.\.venv\Scripts\python.exe -m pip check
.\.venv-ml\Scripts\python.exe -m pip check
git diff --check
```

The application test command targets `tests/` so it uses only the backend `.venv`. NLP/Spark tests use the separate `.venv-ml`: `big_data/run_spark.ps1 -Task Tests`.

Latest automated and manual verification status, migration state, and remaining browser QA are recorded in [PROJECT_PROGRESS.md](PROJECT_PROGRESS.md). Do not treat untested workflows as verified.

## Project areas

- `backend/auth/` — auth routes, request schemas, JWT/password/CSRF helpers
- `backend/profiles/` — authenticated profile API and private image validation/storage
- `backend/posts/` - private image-post APIs and authorized paginated feed
- `backend/social/` and `backend/access.py` - follow graph, private/public access rules, controlled local search, and shared access checks
- `backend/notifications/` - persistent activity events, visibility filtering, and unread/read APIs
- `backend/commentpilot/` — authenticated, owner-only, in-memory comment sentiment analytics
- `ml/intent_service.py` — standalone, deterministic rule-based intent labels; imports no Spark runtime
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

Pinned packages: setuptools 65.5.0 and wheel 0.45.1 (PySpark's source-build helpers), PySpark 4.3.0, NumPy 2.2.6, pandas 2.2.3, scikit-learn 1.6.1, and matplotlib 3.10.0. At Day 9, Spark and pipeline tasks used PySpark; the CPU-focused analysis packages were reserved for later ML phases. Model training was added during Day 11 using only authored synthetic fixtures. PyPI publishes PySpark 4.3.0 as a 455.9 MB source archive; its wheel build can take several minutes on a CPU-first Windows machine. `--no-cache-dir` avoids a user-profile pip-cache permission issue observed on the inspected machine, and `--no-build-isolation` uses the pinned build helpers above.

### Day 9 smoke test and synthetic pipeline

From the repository root, use the reusable PowerShell launcher. It derives the ML interpreter from `.venv-ml`, finds the per-user JDK 21 under `%LOCALAPPDATA%`, validates both runtimes, temporarily sets `JAVA_HOME`, `PYSPARK_PYTHON`, and `PYSPARK_DRIVER_PYTHON` for the run, then restores their previous values. It does not change global settings:

```powershell
.\big_data\run_spark.ps1 -Task Smoke
.\big_data\run_spark.ps1 -Task Tests
.\big_data\run_spark.ps1 -Task Pipeline -OutputPath data\processed\synthetic_comments_run
```

Available tasks are `Smoke`, `Tests`, `Pipeline`, local-only `Ingest`, synthetic Day 11 `Day11`, and synthetic Day 12 `Day12` benchmark. The smoke test reports the live JVM version and executes an RDD task that verifies the actual Spark worker executable, Python version, and PySpark version. Spark runs only `local[2]`, starts with a 2 GiB driver-memory setting and two shuffle partitions, disables the Spark UI, binds the driver to loopback, and stores scratch/warehouse data under ignored `data/processed/.spark-tmp/`. The `Pipeline` task reads only the original fictional fixture at `data/samples/synthetic_comments.jsonl`, validates its schema and labels, drops exact duplicates, excludes null/empty text, collapses whitespace while retaining `original_text`, and writes partitioned JSONL plus aggregate-only JSON under `data/processed/`. The supplied labels are demonstration ground truth, never model predictions. This pipeline does not connect to SQLite or use private Vibly data. Partition writing uses local Spark Python workers because Hadoop's default Windows file output path requires `winutils.exe`; this local-only writer is not intended for a remote cluster. Output folders must be empty; choose a fresh output path for subsequent runs.

The fixture is original synthetic text created for Project 36 and contains no real identities; it was not copied from an external dataset and uses no external image/text assets or runtime service. Its reuse follows whatever license is ultimately selected for this repository. Raw public datasets are not downloaded by this phase.

JDK 21.0.13.1 verification now passes: the smoke test reports the Spark JVM's actual `21.0.13.1` and the actual worker as `.venv-ml\Scripts\python.exe` / Python 3.11.9 / PySpark 4.3.0. Windows still warns that `winutils.exe` and Hadoop's native library are absent and prints `ERROR: Access denied` during shutdown despite a successful exit code. The pipeline avoids the affected Hadoop-backed writer/listing path. See [PROJECT_PROGRESS.md](PROJECT_PROGRESS.md) for exact verification results.

## Day 10 - Dataset clearance and local Spark ingestion

TweetEval sentiment acquisition is currently **blocked pending written rights clarification**. Cardiff NLP/Hugging Face report CC BY 3.0 for the sentiment subset but also defer to the original SemEval and Twitter/X terms; SemEval requires ongoing terms compliance and deletion of Tweets that are no longer public. Current X policy has researcher-specific access and approval conditions. The available sources do not establish that this standalone academic prototype may acquire and process the archived text for later sentiment modeling. We did not download it and no downloader is provided. See [the registry's Day 10 clearance review](docs/DATASET_REGISTRY.md#day-10---tweeteval-sentiment-permissions-review-2026-12-17).

At Day 10, the source-agnostic Spark ingestion accepted one local UTF-8 JSONL file with the explicit `source_ordinal` (long), `split` (string), `text` (nullable string), and `source_label` (string) schema. It maps `0/1/2` to negative/neutral/positive, assigns a stable split/ordinal ID, retains original text, normalizes Unicode whitespace only, preserves negation, punctuation and emojis, and flags missing/empty/invalid records. It measures exact duplicates, normalized-text overlap across splits, counts and text lengths without collecting text rows to the driver. All rows stay in their original split, including flagged rows. No fitting or test-split tuning occurs. Each run writes separate local JSONL split folders and aggregate `quality_report.json` / `quality_report.md`; generated input/output under `data/raw/` and `data/processed/` is ignored by Git. The included fixture is synthetic: its labels are neither model predictions nor real benchmark ground truth, and both reports state this. The local partition writer is single-machine only because of the existing Windows Hadoop limitation.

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

## Day 11 - Binary sentiment baseline and EDA

UCI Sentiment Labelled Sentences (dataset 331) is listed by UCI as CC BY 4.0, but its source sentences are traced to IMDb, Amazon, and Yelp corpora with additional source-specific terms. These do not establish one clear grant for this mixed-source download and model training. **No UCI data was downloaded or used.** Academic usage requires written clarification; commercial/product use is also uncleared. See the Day 11 rights review in docs/DATASET_REGISTRY.md.

The reusable baseline module uses binary negative/positive labels, duplicate/conflict auditing before splitting, deterministic seed 36, stratification by source domain and label, TF-IDF, and Logistic Regression. Every candidate vectorizer/classifier is fit on training records only; validation macro-F1 selects settings; the test set is evaluated once afterward. It reports a training-set majority baseline and evaluates six separately authored synthetic social-style comments for illustration. It never loads serialized model files; local joblib artifacts are generated under ignored ml/artifacts/ with hash/provenance metadata. Do not load externally supplied joblib/pickle files.

Run the reproducible synthetic-only Spark EDA, plots, baseline smoke experiment, and regression tests:

```powershell
.\big_data\run_spark.ps1 -Task Day11 `
  -OutputPath data\processed\day11-synthetic-run `
  -ModelPath ml\artifacts\day11-synthetic-run
.\big_data\run_spark.ps1 -Task Tests
```

Outputs are ignored under the paths passed to OutputPath and ModelPath (defaults: data/processed/day11-synthetic/ and ml/artifacts/day11-synthetic/). EDA includes label/source counts, length statistics, missing and duplicate checks, split integrity, and local PNG plots. The authored fixture contains 36 examples (18 per label; 12 per source domain); deterministic split sizes are 24 train / 6 validation / 6 test. On this tiny synthetic-only test split, the baseline produced accuracy 0.667, macro-F1 0.667, macro precision/recall 0.667, per-class F1 0.667 / 0.667, and confusion matrix [[2,1],[1,2]]. The majority baseline produced accuracy 0.500 and macro-F1 0.333. The six synthetic social-style examples scored accuracy 0.833. These are engineering smoke outputs only, not benchmark performance or real-world social-media accuracy. No UCI evaluation metrics exist for Vibly.

At the Day 11 implementation point, the Spark ingester retained Day 10's default three-class mapping and added an explicit binary label map plus optional source_domain metadata. Day 10 fixture coverage remains in place. The Day 11 phase did not read or change the UI, application API, or SQLite data.

## Day 12 - VADER sentiment and synthetic Spark benchmark

The local sentiment engine is a lightweight VADER lexicon-and-rule-based service. It is independent from Spark and is imported by FastAPI without starting a JVM. `ml.sentiment_service.analyze_text(text)` and `analyze_batch(texts)` return a positive/neutral/negative label, compound score, positive/neutral/negative component scores, engine version, and attribution. Scores are not probabilities or confidence. The service rejects empty/non-string text, limits input to 5,000 characters and batches to 1,000 items, and does not log submitted text. It preserves negation, case, punctuation, and emoji. The experimental Day 11 TF-IDF/Logistic Regression model remains a separate research artifact and is not the product default.

VADER is pinned at `vaderSentiment==3.3.2` only in `.venv-ml`. The upstream project/package uses MIT terms and bundles its sentiment and emoji lexicons. Cite Hutto & Gilbert (2014), *VADER: A Parsimonious Rule-based Model for Sentiment Analysis of Social Media Text*, ICWSM, DOI [10.1609/icwsm.v8i1.14550](https://doi.org/10.1609/icwsm.v8i1.14550), retain upstream MIT notices, and acknowledge package author C.J. Hutto and contributors George Berry, Ewan Klein, and Pierpaolo Pantone. No optional upstream research corpora were downloaded. See [the dataset registry](docs/DATASET_REGISTRY.md#day-12---vader-engine-and-authored-evaluation-2026-12-17) for the rights and provenance record.

The separately authored Day 12 fixture contains 36 frozen labels (12 per class). Its metrics are synthetic illustration only. On it, VADER scored accuracy 0.888889 and macro-F1 0.891775; per-class F1 was negative 0.909091, neutral 0.909091, positive 0.857143. The confusion matrix, in negative/neutral/positive order, is `[[10,0,2],[0,10,2],[0,0,12]]`. Sarcasm, mixed sentiment, and ambiguous wording account for the observed mistakes. The same fixture's 24 binary rows produced VADER accuracy 0.916667 / macro-F1 0.916084 and the experimental binary ML model accuracy 0.625 / macro-F1 0.607986. VADER neutral predictions are an abstention on this subset (none occurred in this run); neutral ground-truth rows are excluded. These small authored results do not estimate real-world performance.

Run evaluation and tests:

```powershell
.\.venv-ml\Scripts\python.exe -m ml.vader_evaluation
.\.venv-ml\Scripts\python.exe -m unittest discover -s tests_ml -v
.\.venv-ml\Scripts\python.exe -m pip check
```

The deterministic evaluation writes ignored JSON/Markdown under `data/reports/day12/`. The Spark load experiment writes incrementally generated JSONL to ignored `data/raw/day12/`, uses `local[2]`, two data partitions, two shuffle partitions, and bounded per-worker batches; its aggregate report is `data/reports/day12_spark_benchmark.json`.

```powershell
.\big_data\run_spark.ps1 -Task Day12
```

Observed on Python 3.11.9 / PySpark 4.3.0 / Eclipse Temurin JDK 21.0.13.1: 1,000 rows processed in 8.117464 seconds (123.191 records/s); 10,000 rows in 3.997145 seconds (2,501.786 records/s). Counts and unique identifiers matched for both. The warm Spark process/JIT means these timings are not comparable capacity estimates. 100,000 and 1,000,000 rows were not run. Windows still reports missing `winutils.exe` and native Hadoop library warnings plus an `ERROR: Access denied` during Spark shutdown despite successful job completion; the verified benchmark uses local JSONL and does not fix that limitation.

At the end of Day 12, neither UI nor API integration had begun. Day 13 now connects the standalone VADER service to an explicitly requested draft preview; CommentPilot remains unimplemented. No real account text is used in the research evaluation, and no external AI service is called.


## Day 13 - BeforePost caption preview

The post composer includes a private, on-demand sentiment preview. `POST /api/beforepost/analyze` accepts JSON `{ "caption": "..." }`, requires the signed-in session cookie and trusted-origin `X-CSRF-Token`, and accepts 1 to 2,200 characters. Empty/whitespace text, non-string values, extra fields, unsupported control characters and overlong captions are rejected. The response contains `label` (`positive`, `neutral`, `negative`), compound score, three VADER score components, a neutral explanation, engine ID, and engine version. It is marked `Cache-Control: private, no-store`.

The route invokes the local VADER library within the FastAPI process; it starts no Spark JVM, calls no outside model/API, and writes no caption, post, comment, notification or analysis result to the database. Authenticated requests are limited to 20 per account per minute in each API process; the in-memory limiter resets on restart. Production deployments with multiple workers would need a shared limiter. VADER scores are not probabilities/confidence, and do not predict reader reaction. The composer never rewrites text. Its optional writing checks are simple local heuristics; normal publishing works without analysis.

VADER is pinned as `vaderSentiment==3.3.2` in `backend/requirements.txt` and `requirements-ml.txt`. Install the backend package with the normal `python -m pip install -r backend\requirements.txt` setup command; do not install PySpark or the rest of the ML stack into the backend environment. The analyzer initializes lazily and thread-safely. No migration was added.

To verify the UI manually, start the API and Vite using the Run locally instructions, sign in, and open **Create**. At 1440px and 375px, check that the panel fits and remains keyboard reachable. Analyze a positive, neutral, and negative draft; verify the result is labelled automated sentiment analysis, score components and engine version appear, and no reader reaction is promised. Edit one character and confirm the old result clears immediately; submit an analysis then edit/close quickly and confirm the previous response does not return. Select an image and publish without pressing Analyze to confirm the composer still publishes normally. Stop the API while logged in and verify analysis shows an error without clearing or rewriting the caption. Day 13 browser-based visual and manual composer verification has not been performed in this environment and remains pending. Earlier user-confirmed Day 6 checks and exercised Day 7 social workflows are recorded separately in PROJECT_PROGRESS.md. The latest finalization run passed 109 backend tests (one existing Starlette/httpx deprecation warning), 21 ML/Spark tests, 2 frontend request-sequence tests, both environments' `pip check`, and the Vite production build. `git diff --check` also passed. The Day 13 panel was not browser-tested.

## Day 14 - CommentPilot Phase A: comment sentiment analytics

The owner can open CommentPilot from their own real post and request `POST /api/posts/{post_id}/commentpilot/analyze`. The endpoint requires an authenticated session and the existing trusted-origin double-submit CSRF token. A non-owner receives the same 404 as a missing post, including when the non-owner follows the account. Requests are limited to 10 per account per minute per API process.

Only comments visible under the existing `GET /api/posts/{post_id}/comments` rules are eligible. Accounts blocked in either direction are excluded before eligible totals are counted or comment text is analyzed. Comments are ordered oldest first by creation timestamp and then stable comment ID. The endpoint analyzes up to 500 eligible comments; larger sets report the total, analyzed count, `complete: false`, and `oldest_first_created_at_then_comment_id` selection method. Percentages use the analyzed subset as the denominator. Empty sets return zero counts and a factual empty summary.

Each result includes comment ID, safe username/display name, authorized comment text, timestamp, and sentiment label. The response provides positive/neutral/negative counts and percentages, VADER identifier/version, and a factual largest-group summary. The frontend offers sentiment filters, a compact distribution, partial-result disclosure, refresh, and a context limitation note. It takes no automated moderation, deletion, hiding, reporting, or reply action. Results and input are not logged or persisted; no migration or database writes are involved. The endpoint sets `Cache-Control: private, no-store` and `Vary: Cookie`, including error responses. The UI clears results on post changes and suppresses late responses from a previous post or superseded request.

Use the existing local VADER engine (`vaderSentiment==3.3.2`); labels are rule-based sentiment classifications, not probabilities or confidence. The process-local rate limiter resets on API restart and would need shared storage for multi-worker deployments. Analysis returns comment text already visible to the post owner through the existing authorized comment view.

To manually verify CommentPilot, run the API and Vite, sign in as the owner of a post with comments, open the post's CommentPilot panel, and run analysis at 1440px and 375px. Check all/positive/neutral/negative filters, empty comments, loading/error/retry, refresh, and a post with over 500 comments if available. Sign in as a different account and verify the endpoint is not available from that account. Create a block in either direction and verify those comments do not affect totals or appear in results. Browser automation was unavailable during this implementation; Day 14 visual/manual checks and Day 13 BeforePost viewport/interaction acceptance therefore remain pending.

Day 14 automated verification: **115 backend tests passed** (one existing Starlette/httpx deprecation warning), **21 ML/Spark tests passed**, **4 frontend request-sequence tests passed**, Vite production build passed (2,251 modules transformed), and both Python environments' `pip check` passed. See PROJECT_PROGRESS.md for timing and the Windows Spark shutdown warning. Re-run with:

```powershell
.\.venv\Scripts\python.exe -m pytest tests
.\big_data\run_spark.ps1 -Task Tests
npm run test:ui
npm run build
.\.venv\Scripts\python.exe -m pip check
.\.venv-ml\Scripts\python.exe -m pip check
git diff --check
```

## Day 15 - CommentPilot Phase B: rule-based comment intent

CommentPilot now detects Question, Appreciation, Suggestion, Complaint, and General using transparent local lexical and sentence-structure patterns. This is a deterministic rule baseline, not a trained classifier, and does not infer author psychology. Sentiment labels are not used to infer intent. Multiple cues can be returned. The primary category is the strongest specific cue; if cue strengths tie, the stable priority is Question, Suggestion, Complaint, then Appreciation. General is only the fallback when no specific rule matches.

The owner-only API retains Day 14 sentiment fields and adds per-comment primary/additional intents, one-label-per-comment primary counts and percentages, overlapping detected-category counts and percentages, counts for detected questions/suggestions/complaints, and a factual summary scoped to the analyzed set. It continues to reuse authentication, CSRF, block filtering, rate limits, private cache controls, and the 500-comment bound. For partial analyses the summary explicitly says it covers the analyzed oldest 500-comment subset. Complaint and negative sentiment are not abuse determinations.

An authored, balanced, 60-comment fixture is checked in at `data/samples/day15_comment_intents.jsonl`. Its labels are frozen in `docs/day15_intent_evaluation_manifest.json` by SHA-256 before evaluation. Reproduce evaluation with `.\.venv-ml\Scripts\python.exe -m ml.intent_evaluation`; reports are written under ignored `data/reports/day15_intent_evaluation/`. This runs classification only; it trains no model and uses no external corpus. The fixture reports 0.9333 primary accuracy, 0.9342 macro-F1, 0.9538 multilabel micro-F1, and 0.9167 exact category-set accuracy. Its small, single-author synthetic English examples do not establish real-world accuracy.

Day 15 verification passed: **135 backend tests**, **22 ML/Spark tests**, **5 frontend tests**, Vite production build, both Python environments' `pip check`, and `git diff --check`. The backend has the existing Starlette/httpx deprecation warning; Windows Spark logs the previously documented Hadoop warnings and post-success shutdown error. Manual verification remains pending because browser tooling is unavailable. After starting Vibly, open CommentPilot on an owned post and check the primary-category overview, overlapping question/suggestion/complaint groups, sentiment and category filters together, empty and partial states, and responsive layout at desktop and 375px. Confirm that Complaint labels trigger no moderation action. Day 13 BeforePost browser acceptance also remains pending.
