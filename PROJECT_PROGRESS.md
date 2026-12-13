# Project 36 — Day 1 Progress

## Day 2 — Phase A status

- [x] Replaced the foundation landing page with a responsive social feed interface.
- [x] Centralized app name, tagline, and palette in `src/brand.js`.
- [x] Added reusable Sidebar, MobileNavigation, Feed, PostCard, Avatar, SuggestedUsers, CreatePost, and backend DevStatus components.
- [x] Added Lucide React icons and locally stored original SVG demo feed/profile artwork. Asset provenance is documented in `docs/demo-assets.md`.
- [x] Added responsive desktop sidebar/feed/suggestions layout and compact mobile header/feed/fixed bottom navigation.
- [x] Added labeled preview navigation, composer with BeforePost preview entry point, and CommentPilot preview entry point on the current user's post.
- [x] Added report and block entry points in post options.
- [x] Preserved the real frontend request to the existing FastAPI health endpoint.
- [ ] Browser viewport checks at 375px, 768px, and 1440px (browser session could not be established: port 5173 is occupied by a process serving an unavailable/timeout response).
- [ ] Confirm API status visually while running the app in a browser.

### Phase A verification

- Backend: no changes made.
- Automated backend tests: passed, 1 test, using `.venv\Scripts\python.exe -m pytest`.
- Frontend production build: passed using `npm run build` (Vite 7.3.8; 2,236 modules transformed).
- Backend health endpoint: independently responded with `{"status":"ok","service":"project-36-api"}`.
- Responsive browser checks at 375px, 768px, and 1440px and visual frontend API-status check: not completed. Chrome and Edge are installed, but no browser automation package is present and an occupied Vite port prevented establishing the local page for inspection.
- No public messaging, real user discovery, or external AI calls were added. Feed identities are fictional. Likes, follows, comments, saving, and posting are local preview interactions only and are not persisted.
- The Starlette TestClient deprecation warning from Day 1 remains a known issue.

## Project identity and objectives

- Academic project: **Project 36 — Large-Scale Social Media Sentiment and Opinion Mining**.
- Working product name: **Vibly**. This is provisional pending commercial name clearance.
- Tagline: **Share better. Connect smarter.**
- Product direction: an Instagram-inspired social media application.
- Design direction: clean white UI with `#635BDB` as the primary accent colour.
- Essential social features: image-based posts, profiles, likes, comments, follows, and user search.
- Core AI differentiators: BeforePost and CommentPilot.
- Constraints: ₹0 budget, 30 days at 90 minutes per day (45 hours total), sole developer, Windows, 16 GB RAM, Intel UHD Graphics 620, CPU-first ML, no paid APIs or Hadoop.

These are project objectives. Social features and AI differentiators have not been implemented in the Day 1 foundation.

## Day 1 tasks

- [x] Inspect the repository and available runtime versions.
- [x] Create the React + Vite JavaScript application.
- [x] Configure Tailwind CSS v4 using its Vite plugin and CSS import.
- [x] Create the FastAPI application and `/api/health` endpoint.
- [x] Configure local CORS for the Vite development origins.
- [x] Add a frontend request that displays the actual backend health response.
- [x] Add project directories, Windows setup documentation, and environment examples.
- [x] Add an automated backend health endpoint test.
- [x] Install project-local dependencies and run the test and production build.
- [ ] Manually verify browser connection, disconnection, and reconnection states.

## Pending features

- Image-based posts, profiles, likes, comments, follows, and user search
- BeforePost and CommentPilot workflows
- Authentication, persistence, and social platform integrations
- Data ingestion and privacy-aware data handling
- Sentiment and opinion mining models, evaluation, and CPU performance profiling
- Big-data or federated-learning implementation, only if later justified by scope
- Expanded API and frontend test coverage
- Commercial clearance for the provisional Vibly name

## Verification status

- Repository/environment inspection: complete. The repository initially contained only a README. Available versions included Node.js v22.15.0, npm 11.3.0, and Python 3.11.9.
- Project-local dependency installation: complete in `node_modules/` and `.venv/`; no global packages or system settings were changed.
- Automated backend health test: **passed**, 1 test (`.venv\Scripts\python.exe -m pytest`). The endpoint returned the expected `status` and `service` fields through FastAPI's TestClient.
- Frontend production build: **passed**, Vite 7.3.8 (`npm run build`).
- Manual browser connection test: **not verified**. Starting the frontend and backend together timed out in this environment.
- Manual disconnection test: **not verified**; no browser check with the backend stopped was completed.
- Manual reconnection test: **not verified**; no browser check after restarting the backend was completed.
- CORS/browser behavior: **not verified** in a live browser session.

## Known issues and blockers

- Pytest passes with a Starlette deprecation warning: using `httpx` with `starlette.testclient` is deprecated; the warning recommends `httpx2`. Keep this visible and revisit compatibility when updating dependencies.
- The three manual connection-state checks and live CORS behavior remain unverified because the local services did not become ready together in this environment.
