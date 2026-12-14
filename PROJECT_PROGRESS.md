# Vibly — Project 36 Progress

## Project identity and constraints

- Academic project: **Project 36 — Large-Scale Social Media Sentiment and Opinion Mining**.
- Provisional product name: **Vibly**, pending commercial name clearance.
- Tagline: **Share better. Connect smarter.**
- Instagram-inspired social app; white UI; #635BDB primary accent.
- ₹0 budget; 30 days at 90 minutes/day; sole developer; Windows; 16 GB RAM; Intel UHD Graphics 620; CPU-first ML; no paid APIs or Hadoop.

## Day 1 — Foundation

- [x] React + Vite JavaScript app, Tailwind CSS v4, FastAPI health endpoint and frontend connection indicator.
- [x] Local CORS, Windows instructions, directories, .gitignore, environment examples, and basic health test.

## Day 2 — Phase A: Frontend

- [x] Responsive social feed with desktop sidebar and suggestions, mobile header and bottom navigation.
- [x] Reusable Sidebar, MobileNavigation, Feed, PostCard, Avatar, SuggestedUsers, CreatePost, and DevStatus components with Lucide icons.
- [x] Central brand configuration and original local SVG imagery.
- [x] BeforePost and CommentPilot preview entry points; fictional preview content clearly labeled.

## Day 2 — Phase B: Database and demo data

- [x] Centralized eight fictional identities, lowercase usernames, bios, original avatars, and synthetic posts in src/brand.js.
- [x] SQLite + SQLAlchemy 2.x + Alembic models and initial migration; analysis-result association schema included for later sentiment/opinion work.
- [x] Constraints for unique username/email and duplicate likes/follows/saves/blocks; self-follow/self-block rejection; timestamps, indexes, and foreign keys.
- [x] SQLite FK enforcement enabled.
- [x] Default local database migrated, schema only; at initialization it contained zero user and post rows. No frontend demo content is inserted in SQLite.

## Day 3 — Authentication

- [x] Added POST /api/auth/register, POST /api/auth/login, POST /api/auth/logout, and protected GET /api/auth/me; GET /api/auth/csrf issues a CSRF token.
- [x] Registration normalizes lowercase usernames and emails, validates username/email/password input, and rejects duplicates without revealing account existence.
- [x] Argon2id password hashing; API responses never include password hashes or email.
- [x] HS256 JWTs in HttpOnly, SameSite=Lax, 30-minute cookies; production forces Secure. Signing secrets are read from VIBLY_JWT_SECRET and are not stored in source.
- [x] State-changing auth requests require a trusted Origin and matching CSRF cookie/header. Credentialed CORS requires explicit origins and rejects wildcard origins.
- [x] Login rate limit: five attempts per source IP per minute per process.
- [x] Added polished login/register forms, password reveal, inline checks/errors, loading states, session restoration via /me, client-side protected feed, and logout.
- [x] Existing feed is shown only after authentication and explicitly discloses that its posts/accounts are fictional previews.
- [x] No schema changes, automatic demo-account seeding, public discovery, messaging, email verification, or password recovery.

## Day 4 — Persistent user profiles

- [x] Added authenticated `GET/PATCH /api/profile/me` and authenticated `GET/PUT/DELETE /api/profile/picture`; writes require trusted-origin CSRF validation.
- [x] Profile responses contain username, display name, biography, account creation timestamp, actual post/follower/following counts, and picture availability. Email, password hash, and auth token are not exposed.
- [x] Reused the existing `users.display_name`, `bio`, `avatar_path`, and `created_at` columns. No migration was needed; Alembic check reports no schema drift.
- [x] Added normalized plain-text validation and limits: display name 1–80 characters; biography up to 300 characters.
- [x] Added local profile image storage in ignored `data/profile_uploads/`. Uploads are decoded from image bytes (JPEG/PNG/WebP only), limited to 5 MiB, 6,000 pixels per side and 24 megapixels, re-encoded without metadata, assigned random filenames, and removed safely when replaced or deleted. SVG, malformed, animated and oversized images are rejected.
- [x] Profile reads and picture retrieval are private to the signed-in account. No public profile route or image URL was added.
- [x] Added the responsive signed-in profile screen, real account counts and creation date, edit modal, image preview, remove-photo action, success/loading/error states, and empty-post state. Fictional demo identities remain separately labelled in feed previews.
- [x] No post creation, BeforePost intelligence, CommentPilot intelligence, public discovery, or messaging added.

## Day 5 — Persistent image posts and private feed

- [x] Added authenticated `POST /api/posts`, `GET /api/posts/{id}`, `GET /api/posts/me`, paginated `GET /api/posts/feed`, `PATCH /api/posts/{id}`, `DELETE /api/posts/{id}`, and owner-authorized `GET /api/posts/{id}/image`.
- [x] Reused the existing `Post` model and schema; no Alembic migration was needed.
- [x] Every post query is constrained to the signed-in author. The real home feed contains only that account's posts until follows/privacy permissions exist. Cross-account post and image requests return not found.
- [x] Added caption normalization and validation (up to 2,200 characters), stable newest-first pagination, safe author fields, real database-derived like/comment counts, and no email/password/token/image filesystem path in post responses.
- [x] Reused the validated JPEG/PNG/WebP image decoder for one image per post, with 5 MiB, 6,000-pixel-side and 24-megapixel limits, metadata stripping, generated filenames, path validation, ignored local storage, rollback cleanup, and post-delete image cleanup.
- [x] Connected Create Post to the API with image selection/preview/removal, caption counter, publish/loading/success/error states, and a nonfunctional BeforePost placeholder that sends no content to AI.
- [x] Replaced the default home feed with paginated real posts and added a real profile post grid. Feed and profile data refresh after publish, caption edit, or deletion.
- [x] Added working caption editing and confirmed deletion. Like/comment/save/share controls for real posts are disabled and show only actual database counts.
- [x] Kept all fictional identities, posts, and synthetic engagement in a separate **Fictional preview** mode; none are used in real feed or profile counts.
- [x] Preserved CommentPilot as a clearly labelled planned entry point; no sentiment analysis, fake AI output, or external AI requests were added.

## Verification results

- Day 3 backend suite before profile work: **22 passed**.
- Day 4 full backend suite: **46 passed** with temporary SQLite databases and temporary image directories. Profile tests cover privacy/ownership, actual counts, updates, persistence after reconnect, invalid values, JPEG/PNG/WebP decoding, metadata stripping, invalid/SVG/oversized/dimension-limited images, replacement/removal, CSRF, and trusted CORS methods.
- Day 5 full backend suite: **64 passed** with isolated SQLite databases and upload directories. Post tests cover create/retrieve/persistence, stable pagination, caption editing/validation, unauthorized and cross-account access, private images and traversal rejection, supported/invalid/oversized/dimension-limited images, delete and file cleanup, failed-commit cleanup/retention, profile post counts, actual engagement counts, and CSRF.
- Alembic `upgrade head`, `current`, and `check`: **passed** on a temporary database; current revision remains `f27b86fdd538 (head)` and no migration was required.
- Frontend production build: **passed** with Vite 7.3.8.
- `git diff --check`: **passed**.
- Browser verification: unavailable in this environment (no browser automation package or browser executable detected). Day 4 profile and Day 5 feed/composer layouts and interactions remain unverified in a browser.
- Existing Starlette TestClient deprecation warning about httpx remains.

## Security behavior and limitations

- Sessions expire after 30 minutes. Logout clears browser cookies; because JWTs are stateless, a separately copied token remains usable until expiry. There is no refresh token or server-side revocation list.
- Login limiting is in-memory per API process and resets on restart; it is suitable only for this single-developer foundation, not multi-worker deployment.
- Browser session restoration, auth screens, current-account profile API/UI, and owner-private image posts/feed are implemented; public social endpoints remain future work.
- Password recovery and email verification are unavailable.

## Next work

- Persisted likes, comments, follows, saved posts, reporting/blocking workflows, and public discovery permissions.
- Sentiment/opinion model implementation and evaluation.
- Broader accessibility/security review, production deployment configuration, and shared rate-limit/token-revocation design if deployment requires them.
- Commercial clearance for the provisional Vibly name.

Day 3 authentication was committed as `6e204f2` and pushed to `origin/main`. Day 4 profiles were committed as `ff4bed0` and pushed to `origin/main` before Day 5 work.

Day 5 changes remain uncommitted and unpushed for review.
