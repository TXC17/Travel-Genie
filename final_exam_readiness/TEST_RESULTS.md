# Travel Genie — Automated & Live Test Results

> All results below were executed directly on Windows (PowerShell 5.1, Python 3.13.9, Node.js v24.21.0, npm 11.19.0) during the final audit. No result is claimed without actual execution.

---

## 1. Backend Automated Test Suite (`pytest`)

- **Command Executed:**
  ```powershell
  backend\venv\Scripts\python.exe -m pytest backend/tests/ -q
  ```
- **Final Result:** **`150 passed, 0 failed, 15 warnings in 61.90s`** (exit code `0`)
  - Baseline before audit: 139 tests passing (on HEAD `07ebb3a`).
  - Added during audit: **11 new regression tests** in `backend/tests/test_audit_regression.py`.
- **Breakdown by Test Module:**
  | Test Module | Tests | Status |
  |-------------|-------|--------|
  | `test_accommodations.py` | 29 | PASS |
  | `test_audit_regression.py` | 11 | PASS |
  | `test_auth.py` | 6 | PASS |
  | `test_chat.py` | 16 | PASS |
  | `test_clustering.py` | 15 | PASS |
  | `test_destinations_attractions.py` | 4 | PASS |
  | `test_health.py` | 2 | PASS |
  | `test_intercity_transport.py` | 13 | PASS |
  | `test_migration.py` | 2 | PASS |
  | `test_models.py` | 4 | PASS |
  | `test_optimization.py` | 20 | PASS |
  | `test_phase8_pipeline.py` | 7 | PASS |
  | `test_recommender.py` | 16 | PASS |
  | `test_seed.py` | 3 | PASS |
  | `test_trips.py` | 2 | PASS |
  | **Total** | **150** | **100% PASS** |
- **Warnings:** 15 non-blocking deprecation warnings (Starlette `httpx`/`BlockingPortal`/`HTTP_422_UNPROCESSABLE_ENTITY`, SWIG/OR-Tools builtins, Alembic `path_separator`).

---

## 2. Frontend Production Build & TypeScript Check

- **Command Executed:**
  ```powershell
  cd frontend
  npm run build
  ```
  (runs `tsc && vite build`)
- **Final Result:** **`PASS` in 2.83s, 0 TypeScript errors, 0 Vite build errors**
- **Bundle Output:**
  - `dist/index.html`: `1.06 kB` (`gzip: 0.59 kB`)
  - `dist/assets/index-DJ4osnFu.css`: `83.91 kB` (`gzip: 17.33 kB`)
  - `dist/assets/index-BkLn_-Qq.js`: `591.38 kB` (`gzip: 162.77 kB`)
- **Warning:** Existing non-blocking Vite chunk-size warning (`> 500 kB`).
- **Frontend Unit Tests:** None configured in `frontend/package.json`. (`npm run lint` script exists, not bundled with ESLint config.)

---

## 3. Quantitative Algorithm Verification

- **Command Executed:**
  `backend\venv\Scripts\python.exe verify_algorithms.py`
- **Results:**
  - **OR-Tools Active:** `ORTOOLS_AVAILABLE = True` → verified executing **`solver=OPTIMAL_ORTOOLS`** (previously silently fell back to `OPTIMAL_HELD_KARP` due to protobuf `Duration.milliseconds` bug — fixed and regression-tested!).
  - **MCDM Sensitivity:**
    - Hampi Nov top: *Vijaya Vittala Temple & Stone Chariot* (`composite=0.795, season=1.0`)
    - Hampi Jun top: *Virupaksha Temple* (`composite=0.681, season=0.55`)
    - Goa `beach` top: *Palolem Beach (Crescent Bay)* (`composite=0.861, interest=0.632`)
    - Goa `religious` top: *Basilica of Bom Jesus* (`composite=0.753, interest=0.316`) *(fixed alias mismatch!)*
    - Empty attraction list returns `[]` cleanly.
  - **K-Means Clustering (Hampi, 10 attractions, zero duplicates/omissions):**
    - `k=1`: `effective_k=1`, sizes `[10]`, inertia `29.939 km²`
    - `k=3`: `effective_k=3`, sizes `[1, 6, 3]`, inertia `4.528 km²`
    - `k=5`: `effective_k=5`, sizes `[1, 1, 2, 3, 3]`, inertia `1.045 km²`
    - `k=12`: `effective_k=10` (`is_k_adjusted=True`), sizes `[1]*10`, inertia `0.0 km²`
  - **OR-Tools / Route Optimization:**
    - Coorg Day 1: `OPTIMAL_ORTOOLS`, `41.306 km` (3 stops, 4 deferred for pace/hours).
    - Single-stop hotel round-trip: `FEASIBLE`, `0.064 km`, both `origin_leg` and `return_leg` present.

---

## 4. Live End-to-End API, Security & 10-Scenario Results

- **Target:** Live Uvicorn backend at `http://127.0.0.1:8000` (with OR-Tools fix active)
- **Summary:** **`37/37 PASSED, 0 FAILED`** (exit code `0`, duration `17s`)

| Category / Scenario | Result | Observed Evidence |
|---------------------|--------|-------------------|
| Health Check & OpenAPI `/docs` | PASS | `status=200, database=connected`; `/docs` `status=200` |
| CORS (`http://localhost:5173`) | PASS | `access-control-allow-origin: http://localhost:5173` |
| Auth (Register, Duplicate 409, Bad Password 401, Unauth 401, Invalid JWT 401, Password Hidden) | PASS | All 6 checks passed |
| SQL Injection Probe (`/destinations/hampi' OR '1'='1`) | PASS | Safely returned HTTP `404` |
| Cross-User IDOR (`GET/PUT/DELETE /trips/{id}`, `POST /chat/sessions` link) | PASS | All 4 rejected with HTTP `403` |
| Scenario 1: 3-day Hampi (2 pax, ₹15k, heritage) | PASS | 3/3 days, 8 stops, 2 deferred, 3 paid / 5 free, `4.966 km`, `2.67%` saved, ₹344.49, `['OPTIMAL', 'OPTIMAL_ORTOOLS']`, 2.1s |
| Scenario 2: 5-day Goa (4 pax, ₹40k, beach) | PASS | 5/5 days, 10 stops, 0 deferred, 2 paid / 8 free, `46.989 km`, ₹3,633.78, `['OPTIMAL', 'OPTIMAL_ORTOOLS']`, 0.6s |
| Scenario 3: 2-day Dandeli (2 pax, ₹12k, adventure) | PASS | 2/2 days, 3 stops, 5 deferred, 3 paid / 0 free, `20.719 km`, ₹3,340.78, `['OPTIMAL']`, 2.6s |
| Scenario 4: 3-day Coorg (2 pax, ₹18k, nature) | PASS | 3/3 days, 5 stops, 5 deferred, 4 paid / 1 free, `20.177 km`, **`19.05%` saved**, ₹823.90, `['OPTIMAL', 'OPTIMAL_ORTOOLS']`, 2.6s |
| Scenario 5: Low-budget solo Hampi (1 pax, ₹3k) | PASS | 2/2 days, 7 stops, 1 deferred, 3 paid / 4 free, `5.408 km`, **`25.91%` saved**, ₹146.63, `['OPTIMAL_ORTOOLS']`, 1.6s |
| Scenario 6: Luxury group Goa (6 pax, ₹120k) | PASS | 4/4 days, 8 stops, 2 deferred, 1 paid / 7 free, `45.166 km`, ₹4,293.67, `['OPTIMAL', 'OPTIMAL_ORTOOLS']`, 1.6s |
| Scenario 7: 12-day Dandeli (> attractions) | PASS | 12/12 days, 10 stops, **2 `LEISURE_DAY`s**, 8 paid / 2 free, ₹4,090.00 |
| Scenario 8: Chat Planning & Smart Replanning Sync | PASS | Same `trip_id`, `days=2`, `budget=12000.0`, `pace=Relaxed`, `end_date=2026-11-02`, `versions=2` |
| Scenario 9a–9d: Invalid Destination / Date / Stay Dates / Fresh Incomplete Chat | PASS | `404`, `422`, `422`, `is_clarification=True` |
| Scenario 10: Reopen Saved Itinerary (`GET /trips/{id}`) | PASS | `has_itinerary=True`, `itins=1`, `latest_matches=True` |
| Accommodation Recs (DB-backed, Itinerary-Aware, 3 Categories) | PASS | 5 Hampi options (`is_itinerary_aware=True`); Goa categories: 2/2/1, `rooms=2` for 4 pax |
| Intercity Transport (5 Corridors incl. unknown city fallback `Solapur`) | PASS | All 5 returned 6 modes with cheapest/fastest/best ranked |

---

## 5. Live Browser QA Audit Results (`http://127.0.0.1:5173`)

Executed via automated browser subagent across the live Vite frontend + FastAPI backend:
- **Pass 1 (Full End-to-End Journey):**
  1. Landing Page + Dark/Light toggle — **PASS**
  2. Registration & Auth Modal — **PASS** (`200/201 OK`)
  3. Trip Planner Wizard (Steps 1–3, Hampi, Intercity, Accommodations, MCDM Preview) — **PASS**
  4. Itinerary View (`/itinerary/:id`, metrics, deferred banner, Day 1–3 cards, Leaflet map, Day 1 / All Days filtering) — **PASS**
  5. **Direct Browser Reload (`F5`) on `/itinerary/:id`** — **PASS** (no "Itinerary Not Found", full itinerary & map reloaded)
  6. Dashboard & Saved Trip Reopen — **PASS**
  7. AI Chat Planning → Smart Replanning (3 days → 2 days, ₹15k → ₹12k) → View Map & Itinerary (2 Days) — **PASS**
  - **Console errors:** `0` | **App/backend HTTP failures:** `0`
  - **Third-party note:** 5 intermittent `net::ERR_ABORTED` on `tile.openstreetmap.org` during route changes while tiles were in flight (normal browser abort on navigation; tiles rendered visibly).
- **Pass 2 (Focused Re-Check After UI Fixes):**
  1. Dark-mode `AccommodationPicker` Category/Type pills & `AccommodationCard` metric boxes — **PASS** (crisp dark backgrounds & readable text)
  2. Dashboard welcome CTA buttons (`Plan New Trip`, `AI Assistant`) — **PASS** (no duplicate `+` or chat emoji)
  3. No auto-created empty `AI Travel Assistant` chat session when visiting `/itinerary/:id` — **PASS** (remained 8 sessions before & after; 0 `/chat/sessions` requests)
  - **Console errors:** `0`

---

## 6. Database Integrity & Hygiene

- Pre-audit backups saved in `database_backups/`.
- `backend/travel_genie.db`: `PRAGMA integrity_check = [('ok',)]`, `PRAGMA foreign_key_check = OK`, Alembic revision `0002_add_accommodations`, **20 accommodations** seeded idempotently, all pre-existing users/trips/itineraries preserved.
- `git diff --check`: **0 whitespace errors** (only standard Windows LF/CRLF warnings).

---

## 7. Checks Not Executed / Blockers
- **Live Google Gemini API calls:** Not executed because `ConversationalEngine` does not currently invoke the Gemini HTTP/SDK client in runtime code (rule-based NLU + template NLG run deterministically).
- **Frontend unit/lint suite:** No unit test runner is configured in `frontend/package.json` (`tsc && vite build` serves as static verification).
- **PostgreSQL deployment:** Not tested (environment uses SQLite; SQLAlchemy/Alembic schema is PostgreSQL-compatible).
