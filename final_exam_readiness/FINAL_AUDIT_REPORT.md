# Travel Genie — Final Autonomous End-to-End Audit Report

**Audit Date:** December 22–23, 2026
**Repository Branch:** `feature/travel-genie-enhancements` (base HEAD `07ebb3a`, uncommitted working tree)
**Target Milestone:** Final External University Examination & Live Demonstration

---

## 1. Executive Summary

A complete end-to-end audit of **Travel Genie – AI-Driven Optimized Travel Itinerary Generation** was executed across backend services, security/authorization, core algorithms (MCDM, K-Means++, Google OR-Tools / Held-Karp), SQLite database integrity, REST APIs, React/TypeScript frontend, live running servers, and automated browser QA.

The audit uncovered and resolved **4 Critical** and **13 High/Medium/Low** defects — including three major examination showstoppers:
1. **Saved itineraries failed to reopen** (browser refresh or clicking a saved trip on Dashboard showed *"Itinerary Not Found"* because `GET /api/v1/trips/{id}` omitted `itineraries` and picked index `[0]`).
2. **Google OR-Tools was silently failing on 100% of multi-stop requests** (`search_parameters.time_limit.milliseconds = 500` raised a protobuf `AttributeError`, swallowed by `except Exception: pass`, forcing fallback to Held-Karp every time).
3. **Two Cross-User IDOR security vulnerabilities** allowed any authenticated user to read another user's trip or link a chat session to hijack/replan another user's trip.

After implementing surgical fixes, adding **11 new regression tests**, running **`150/150` backend pytest tests**, verifying **`37/37` live API/security/10-scenario checks**, building the frontend (`0` TS errors), and completing **2 live browser QA passes (`0` console errors)**:

> ## Final Examination Readiness Verdict: **READY FOR EXTERNAL EXAMINATION** *(with honestly documented limitations below)*

---

## 2. Defects Discovered & Resolved

- **Total Defects Discovered:** **22** (17 source-level/data/config defects + 5 browser-QA UI/copy polish items)
- **Total Defects Corrected:** **20** (2 low-risk architectural notes documented honestly as known limitations rather than risky pre-exam rewrites)
- **Critical Defects Remaining:** **0**
- **High-Priority Defects Remaining:** **0**

| ID | Severity | Component | Root Cause | Resolution & Status |
|----|----------|-----------|------------|---------------------|
| DEF-01 | **CRITICAL** | `schemas/trip.py`, `trip_service.py`, `ItineraryPage.tsx` | `GET /trips/{id}` omitted `itineraries` and returned oldest `[0]` as `latest_itinerary_id`; refreshing `/itinerary/:id` or opening from Dashboard showed *"Itinerary Not Found"*. | **FIXED** — Serialized nested `itineraries` ordered `(is_current DESC, version DESC)`, fixed `latest_itinerary_id`, reconstructed persisted days/items cleanly in `ItineraryPage.tsx`. |
| DEF-02 | **CRITICAL** | `trip_service.py` | `get_trip_by_id()` ignored `user_id`, allowing cross-user read of private trips (IDOR). | **FIXED** — Enforced `creator_id == user_id` or `TripMember` check; returns HTTP 403. |
| DEF-03 | **CRITICAL** | `chat_service.py` | `create_session()` accepted arbitrary `request.trip_id` without ownership check (IDOR leading to trip overwrite via replanning). | **FIXED** — Verified trip exists and belongs to `user_id`; returns HTTP 403 otherwise. |
| DEF-04 | **CRITICAL** | `backend/travel_genie.db`, `core/config.py` | Active `backend/travel_genie.db` had 0 accommodations; `config.py` used relative `.env`, ignoring root `.env` when run from `backend/`. | **FIXED** — Backed up both DBs, idempotently seeded 20 accommodations into `backend/travel_genie.db`, resolved root `.env` reliably in `config.py`. |
| DEF-17 | **CRITICAL** | `algorithms/route_optimizer.py` | `search_parameters.time_limit.milliseconds = 500` raised protobuf `AttributeError`, silently caught and forcing 100% fallback to Held-Karp instead of OR-Tools. | **FIXED** — Replaced with `FromMilliseconds(500)`. Verified `OPTIMAL_ORTOOLS` live + added regression test. |
| DEF-05 | **HIGH** | `chat_service.py`, `ChatPage.tsx` | `optimized_itinerary.trip_id` remained `None` in chat responses; `ChatPage` navigated with wrong `itinerary_id` and dropped `constraints`. | **FIXED** — Assigned `optimized_itinerary.trip_id = session.trip_id` and passed `persisted_itinerary_id` + `extracted_constraints`. |
| DEF-06 | **HIGH** | `algorithms/conversation.py` | `"k" in text_lower` multiplied budget by 1000 for words like `trekking`/`bike`/`walk`; `"for 2 people"` misread as 2 days; merge dropped `start_date`/`travel_month`/`budget_tier`/`max_daily_travel_hours`. | **FIXED** — Scoped `k` multiplier strictly to budget regex capture, stripped party-size phrases before standalone duration matching, preserved all fields on merge. |
| DEF-07 | **HIGH** | `services/pipeline_service.py` | Non-nullable `ItineraryItem.item_cost` crashed with `IntegrityError` (HTTP 500) if attraction `entry_fee` was `None`. | **FIXED** — Persisted `item_admission_fee if not None else 0.0` with regression test. |
| DEF-08 | **HIGH** | `algorithms/recommender.py` | UI interest `"religious"` never matched dataset category `"culture_religious"` (`0.00` interest score). | **FIXED** — Added canonical alias mapping (`religious → culture_religious`, `beach → coastal`). |
| DEF-09 | **HIGH** | `routers/accommodations.py` | Raw `pydantic.ValidationError` in `GET /recommendations/query` caused HTTP 500 on invalid dates. | **FIXED** — Caught `ValidationError` and returned JSON-serializable HTTP 422. |
| DEF-10 | **MEDIUM** | `LandingPage.tsx`, viva truthfulness | `LandingPage` claimed live Gemini NLU/NLG while `ConversationalEngine` is currently 100% rule-based/template-based. | **FIXED** — Updated copy honestly and documented thoroughly for viva. |
| DEF-11 | **MEDIUM** | `recommender.py`, `accommodation_service.py`, `route_optimizer.py` | Equal-score tie-breaking depended on arbitrary query/list order. | **FIXED** — Added deterministic `str(id)` tie-breakers in all 3 modules. |
| DEF-12 | **MEDIUM** | `accommodation_service.py` | `_extract_itinerary_day_waypoints()` ordered by `created_at DESC` instead of `is_current DESC, version DESC`. | **FIXED** — Orders current/highest version first. |
| DEF-13 | **MEDIUM** | `TripPlannerPage.tsx`, `MapComponent.tsx`, `AccommodationPicker.tsx`, `ItineraryPage.tsx` | Null `entry_fee` displayed `"Free Entry"`; null hotel rating showed `" / 5.0"`; local `setDate` timezone shift; `"Sightseeing Days"` label for leisure days; nights mismatch (`-1` vs `durationDays`). | **FIXED** — All 5 targeted UI/consistency fixes applied and verified. |
| DEF-15 | **LOW** | `TripPlannerPage.tsx` | Stale MCDM `recommendations` persisted after changing destination on Step 1. | **FIXED** — Clears `recommendations` on destination switch. |
| UI-01 | **MEDIUM** | `AccommodationPicker.tsx`, `AccommodationCard.tsx`, `LandingPage.tsx`, `TripPlannerPage.tsx`, `DashboardPage.tsx` | Invalid Tailwind class `dark:bg-neutral-850` caused white-on-white unreadable pills/cards in Dark Mode. | **FIXED** — Replaced all occurrences with `dark:bg-neutral-800`; re-verified in live browser. |
| UI-02 | **MEDIUM** | `ChatWidget.tsx` | Auto-created empty `"AI Travel Assistant"` DB chat sessions on every mount of `/itinerary/:id`. | **FIXED** — Only creates session when widget is actually opened (`isOpen`); re-verified in live browser. |
| UI-03 | **LOW** | `DashboardPage.tsx` | Duplicate `+ + Plan New Trip` and `💬 💬 AI Assistant` labels next to Lucide icons. | **FIXED** — Cleaned labels; re-verified in live browser. |
| UI-04 | **LOW** | `intercity_transport_service.py` | Duplicate phrase `"Balanced balance of..."` in recommendation reason. | **FIXED** — Changed to `"Balanced trade-off of..."`. |
| UI-05 | **LOW** | `DeferredAttractionsCard.tsx` | Pluralization bug `"1 Stops Deferred"`. | **FIXED** — Singular/plural aware (`1 Stop Deferred`). |

---

## 3. Remaining Known Limitations (Honestly Documented — Not Hidden)

1. **Google Gemini API is NOT invoked live in runtime:** `GEMINI_API_KEY`, `GEMINI_MODEL`, and `google-genai` are configured, but `backend/app/algorithms/conversation.py` executes deterministic rule-based NLU and template NLG. This prevents hallucinations and works 100% offline.
2. **Estimated road distances (not live road routing):** Distances use `Haversine × 1.30` detour factor and are explicitly labeled as estimates in UI and API metadata.
3. **Curated static datasets (no live booking/availability):** 4 destinations, 40 attractions, 20 accommodations with provenance metadata; `goa-santana-beach-resort` (₹3,200/night) carries an `Ultra-Budget` classification from curated provenance data.
4. **Intra-day rate table divergence (LOW):** `route_optimizer.py` uses hardcoded `TRANSPORT_RATES` / `TRANSPORT_SPEEDS_KMH` that differ slightly from `data/transport_rates.json` (e.g., `rental` ₹400 + ₹12/km vs ₹1,200/day + ₹6/km). Left unchanged intentionally to avoid altering existing regression-tested cost expectations right before the exam.
5. **Persisted `ItineraryDay` schema omits hotel legs & deferred list:** Because no destructive migration was performed, reopening a saved trip from DB shows all scheduled days, items, costs, and map markers, while in-memory `accommodation_origin_leg`/`return_leg` and `deferred_attractions` only display immediately after generation.
6. **Development `SECRET_KEY` in `.env`:** Local `.env` uses the dev default secret key — acceptable for local university demonstration, must be rotated before any real internet deployment.
7. **Chat floating button overlap (minor CSS):** At `1280×800` when scrolled specifically beside the top-right corner of the map container, the floating `AI Assistant` pill can overlap the map corner.
8. **OR-Tools latency trade-off:** Enabling real OR-Tools (`GUIDED_LOCAL_SEARCH`, 500 ms limit per multi-stop day) increases multi-day generation from ~90 ms (Held-Karp) to ~0.6–2.6 seconds — well within the 15s Axios timeout and fast for live demo.
9. **Dual SQLite files:** Root `travel_genie.db` (older, 0 trips, empty `alembic_version`) and active `backend/travel_genie.db` (alembic `0002_add_accommodations`, 20 accommodations, 17 trips, 5 users) both remain backed up and intact; always start backend from `backend/` so `backend/travel_genie.db` is used.

---

## 4. Verification Summary

- **Backend pytest suite:** `150 passed, 0 failed` (61.90s)
- **Frontend production build (`tsc && vite build`):** `PASS` (2.83s, 0 TypeScript errors)
- **Live E2E API + Security + 10-Scenario suite:** `37/37 PASSED, 0 FAILED` (17s)
- **Live Browser QA (2 passes):** All core journeys + direct reload persistence + dark mode contrast + no auto-created chat sessions **PASSED** (`0` console errors, `0` failed backend requests)
- **Database integrity:** `integrity_check = ok`, `foreign_key_check = OK`
- **Git hygiene:** `git diff --check` clean; zero commits/pushes executed.

---

## 5. Final Verdict

**READY FOR EXTERNAL EXAMINATION**

All critical and high-priority defects are resolved and verified via automated tests, live API scenarios, and live browser QA. Follow `final_exam_readiness/DEMO_GUIDE.md` (primary: **3-day Hampi**, backup: **3-day Coorg**) and review `final_exam_readiness/TECHNICAL_VIVA_GUIDE.md` before tomorrow's presentation.
