# Change Log — Nationwide Destination Expansion

## Data Files Modified / Created
- Created `data/destination_aliases.json` (all 36 canonical destinations + aliases + island/railhead profiles).
- Created 32 new files under `data/attractions/<dest_id>.json` (358 attractions/experiences).
- Updated `data/destinations.json` (4 → 36 destinations; existing 4 untouched).
- Updated `data/attraction_categories.json` (5 → 11 categories; existing 5 untouched).
- Updated `data/seasonal_climate.json` (48 → 432 records; existing 48 untouched).
- Appended 2 missing workbook highlights to `data/attractions/goa.json` (`goa_miramar_beach`, `goa_immaculate_conception_church`) and 1 area-anchor experience to `data/attractions/coorg.json` (`coorg_coffee_estate_walk`); all 40 original records untouched.
- Updated `data/accommodations.json` (20 → 62 properties; existing 20 untouched).
- Updated `data/intercity_routes.json` (15 → 28 corridors; existing 15 untouched).

## Backend Files Modified
- `backend/app/utils/seed.py` (preserve JSON seasonal provenance instead of hardcoding IMD; sorted deterministic attraction seeding).
- `backend/app/algorithms/recommender.py` (expanded aliases, honest neutral priors for `entry_fee_status=="unknown"` & `rating_status=="unavailable"`, excursion/permit explanations).
- `backend/app/algorithms/route_optimizer.py` (unknown fee status, area-anchor/permit/closure visit notes, `crowd_level="Not measured"`).
- `backend/app/services/pipeline_service.py` (alias resolution + canonical `dest.id` persistence fix, dedicated day excursion separation & 1-day deferral).
- `backend/app/services/intercity_transport_service.py` (dynamic canonical destinations/aliases, Sri Vijaya Puram island no-road/no-rail rules, dynamic 404 message, `None` road_dist guard).
- `backend/app/services/accommodation_service.py` (respect `provenance.rating_status == "unavailable"`).
- `backend/app/algorithms/conversation.py` (dynamic 36-destination longest-first alias NLU, expanded interest keywords, AUDIT-01 cost label, honest unknown fee text).
- `backend/app/services/chat_service.py` (dynamic help message).
- `backend/app/services/destination_service.py`, `backend/app/routers/destinations.py`, `backend/app/services/attraction_service.py` (`?q=` alias search, `?state=` filter, canonical alias resolution).

## Frontend Files Modified
- `frontend/src/types/index.ts` (added optional `provenance` field to `Attraction`).
- `frontend/src/services/destinationService.ts` (optional `q` & `state` params).
- `frontend/src/pages/TripPlannerPage.tsx` (36 destination icons, search by name/state/alias, state dropdown, compact 3-col scrollable grid, 6 new interest chips).
- `frontend/src/pages/LandingPage.tsx` (search bar + Top 8 / Explore All 36 toggle).
- `frontend/src/pages/DashboardPage.tsx` (clean snake_case display fallback).
- `frontend/src/pages/ChatPage.tsx`, `frontend/src/components/chat/ChatMessageRenderer.tsx` (36-destination welcome text & diverse chips).
- `frontend/src/components/layout/Footer.tsx` (updated Curated Scope to 36 Indian destinations).
- `frontend/src/components/accommodation/AccommodationCard.tsx` (respect `provenance.rating_status === 'unavailable'`).
- `frontend/src/components/itinerary/DayScheduleCard.tsx` (`Nearby Excursion`, `Dedicated Excursion`, `Permit Required`, `Experience` badges).

## Tests Modified / Created
- Created `backend/tests/test_expansion.py` (8 comprehensive tests covering traceability, uniqueness, search/aliases, honest provenance, island transport, Leh Pangong Tso excursion handling, chat NLU, and all 36 destinations end-to-end).
- Updated exact-count assertions in `backend/tests/test_seed.py`, `backend/tests/test_destinations_attractions.py`, `backend/tests/test_recommender.py`, and `backend/tests/test_chat.py`.

## Deliverables Created
- All 14 files in `destination_expansion/` plus raw benchmark output `destination_expansion/e2e_and_perf_raw.json`.
