# Accommodation Dataset Expansion — Baseline Report

**Branch:** `feature/nationwide-accommodation-expansion`
**Base Commit:** `80984aa feat: implement dynamic trip budgeting and large-group accommodation planning`
**Baseline Date:** 2026-12-25
**Active Runtime Database:** `backend/travel_genie.db` (Alembic revision `0002_add_accommodations`)

> [!NOTE]
> An older unused `travel_genie.db` exists at the repository root. All seeding, verification, and QA checks in this expansion explicitly target `backend/travel_genie.db` (or isolated copies of it).

## 1. Database Backup & Integrity

- **Backup Path:** `C:\Users\kesha\.gemini\antigravity\brain\9cf5bd6b-8af8-4ca3-bb68-5797c786c3dc\scratch\travel_genie_backup_pre_acc_expansion.db`
- **Backup Size:** `1,667,072` bytes (created via `sqlite3.Connection.backup()`)
- **PRAGMA integrity_check:** `ok`
- **PRAGMA foreign_key_check:** `[]` (0 violations)
- **Alembic revision:** `0002_add_accommodations`

## 2. Initial Table Counts

| Table | Count |
| --- | ---: |
| `destinations` | 36 |
| `attractions` | 401 |
| `attraction_categories` | 11 |
| `seasonal_data` | 432 |
| `accommodations` | 62 |
| `users` | 6 |
| `trips` | 22 |
| `trip_preferences` | 22 |
| `itineraries` | 22 |
| `itinerary_days` | 71 |
| `itinerary_items` | 150 |
| `chat_sessions` | 48 |
| `chat_messages` | 26 |
| `trip_members` | 0 |
| `user_votes` | 0 |
| `alembic_version` | 1 |

## 3. Initial Accommodation Distribution (62 Properties across 36 Destinations)

- **4 destinations with 5 properties (20 total):** `coorg`, `dandeli`, `goa`, `hampi` (all 20 carry ratings in provenance with `rating_status` unset and `review_count: null`).
- **1 destination with 3 properties (3 total):** `jaipur`.
- **8 destinations with 2 properties (16 total):** `alappuzha`, `darjeeling`, `delhi`, `kochi`, `manali`, `rishikesh`, `srinagar`, `udaipur`.
- **23 destinations with 1 property (23 total):** `agra`, `ahmedabad`, `amritsar`, `bengaluru`, `bhopal`, `bhubaneswar`, `chandigarh`, `chennai`, `gangtok`, `hyderabad`, `jaisalmer`, `kolkata`, `leh`, `madurai`, `mumbai`, `munnar`, `mysuru`, `puducherry`, `sawai_madhopur`, `shillong`, `sri_vijaya_puram`, `varanasi`, `visakhapatnam`.
- **Note on Placeholder Ratings:** All 42 expansion properties currently have `rating: 4.0` paired with `provenance.rating_status: "unavailable"`. Existing recommendation logic checks `rating_status != "unavailable"` so they are displayed honestly as `"Guest ratings unavailable"`. For newly added properties without verified ratings, `rating` will be stored as `null`.

## 4. Schema Constraints Identified

- `accommodations.id`: `String(60)` PK (all new IDs must be `<= 60` chars and unique; existing 62 max length is 38).
- `accommodations.destination_id`: `String(50)` FK -> `destinations.id` (`ON DELETE CASCADE`).
- `accommodations.name`: `String(150)` NOT NULL.
- `accommodations.price_per_night`: `Float` NOT NULL (no `0` placeholders for unknown pricing; per-bed dorm-only stays store `price_per_bed` in provenance + `pricing_model: "per_bed"` and explicitly set `price_status` rather than fabricating a private-room tariff).
- `accommodations.rating`: `Float` NULLABLE (`null` when unverified).
- `accommodations.provenance`: `JSON` NOT NULL (holds extended metadata: `locality`, `address`, `pricing_model`, `price_per_bed`, `price_range_min`, `price_range_max`, `verified_total_capacity`, `rating_scale`, `rating_source`, `review_count`, `star_classification`, `official_website`, `source_urls`, `pricing_status`, `rating_status`, `coordinate_verification_status`, `last_verified_date`, `booking_note`, etc. — exposed via non-breaking ORM `@property` getters and Pydantic response fields without destructive migrations).

## 5. Baseline Test & Build Snapshot

- **Frontend Production Build (`tsc && vite build`):** PASSED (`dist/assets/index-DfDNX1X7.js`, `637.67 kB`, `3.08s`, 1 non-blocking chunk-size warning).
- **Backend Pytest Suite:** Running (`221` collected tests; final count recorded in `TEST_RESULTS.md` and updated here upon completion).

## 6. Hardcoded Dataset-Snapshot Tests Flagged for Batch 9

Four existing tests contain hardcoded assumptions about the pre-expansion 62-property dataset:
1. `backend/tests/test_accommodations.py` (`test_accommodation_recommendations_category_ultra_luxury`): asserts Hampi Ultra-Luxury `len == 1`.
2. `backend/tests/test_group_accommodation.py` (`test_goa_19_travellers_60k_no_silent_empty_and_sensible_ranking`, `test_goa_19_travellers_150k_and_500k`): asserts Goa total count `== 5` and `goa-old-quarter-hostel` is lowest-cost at ₹30,000.
3. `backend/tests/test_group_accommodation.py` (`test_missing_category_on_single_property_destination`): asserts Mumbai Ultra-Budget returns `NO_CATEGORY_MATCH` (`[]`).
4. `backend/tests/test_expansion.py` (`test_honest_unknown_fee_and_unavailable_rating_handling`): asserts all Jaipur accommodations say `"unavailable"` in `match_reasons`.

These behavioral invariants will be preserved using honest fixtures/assertions in Batch 9 without weakening test coverage or starving real destination data.


## Final Verified Baseline Pytest Run

`221 passed, 15 warnings in 203.01s (0:03:23)` (exit code 0).
