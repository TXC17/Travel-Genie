# Travel Genie — Audit Change Log

Every file modified or added during the Final Autonomous End-to-End Examination Readiness Audit, the defect resolved, and how each change was verified.

> **Git Discipline:** Zero commits, pushes, merges, branch switches, or destructive Git commands were executed. All changes remain cleanly in the working tree on `feature/travel-genie-enhancements` (base HEAD `07ebb3a`).

---

## Modified Source Files

| File | Defect ID | Change Summary | Verification |
|------|-----------|----------------|--------------|
| `backend/app/core/config.py` | DEF-04 | Resolve project-root `.env` via `Path(__file__).resolve()...` fallback tuple so running Uvicorn from `backend/` still loads root environment settings. | Verified config loads without error from both `root` and `backend/` cwd; backend server starts cleanly. |
| `backend/app/schemas/trip.py` | DEF-01 | Added `PersistedItineraryItemSchema`, `PersistedItineraryDaySchema`, `PersistedItinerarySchema`, and `itineraries` field on `TripDetailResponse`. | `test_get_trip_returns_sorted_itineraries_and_latest_id` PASSED; live `GET /trips/{id}` returns full nested itinerary hierarchy. |
| `backend/app/services/trip_service.py` | DEF-01, DEF-02 | Enforced ownership / `TripMember` check in `get_trip_by_id()` (fixes IDOR); sorted `itineraries` by `(is_current DESC, version DESC, created_at DESC)` and fixed `latest_itinerary_id` to point to the current/latest version instead of oldest `[0]`. | `test_get_trip_idor_cross_user_denied`, `test_get_trip_returns_sorted_itineraries_and_latest_id`, and live cross-user HTTP 403 checks PASSED. |
| `backend/app/services/chat_service.py` | DEF-03, DEF-05 | Verified `trip.creator_id == user_id` when `request.trip_id` is passed to `create_session()` (fixes IDOR); assigned `optimized_itinerary.trip_id = session.trip_id` after persistence so Chat links open the right trip. | `test_chat_session_link_other_users_trip_denied`, `test_get_trip_returns_sorted_itineraries_and_latest_id`, and live Scenario 8 PASSED. |
| `backend/app/algorithms/conversation.py` | DEF-06 | Fixed `"k"` budget multiplier bug (previously matched any word containing letter `k` like `trekking`/`bike`/`walk`); stripped party-size phrases before standalone duration matching; preserved `start_date`, `travel_month`, `max_daily_travel_hours`, and `budget_tier` during contextual merging. | `test_nlu_budget_not_multiplied_by_letter_k_in_words`, `test_nlu_party_size_not_misread_as_duration`, `test_nlu_contextual_merge_preserves_dates_and_month`, and all 16 `test_chat.py` tests PASSED. |
| `backend/app/algorithms/recommender.py` | DEF-08, DEF-11 | Added canonical alias mapping (`religious → culture_religious`, `beach → coastal`) in `compute_interest_similarity()`; added deterministic `str(item[1].id)` tie-breaker to `rank_attractions()`. | `test_recommender_religious_interest_matches_culture_religious`, `test_deterministic_tie_breaking_recommender`, live Goa sensitivity check, and all 16 `test_recommender.py` tests PASSED. |
| `backend/app/algorithms/route_optimizer.py` | DEF-11, DEF-17 | Fixed protobuf `Duration` bug (`search_parameters.time_limit.FromMilliseconds(500)` instead of nonexistent `.milliseconds = 500`) so Google OR-Tools actually executes instead of silently falling back to Held-Karp; added deterministic `(score, str(a.id))` pruning tie-breaker. | `test_ortools_solver_executes_without_silent_fallback` PASSED; `verify_algorithms.py` confirmed `solver=OPTIMAL_ORTOOLS`; all 20 `test_optimization.py` tests PASSED. |
| `backend/app/services/pipeline_service.py` | DEF-07 | Persisted `item.item_admission_fee if item.item_admission_fee is not None else 0.0` into non-nullable `ItineraryItem.item_cost` column to prevent `IntegrityError` HTTP 500 on unknown admission fees. | `test_pipeline_persist_unknown_admission_fee_no_crash` PASSED. |
| `backend/app/services/accommodation_service.py` | DEF-11, DEF-12 | Updated `_extract_itinerary_day_waypoints()` to order by `is_current DESC, version DESC, created_at DESC`; added deterministic `str(item.accommodation.id)` tie-breaker. | All 29 `test_accommodations.py` tests and live itinerary-aware accommodation query PASSED. |
| `backend/app/routers/accommodations.py` | DEF-09 | Caught `pydantic.ValidationError` in `GET /recommendations/query` and returned JSON-serializable HTTP 422 instead of unhandled HTTP 500. | `test_accommodation_query_endpoint_invalid_dates_returns_422` and live Scenario 9c PASSED. |
| `frontend/src/pages/ItineraryPage.tsx` | DEF-01, DEF-13d | Properly reconstructed persisted `TripDetailResponse.itineraries[0]` into `MultiDayTripOptimizationResponse` (including `LEISURE_DAY` detection, `optimization_metrics` defaults, `item_admission_fee`, and `admission_fee_status`); changed header label from "Sightseeing Days" to "Days". | `npm run build` PASSED (0 TS errors); live browser reload check tracked in `TEST_RESULTS.md`. |
| `frontend/src/pages/ChatPage.tsx` | DEF-05 | Stored `persisted_itinerary_id` and `extracted_constraints` from chat responses and passed them to `/itinerary/:id` on navigation. | `npm run build` PASSED (0 TS errors); live browser check tracked in `TEST_RESULTS.md`. |
| `frontend/src/pages/TripPlannerPage.tsx` | DEF-13a, DEF-15 | Rendered `Fee Unverified` instead of `Free Entry 🎉` when `entry_fee` is `null`/`undefined`; cleared stale `recommendations` when destination changes. | `npm run build` PASSED (0 TS errors). |
| `frontend/src/pages/LandingPage.tsx` | DEF-10 | Updated Phase 7 card description to honestly reflect deterministic rule-based NLU/NLG with configurable Gemini readiness. | `npm run build` PASSED (0 TS errors). |
| `frontend/src/components/map/MapComponent.tsx` | DEF-13b | Guarded `accommodation.rating` null/zero values to display `Guest ratings unavailable` instead of ` / 5.0`. | `npm run build` PASSED (0 TS errors). |
| `frontend/src/components/accommodation/AccommodationPicker.tsx` | DEF-13c, UI-01 | Switched `computeCheckOutDate` to UTC date arithmetic (`Date.UTC` / `setUTCDate`); replaced invalid `dark:bg-neutral-850` with `dark:bg-neutral-800` for readable dark-mode filter pills. | `npm run build` PASSED; live browser dark-mode re-check PASSED. |
| `frontend/src/components/accommodation/AccommodationCard.tsx` | UI-01 | Replaced invalid `dark:bg-neutral-850` with `dark:bg-neutral-800` on tier strip and metric boxes for dark-mode contrast. | `npm run build` PASSED; live browser dark-mode re-check PASSED. |
| `frontend/src/components/chat/ChatWidget.tsx` | UI-02 | Deferred `initSession()` until `isOpen` is true so visiting `/itinerary/:id` no longer creates empty `AI Travel Assistant` chat sessions automatically. | `npm run build` PASSED; live browser re-check confirmed 0 auto-created sessions. |
| `frontend/src/components/itinerary/DeferredAttractionsCard.tsx` | UI-05 | Fixed singular/plural label (`1 Stop Deferred` vs `N Stops Deferred`). | `npm run build` PASSED. |
| `frontend/src/pages/DashboardPage.tsx` | UI-01, UI-03 | Removed duplicate `+` and chat emoji beside Lucide icons; replaced invalid `dark:hover:bg-neutral-850` with `dark:hover:bg-neutral-800`. | `npm run build` PASSED; live browser re-check PASSED. |
| `backend/app/services/intercity_transport_service.py` | UI-04 | Fixed duplicate phrasing `"Balanced balance"` → `"Balanced trade-off"`. | `test_intercity_transport.py` (13/13) and live E2E PASSED. |

---

## Added Test & Backup Files

| Path | Purpose |
|------|---------|
| `backend/tests/test_audit_regression.py` | 11 new regression tests covering DEF-01, DEF-02, DEF-03, DEF-05, DEF-06, DEF-07, DEF-08, DEF-09, DEF-11, and DEF-17. |
| `database_backups/backend_travel_genie_backup_20261222_235718.db` | Pre-audit backup of `backend/travel_genie.db` before idempotent accommodation seeding. |
| `database_backups/root_travel_genie_backup_20261222_235718.db` | Pre-audit backup of root `travel_genie.db`. |

---

## Database Data Change (Non-Destructive)
- Ran idempotent `seed_database(db)` against `backend/travel_genie.db` to populate the **20 missing `accommodations` rows** (all existing 5 users, 17 trips, 17 itineraries, 52 days, 116 items, 46 chat sessions, and 20 chat messages were preserved intact; `PRAGMA integrity_check = ok`, `PRAGMA foreign_key_check = OK`).
