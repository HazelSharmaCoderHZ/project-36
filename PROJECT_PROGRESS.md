# Vibly - Project 36 Progress

## Product identity and constraints

- Academic project: **Project 36 - Large-Scale Social Media Sentiment and Opinion Mining**.
- Provisional product name: **Vibly**, pending commercial name clearance.
- Tagline: **Share better. Connect smarter.**
- Instagram-inspired social platform; clean white UI; `#635BDB` accent.
- Essential product features: image posts, profiles, likes, comments, follows, and user search. BeforePost and CommentPilot are the planned AI differentiators.
- Budget INR 0; 30 days at 90 minutes/day; sole developer; Windows; 16 GB RAM; Intel UHD Graphics 620; CPU-first ML; no paid APIs or Hadoop.

## Day 1 - Foundation

- [x] React + Vite JavaScript app, Tailwind CSS v4, FastAPI health endpoint and frontend connection indicator.
- [x] Local CORS, Windows setup instructions, project directories, `.gitignore`, environment examples, and backend health test.

## Day 2 - Phase A frontend and Phase B database

- [x] Responsive Instagram-inspired feed, desktop navigation, mobile navigation, white UI, Vibly branding, reusable components, and Lucide icons.
- [x] Fictional preview accounts, posts, synthetic comments, and local SVG illustrations are isolated from registered accounts and real engagement.
- [x] Preview data is centralized in `data/demo_accounts.json`, shared by the React preview and the optional isolated local test seed.
- [x] SQLite, SQLAlchemy 2.x, Alembic, initial social schema, foreign keys, uniqueness constraints, and analysis-result association tables.
- [x] The default database is migrated but is never automatically seeded.

## Day 3 - Authentication

- [x] Register/login/logout/current-session routes with Argon2id hashes, JWT HttpOnly cookies, CSRF protection, explicit credentialed CORS origins, production Secure cookies, validation, and process-local login throttling.
- [x] Responsive login/register forms and session restoration. No email verification, password reset, or authentication bypass.

## Day 4 - Persistent profiles

- [x] Authenticated current-account profile editing and private profile-picture upload/removal.
- [x] JPEG/PNG/WebP content validation, 5 MiB and dimension limits, metadata stripping, random filenames, safe replacement/removal, and private file retrieval.
- [x] Real profile counts and post grid, with fictional preview data kept separate.

## Day 5 - Image posts and feed

- [x] Authenticated post creation, retrieval, caption editing, deletion, private image delivery, and paginated feed/profile APIs.
- [x] Image processing reuses the safe profile upload pipeline. Failed database writes remove newly created files; post deletion removes its image.
- [x] BeforePost remains a clearly labelled placeholder and sends no content to external AI.

## Day 6 - Persistent likes and comments

- [x] Idempotent like/unlike API and database-derived engagement values.
- [x] Paginated comment retrieval and comment create/edit/delete with plain-text validation, stable IDs, and timestamps.
- [x] Responsive like and comment UI; fictional preview interactions remain separate from database actions.
- [x] The user confirmed all eight Day 6 manual verification checks passed.
- [x] Day 6 implementation is finalized together with the overlapping Day 7 work.

## Day 7 - Private follows, restricted search, and access control

- [x] Added migration `9c31d8e64a21` to add `follows.state` (`pending`/`accepted`) and `users.is_test_account`. Existing follow rows migrate to `accepted`; existing accounts and posts are preserved.
- [x] Follow request, cancellation/unfollow, recipient accept/decline, follower removal, incoming requests, authorized paginated follower/following lists, and block/unblock APIs. Self-follow and self-block are rejected; duplicate follows are prevented.
- [x] Only accepted follows count in profile statistics and grant one-way access to the followed account's profile, profile picture, posts, and engagement. Pending requests grant no access.
- [x] Centralized database-backed access checks cover profiles, post feeds, individual posts, images, comments, and likes. Post edits/deletes remain owner-only. Comment authors may edit their comments; authors or the post owner may delete them.
- [x] Removing a follow or follower revokes access immediately. Blocking in either direction hides profiles/posts/images, removes both follow directions, filters blocked users from comment lists and engagement aggregates, and does not restore relationships when unblocked.
- [x] Search is authenticated, case-insensitive, partial-match, paginated, and rate-limited over registered accounts inside the explicitly enabled local environment. It is disabled in production. Search responses exclude email, bio, and images; blocked accounts are excluded in either direction.
- [x] Added responsive search, follow/requested/following states, incoming request accept/decline controls, authorized profile viewing, follower/following lists, block management, and a database-driven multi-user feed. Fictional preview remains separate.
- [x] Added an explicit development-only seed script that requires a migrated database path under `data/`, a `test` filename, a separate test uploads path, development/test `APP_ENV`, search opt-in, and `--confirm-isolated-test-db`. It prompts for a test-only password, stores Argon2id hashes, and never seeds the default database automatically.

## Day 7 Phase C - Complete local social experience

- [x] Diagnosed the original report: search was limited to `is_test_account`, and the frontend required an additional flag. Search now includes every registered local account by default when the server-side local gate is enabled.
- [x] Added migration `c42ef8610a97` after `b711ad920f3c`. It replaces discoverability with `users.is_private` and adds persistent `notifications`; existing data remains intact and accounts default to private.
- [x] Added private/public settings with confirmation in the UI. Public visibility is limited to authenticated users in the explicitly enabled local environment and disabled in production. Public follows are immediately accepted; private requests are accepted automatically when switching private → public; accepted followers remain accepted when switching public → private.
- [x] Added private basic-profile previews for authenticated local users, including the avatar route. Private posts, images, captions, engagement, and follower identities remain protected until follow acceptance. Public posts are accessible only to signed-in users in the enabled local environment. Blocking wins over all these rules.
- [x] Search now has debounced partial matching, pagination, loading/empty states, opens selected profiles, and filters blocks in both directions. No email or private profile fields are included in search results.
- [x] Added persistent notifications for likes, comments, private follow requests, accepted requests, and new followers. Added unread counts, mark-read/all, direct follow-request decisions, activity previews, authorization filtering, and 15-second polling with navigation badges.
- [x] Added Settings controls for profile editing, private/public visibility, comments, blocked-account unblocking, follow-request navigation, and logout. Block management was removed from Search.
- [x] Desktop sidebar uses viewport height, a constrained scrolling navigation region, compact spacing, and pinned Settings/logout controls. Mobile keeps Notifications in bottom navigation and Settings in the header.
- [x] The user confirmed that Vibly renders and the manually exercised social workflows work correctly after the Day 7 Phase C runtime fix.
- [ ] Exact responsive viewport checks at 1366x768, 1440x900, 1920x1080, 768px, and 375px have not been individually confirmed.

## Verification results

- Day 3 backend suite: **22 passed**.
- Day 4 backend suite: **46 passed**.
- Day 5 backend suite: **64 passed**.
- Day 6 backend suite: **76 passed**. All eight Day 6 manual checks were later confirmed successful by the user.
- Final full backend suite: **94 passed, 1 warning** in 47.01 seconds. Includes registered-account search, notification generation/read state, private previews, public visibility, production visibility restriction, access revocation, and blocking.
- Final frontend production build: **passed** with Vite 7.3.8 (2249 modules transformed).
- Alembic `upgrade head`, `current`, and `check`: **passed** on a fresh temporary SQLite database at `c42ef8610a97 (head)` with no schema drift. Existing migration-preservation tests cover retained content and follow data.
- The existing local database was not opened or modified during finalization. It remains excluded from Git.
- Frontend lint: **unavailable**; `package.json` defines no lint script or lint dependency. `npm run lint` reported a missing script.
- Day 7 seed-script smoke test: **passed** previously on an isolated migrated database; it produced fictional accounts, posts, comments, and follows. The dedicated database and upload directory were removed after that check.
- `git diff --check`: **passed**. Ignore checks confirmed `backend/.env`, `data/vibly.db`, uploaded images, `node_modules`, `dist`, and `.venv` are ignored; none are tracked. `.env.example` contains placeholders only. Source/data review found only the documented synthetic fictional preview dataset; no local account database or uploaded images are included.
- Browser automation and exact viewport checks are unavailable in this environment. The user has manually confirmed that Vibly renders and the social workflows they exercised work after the Phase C runtime fix; this does not verify unreported workflows or the viewport matrix above.
- Known issue: Starlette TestClient emits the existing httpx deprecation warning; it does not fail tests.

## Security decisions and known limitations

- Accounts default to private. Public mode and search are both restricted to authenticated local users under the explicit server flag; production disables them. Blocks override access in both directions. Basic private profile previews are limited to authenticated local users; post content remains restricted to accepted followers.
- Switching private to public auto-accepts pending incoming follows; public to private preserves existing accepted follows. This behavior is documented in README.
- Comment preferences control new comment creation and do not hide existing comments from authorized followers.
- Search and login throttles are process-local and reset when the API restarts; this is suitable for local single-developer work, not multi-worker deployment.
- JWT sessions expire after 30 minutes; there is no refresh token or server-side revocation list. Email verification and password recovery are not implemented.
- No real likes/comments/follows are attached to fictional preview data. No external AI service, fake AI result, public messaging, or unrestricted discovery is used.
- BeforePost and CommentPilot remain placeholders; CommentPilot can later retrieve comments only through the authorized, paginated comment API.
- All eight Day 6 manual checks and the user Day 7 rendering/social workflow checks are confirmed. Exact viewport sizes are not confirmed. The frontend lint script is not configured.

## Remaining work

- Complete the individually sized responsive viewport checks when browser testing is available.
- Continue planned BeforePost/CommentPilot research and local CPU-first sentiment/opinion model work in a later phase.
- Broader accessibility/security review and production deployment architecture remain future work.
- Clear the Vibly commercial name before public/commercial use.

## Day 8 - Dataset research and environment readiness (2026-12-15)

- [x] Created [docs/DATASET_REGISTRY.md](docs/DATASET_REGISTRY.md) with source links, citations, sizes, formats, labels, access requirements, limitations and separate academic/commercial-use assessments for Sentiment140, TweetEval sentiment and toxicity tasks, GoEmotions, Civil Comments, SemEval-2014 ABSA and MAMS.
- [x] Recommended TweetEval sentiment as the primary three-class benchmark (45,615 train / 2,000 validation / 12,284 test) and its 2,000-row official validation split as the smaller development set. Sentiment140 remains a separate binary-scale candidate: its 1.6M training examples contain only negative and positive labels; its 498-row test includes neutral. It is not treated as three-class training data.
- [x] Licensing remains a gate before acquisition: Sentiment140 has no explicit open-data license; TweetEval's task-specific terms and X/Twitter rules apply; GoEmotions and MAMS require underlying user-text rights review despite repository Apache-2.0 declarations; SemEval-2014 ABSA is non-commercial/no-redistribution; Civil Comments is documented as CC0 with residual privacy/source-rights review. No unresolved corpus was downloaded.
- [x] Prepared `data/raw/`, `data/processed/`, `data/samples/`, `data/reports/`, `big_data/`, `ml/`, and `federated_learning/` with `.gitkeep` markers. The tracked `data/demo_accounts.json` remains explicitly exempt from `data/*` ignore rules.
- [x] Expanded `.gitignore` for research-data directory contents, generated model/checkpoint locations, common model binary formats and a future `.venv-ml/` environment. No corpus, model, or new dependency was downloaded or installed.
- [x] Added a separate, not-yet-installed `requirements-ml.txt` with PySpark 4.3.0 and CPU-friendly pandas, NumPy, scikit-learn and matplotlib constraints; the existing FastAPI requirements and environment remain separate.
- [x] Environment inspection: `python` and the project `.venv` report Python 3.11.9. `py -0p` reports no launcher-registered interpreter despite `python` resolving successfully. `java` and `javac` are 24.0.2 from `C:\Program Files\Java\jdk-24`; `JAVA_HOME` is unset.
- [x] Apache lists Spark 4.3.0 as a stable release and documents Windows support, Python 3.11+, and Java 21/25. Installed Java 24 is outside that documented set. Recommend a separate JDK 21 installation for the research environment; no JDK was installed and no system variable was changed.
- [x] Documented a local CPU-first Spark/NLP pipeline, reproducible split policy, required classification metrics, model provenance/persistence, future FastAPI boundary and simulated federated-learning experiment plan. No training, UI changes, external inference, or private Vibly user data use occurred.

### Day 8 pipeline plan

1. Ingest only an approved source/version; record access date, terms, split sizes and hashes in a local manifest. Validate schemas and counts without printing examples.
2. Clean text while preserving negation, emojis and meaningful social-media tokens; normalize usernames/URLs to placeholders, remove duplicates and sensitive metadata, and retain source/split IDs only in protected local metadata.
3. EDA: aggregate label counts, length distributions, duplicate rates, missing values and subgroup error metrics where permitted. Reports/logs contain aggregates only, never raw abusive/toxic text or identifiers.
4. Use Spark `local[2]` for reproducible CSV/XML ingestion, filtering, joins, deduplication and Parquet transforms; start with a bounded driver heap and partitions suitable for 16 GB RAM. No Hadoop cluster is needed.
5. Three-class sentiment: train a CPU baseline (word/character TF-IDF plus linear Logistic Regression or Linear SVM) on TweetEval labels negative/neutral/positive; use the official validation split for choices and untouched official test for final evaluation. Keep Sentiment140's binary experiment separate.
6. Emotion: multi-label one-vs-rest CPU baseline on GoEmotions, tune thresholds only on validation, and report per-label and macro metrics rather than forcing one emotion per comment.
7. Toxicity: model the Civil Comments annotator-fraction labels with a documented threshold/soft-target policy; measure per-label performance and identity-associated error gaps. Do not use scores as automatic moderation decisions.
8. Opinion mining: use MAMS/SemEval XML to extract aspect terms/categories and per-aspect polarity; use sentence-grouped splits. Explore topics with TF-IDF plus NMF or Spark MLlib LDA as exploratory analysis, not as ground-truth opinion labels.
9. Evaluation: report accuracy, per-class precision and recall, macro-F1, and a confusion matrix for multi-class classification; for multi-label tasks report per-label precision/recall/F1 and threshold policy. Compare against majority and TF-IDF linear baselines.
10. Reproducibility: preserve official benchmark splits. For any corpus without official validation data, deduplicate first and make a seeded, stratified train/validation/test split (80/10/10); group by source sentence/thread where possible. Never tune against the test set or let identical text cross splits.
11. Persist approved CPU models only under ignored `ml/models/` or `data/processed/`; accompany each model with a JSON manifest containing dataset/license provenance, data hash, split/seed, label mapping, code/dependency versions and metrics. Do not commit weights or user content.
12. Future FastAPI integration loads a reviewed local model artifact behind an isolated service boundary; it must not send text to external services or log analyzed content. Define privacy/consent and deletion behavior before attaching analyses to posts/comments.
13. Federated-learning experiments remain simulated and separate: partition only approved public benchmark data across virtual clients, compare local updates and FedAvg with a centralized baseline, and document that federated learning alone does not guarantee privacy. Never use real Vibly account content.

### Day 8 decisions and blockers

- No raw-data download or training is authorized in this phase; individual dataset terms and commercial rights are not universally resolved.
- Install a separate supported JDK (recommended JDK 21) before installing `requirements-ml.txt`; Java 24 is currently outside Apache's documented Spark 4.3 runtime set. Any JDK installation or global environment change requires separate approval.
- The ML dependency file uses bounded ranges for supporting packages; freeze an exact lock after the target JDK is approved and a clean isolated environment is created.
- Next: confirm academic-only use for the first experiments, check any institutional requirements, then select and acquire only terms-cleared datasets. Day 9 and model training have not begun.

## Day 9 - Apache Spark setup and local data pipeline (2026-12-16–17)

### Work performed

- Read `docs/DATASET_REGISTRY.md`, `requirements-ml.txt`, `README.md`, and this progress file before implementation. Existing Vibly backend, frontend, and local SQLite database were not changed or used by the data pipeline.
- Initial environment inspection on 2026-12-16 found Python **3.11.9** and Java/Javac **24.0.2** only. On 2026-12-17, the user installed Temurin JDK **21.0.13.1 LTS** under the per-user `%LOCALAPPDATA%\Programs\EclipseAdoptium\jdk-21` path. This work did not install Java or change global/user environment variables.
- Pinned `requirements-ml.txt` for Python 3.11 and previously created the isolated `.venv-ml`; this update reused that environment without recreating or reinstalling it. The app `.venv` and `backend/requirements.txt` remain separate and unchanged.
- Added shared bounded Spark session configuration (`local[2]`, 2 GiB driver setting, two shuffle partitions, loopback binding, Spark UI disabled, local scratch/warehouse under ignored `data/processed/`). Added an executable schema/filter/group/count smoke test that compares exact results and stops Spark in `finally`.
- Updated `big_data/spark_runtime.py` to discover JDK 21 and `.venv-ml` Python dynamically, set `JAVA_HOME`, `PYSPARK_PYTHON`, `PYSPARK_DRIVER_PYTHON`, and local scratch paths for the Spark task, and verify runtime versions before Spark starts. Added `big_data/run_spark.ps1` with `Smoke`, `Tests`, and `Pipeline` tasks; it restores previous PowerShell environment values after the task and does not recreate or reinstall the ML environment.
- Smoke test now verifies the live Spark JVM Java version and executes a real Python worker task that reports its interpreter path, Python version, and PySpark version.
- Added original fictional synthetic comments in `data/samples/synthetic_comments.jsonl` (14 input rows, including one exact duplicate and null/empty/whitespace examples). The PySpark transform validates the three supplied labels, drops exact records, removes null/empty text, normalizes whitespace and preserves original text, reports aggregate label counts, and writes partitioned JSONL plus aggregate JSON. Supplied labels are explicitly marked synthetic ground truth, not predictions. No Vibly user content is read.
- Added deterministic `unittest` cases for real Spark aggregation, fixture counts and output schema, whitespace/original-text behavior, JSONL readback, and invalid schema/labels.
- Updated `.gitignore` with a narrow exception for the authored JSONL fixture; downloaded datasets and other samples, processed data, `.venv-ml`, database files, credentials, build outputs and models remain excluded.

### Compatibility and execution

- Spark 4.3.0 documents Java 17/21/25 support. The user-installed Temurin JDK 21.0.13.1 now matches the requested supported runtime.
- The launcher discovers the JDK under `%LOCALAPPDATA%\Programs\EclipseAdoptium\jdk-21`; no absolute user profile is hardcoded in source. README also retains official per-user ZIP installation instructions for another machine.
- Spark session resource limits: `local[2]`, 2 GiB driver-memory configuration, two shuffle partitions, and local filesystem scratch/warehouse. No Hadoop cluster or GPU is involved.

### Day 9 verification

- `.venv-ml` uses Python **3.11.9**. Installed: PySpark **4.3.0**, Py4J **0.10.9.9**, NumPy **2.2.6**, pandas **2.2.3**, scikit-learn **1.6.1**, matplotlib **3.10.0**, setuptools **65.5.0**, wheel **0.45.1**. `pip check`: **passed**. Transitive versions are inspectable with `.venv-ml\Scripts\python.exe -m pip list --format=freeze`.
- Verified Java/Javac **21.0.13.1 LTS**. The actual Spark JVM reported Java **21.0.13.1**; the Python worker reported `.venv-ml\Scripts\python.exe`, Python **3.11.9**, and PySpark **4.3.0**.
- `big_data\run_spark.ps1 -Task Smoke`: **passed, exit code 0**. It started `local[2]`, verified the JVM and worker runtime, printed the DataFrame schema, ran filter/group/count, and checked exact result `{"neutral": 1, "positive": 1}`.
- `big_data\run_spark.ps1 -Task Tests`: **3 passed** under JDK 21 (real aggregation, invalid schema/label rejection, and synthetic pipeline/output verification).
- `big_data\run_spark.ps1 -Task Pipeline -OutputPath data\processed\synthetic_comments_launcher_final`: **passed, exit code 0**. Output: 14 source records, 1 exact duplicate removed, 3 null/empty records removed, 10 processed; labels negative 3 / neutral 3 / positive 4.
- Final existing backend suite via `.venv\Scripts\python.exe -m pytest -q`: **94 passed, 3 Spark-only tests skipped, 1 existing Starlette/httpx deprecation warning**. Spark tests are deliberately skipped in the application environment.
- Final frontend `npm run build`: **passed** with Vite 7.3.8 (2,249 modules transformed).
- `pip check`: **passed**. Python compilation of Day 9 source files: **passed**.
- `git diff --check`: **passed** after the last Spark configuration adjustment. Git reports only a CRLF normalization warning for the edited `.gitignore`.
- No downloaded corpus, trained model, or production DB change.

### Remaining limitations and next steps

- JDK 21 and the Spark worker configuration are now verified through the reusable launcher. No Java, Python, or PySpark reinstall/recreation was performed for this update.
- Windows Spark reports missing `winutils.exe` and its native Hadoop library. The smoke action and pipeline succeed without a Hadoop cluster. Hadoop's standard Parquet writer and directory listing fail on this machine, so the sample pipeline uses local JSONL partition files and exact-path readback; this writer is intentionally local-only. Spark also prints `ERROR: Access denied` during JVM shutdown despite successful exit codes; this Windows runtime message remains a known limitation.
- Dataset rights remain as recorded in `docs/DATASET_REGISTRY.md`; no external dataset is ready for ingestion pending project/institutional and rights decisions.
- No sentiment, emotion, toxicity, topic/opinion model, FastAPI AI endpoint, or UI integration is implemented. The current pipeline is an ETL demonstration over synthetic data only.
- Real browser visual checks are unrelated to the unchanged UI and were not part of this data phase.
