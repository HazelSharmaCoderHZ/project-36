# Vibly - Project 36 Progress

## Product identity and constraints

- Academic project: **Project 36 - Large-Scale Social Media Sentiment and Opinion Mining**.
- Provisional product name: **Vibly**, pending commercial name clearance.
- Tagline: **Share better. Connect smarter.**
- Instagram-inspired social platform; clean white UI; `#635BDB` accent.
- Essential product features: image posts, profiles, likes, comments, follows, and user search. BeforePost and CommentPilot are the planned AI differentiators.
- Budget ?0; 30 days at 90 minutes/day; sole developer; Windows; 16 GB RAM; Intel UHD Graphics 620; CPU-first ML; no paid APIs or Hadoop.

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
- [ ] Exact responsive viewport checks at 1366?768, 1440?900, 1920?1080, 768px, and 375px have not been individually confirmed.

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
