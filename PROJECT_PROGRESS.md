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
- [x] Default local database migrated, schema only; zero user and post rows. No frontend demo content is inserted in SQLite.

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

## Verification results

- Backend suite: **22 passed** with temporary per-test databases; includes registration, duplicate and invalid input, Argon2 storage, login/credentials, /me, unauthorized/invalid/expired tokens, logout, CSRF/CORS, rate limits, database constraints/persistence, and health.
- Frontend production build: **passed** with Vite 7.3.8.
- git diff --check: passed.
- Browser checks: Chrome exercised registration, login, logout, refresh session restoration, and authenticated feed at 375px, 768px, and 1440px. No horizontal overflow or JavaScript exceptions observed. Browser used a temporary local API/database and fictional test account.
- Existing Starlette TestClient deprecation warning about httpx remains.

## Security behavior and limitations

- Sessions expire after 30 minutes. Logout clears browser cookies; because JWTs are stateless, a separately copied token remains usable until expiry. There is no refresh token or server-side revocation list.
- Login limiting is in-memory per API process and resets on restart; it is suitable only for this single-developer foundation, not multi-worker deployment.
- Browser session restoration and auth screens are implemented; public social endpoints remain future work.
- Password recovery and email verification are unavailable.

## Next work

- Persisted post/feed interactions, image upload, reporting/blocking workflows, and genuine social APIs.
- Sentiment/opinion model implementation and evaluation.
- Broader accessibility/security review, production deployment configuration, and shared rate-limit/token-revocation design if deployment requires them.
- Commercial clearance for the provisional Vibly name.

No commit or push was made for Day 3.
