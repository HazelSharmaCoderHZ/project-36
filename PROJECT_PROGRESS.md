# Vibly — Project 36 Progress

## Project identity and constraints

- Academic project: **Project 36 — Large-Scale Social Media Sentiment and Opinion Mining**.
- Provisional working product name: **Vibly**, pending commercial name clearance.
- Tagline: **Share better. Connect smarter.**
- Instagram-inspired social application, white UI, primary accent `#635BDB`.
- Essential planned features: image posts, profiles, likes, comments, follows, and user search.
- Core AI differentiators: BeforePost and CommentPilot.
- ₹0 budget; 30 days at 90 minutes/day; sole developer; Windows; 16 GB RAM; Intel UHD Graphics 620; CPU-first ML; no paid APIs or Hadoop.

## Day 1 — Foundation

- [x] React + Vite JavaScript app with Tailwind CSS v4.
- [x] FastAPI `/api/health` route and local CORS.
- [x] Real frontend health fetch and backend endpoint test.
- [x] Windows setup notes, `.gitignore`, `.env.example`, and project directories.

## Day 2 — Phase A: Frontend interface

- [x] Replaced the foundation landing page with the responsive social feed preview.
- [x] Centralized product branding and preview content.
- [x] Added reusable Sidebar, MobileNavigation, Feed, PostCard, Avatar, SuggestedUsers, CreatePost, and DevStatus components with Lucide icons.
- [x] Added original local SVG feed imagery and avatars with provenance documentation.
- [x] Added BeforePost and CommentPilot preview entry points and report/block controls.
- [x] Kept unfinished navigation clearly labeled; no public messaging or real user discovery.
- [ ] Browser viewport checks at 375px, 768px, and 1440px. Earlier attempt was blocked by an occupied Vite port.

## Day 2 — Phase B: Database foundation

- [x] Centralized eight fictional identities and synthetic preview posts in `src/brand.js`: Aryan Chaudhary (`aryanch`), Nishtha Sharma (`nishthasharma`), Yash Mathur (`yashmathur`), Alok Pal (`alokpal`), Shreya Saravanan (`shreyasaravanan`), Avni Bansal (`avnibansal`), Palak Jain (`palakjain`), and Neha Satish (`nehasatish`).
- [x] Added fictional biographies and original local avatar illustrations; the preview data is not sent to or persisted by the API.
- [x] Added SQLAlchemy 2.x SQLite engine/session configuration and Alembic migrations.
- [x] Added User, Post, Comment, Like, Follow, SavedPost, Report, Block, and future AnalysisResult models.
- [x] Added primary/foreign keys, timestamps, indexes, username/email and relationship uniqueness constraints, and self-follow/self-block checks.
- [x] Enabled SQLite foreign key enforcement in application and migration connections.
- [x] Applied the initial Alembic migration to the default local database. It contains the schema only: zero users and zero posts.
- [x] Added automated migration/schema, persistence, FK, duplicate relationship, self-relation, username/email uniqueness, and health tests using isolated temporary SQLite files.
- [x] Documented Windows setup and migration commands in README.md.

## Verification results

- Python: 3.11.9; installed project-local SQLAlchemy 2.1.10 and Alembic 1.20.1.
- Alembic `upgrade head`: passed for the default local database and for isolated test databases.
- Alembic `current`: verified the default database is at revision `f27b86fdd538` (head); `alembic check` reports no new upgrade operations.
- Default local database schema: verified `alembic_version`, `users`, `posts`, `comments`, `likes`, `follows`, `saved_posts`, `reports`, `blocks`, and `analysis_results`; user and post counts both 0.
- Backend suite: **6 passed**, using `.venv\Scripts\python.exe -m pytest`.
- Frontend production build: **passed**, Vite 7.3.8, using `npm run build`.
- `git diff --check`: passed.
- Starlette TestClient emits a known deprecation warning about using httpx with `starlette.testclient`; tests pass.
- Browser checks at 375px, 768px, and 1440px and a visual frontend/API status check remain unverified.

## Not implemented / next work

- Registration, login, password hashing flow, public discovery, and social API endpoints.
- Persisted feed interactions, upload/storage, moderation workflows, or external social integrations.
- Sentiment/opinion model implementation and evaluation; AnalysisResult is schema foundation only.
- Responsive browser QA and accessible interaction review.
- Commercial clearance for the provisional Vibly name.

No real accounts or demo identities were inserted in the database. Nothing has been committed or pushed.
