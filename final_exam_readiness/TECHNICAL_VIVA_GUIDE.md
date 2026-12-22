# Travel Genie — Technical Viva Guide

> Every technical statement, formula, file path, and function name in this guide is verified directly against the current repository source code. Do **not** claim unimplemented features (for example, live Gemini API HTTP calls or live road-network APIs) as implemented.

---

## 1. System Architecture Overview

Travel Genie is a full-stack, deterministic travel itinerary optimization system with a **React + TypeScript** frontend, a **FastAPI (Python 3.13)** backend, and a **SQLite (SQLAlchemy 2.x + Alembic)** database.

### End-to-End Request Flow
```text
User Requirements (Wizard /plan or Chat /chat)
    │
    ▼
FastAPI Router (backend/app/routers/trips.py or chat.py)
    │
    ▼
PlanningPipelineService.optimize_itinerary_plan()  [backend/app/services/pipeline_service.py]
    ├── Stage 1: MCDMRecommender.rank_attractions()     [backend/app/algorithms/recommender.py]
    ├── Stage 2: SpatialDayClusterer.partition_days()   [backend/app/algorithms/clustering.py]
    │            + _rebalance_clusters() (AUDIT-09)
    ├── Stage 3: IntraDayRouteOptimizer.optimize_multi_day_trip() [backend/app/algorithms/route_optimizer.py]
    │            (OR-Tools RoutingModel + Held-Karp DP fallback)
    │            + Accommodation-aware origin/return legs
    │            + AUDIT-09 explicit LEISURE_DAY allocation
    ├── Stage 4: persist_itinerary() → SQLite via SQLAlchemy ORM
    └── Stage 5: ConversationalEngine.generate_explanation() [backend/app/algorithms/conversation.py]
    │
    ▼
React Frontend (ItineraryPage.tsx, DayScheduleCard.tsx, MapComponent.tsx,
                AccommodationPicker.tsx, IntercityTransportCard.tsx)
```

---

## 2. Core Modules & Source Map

| Layer | File | Key Class / Function |
|-------|------|---------------------|
| Entrypoint & CORS | `backend/app/main.py` | `app`, `lifespan`, exception handlers |
| Config & Env | `backend/app/core/config.py` | `Settings` (resolves root `.env` + fallback) |
| Auth & Security | `backend/app/core/security.py`, `dependencies.py` | `get_password_hash`, `verify_password`, `create_access_token`, `get_current_user` |
| Database & Migrations | `backend/app/database/session.py`, `backend/alembic/versions/` | `0001_initial_schema.py`, `0002_add_accommodations.py` |
| ORM Models | `backend/app/models/` | `User`, `Destination`, `SeasonalData`, `Attraction`, `AttractionCategory`, `Accommodation`, `Trip`, `TripPreference`, `Itinerary`, `ItineraryDay`, `ItineraryItem`, `ChatSession`, `ChatMessage`, `TripMember`, `UserVote` |
| MCDM Engine | `backend/app/algorithms/recommender.py` | `MCDMRecommender`: `compute_interest_similarity`, `compute_season_score`, `compute_budget_score`, `rank_attractions`, `generate_explanation` |
| Seasonal Analyzer | `backend/app/algorithms/seasonal_analyzer.py` | `SeasonalAnalyzer.compare_destinations_by_month` |
| K-Means Clustering | `backend/app/algorithms/clustering.py` | `SpatialDayClusterer`: `project_to_local_metric`, `inverse_project`, `validate_and_filter_attractions`, `_rebalance_clusters`, `partition_days` |
| Route Optimizer | `backend/app/algorithms/route_optimizer.py` | `IntraDayRouteOptimizer`: `build_distance_and_time_matrices`, `solve_tsp_sequence`, `_solve_tsp_held_karp_open`, `_solve_tsp_held_karp_closed`, `simulate_day_timeline`, `optimize_day_schedule`, `optimize_multi_day_trip` |
| Conversational Engine | `backend/app/algorithms/conversation.py` | `ConversationalEngine`: `extract_constraints_rule_based`, `extract_constraints`, `generate_explanation` |
| Canonical Pipeline | `backend/app/services/pipeline_service.py` | `PlanningPipelineService`: `calculate_persisted_end_date`, `optimize_itinerary_plan`, `persist_itinerary`, `generate_itinerary` |
| Chat & Replanning | `backend/app/services/chat_service.py` | `ChatService`: `create_session`, `process_message`, `_persist_optimized_itinerary`, `_compute_replanning_diff_from_db` |
| Accommodation Engine | `backend/app/services/accommodation_service.py` | `AccommodationService`: `calculate_estimated_road_distance`, `_extract_itinerary_day_waypoints`, `get_recommendations` |
| Intercity Transport | `backend/app/services/intercity_transport_service.py` | `IntercityTransportService`: `resolve_destination`, `resolve_origin`, `find_verified_route`, `get_recommendations` |
| Trip CRUD & AuthZ | `backend/app/services/trip_service.py` | `TripService`: `calculate_trip_days`, `calculate_end_date`, `get_trip_by_id`, `update_trip_preferences`, `delete_trip` |
| Seed Utility | `backend/app/utils/seed.py` | `seed_database` (idempotent JSON loader) |
| Frontend Routes | `frontend/src/App.tsx` | `/`, `/plan`, `/itinerary/:id`, `/chat`, `/dashboard` |
| Interactive Map | `frontend/src/components/map/MapComponent.tsx` | Leaflet `MapContainer`, `MapViewportController`, day filter legend |
| HTTP Client | `frontend/src/services/api.ts` | Axios instance + Bearer JWT request interceptor + 401 cleanup |

---

## 3. Exact Algorithmic Details

### A. MCDM Recommendation Algorithm (`recommender.py`)
Five criteria with default weights from `MCDMWeightsSchema` (`backend/app/schemas/recommendation.py`):
- `weight_interest` = **0.35** (35%) — Cosine similarity between binary user interest vector (with alias mapping `religious → culture_religious`, `beach → coastal`) and attraction `{category} ∪ tags`. Empty interests return neutral prior `0.5`.
- `weight_season` = **0.25** (25%) — Lookup of `seasonal_scores[str(travel_month)]` in `[0.0, 1.0]`, fallback `0.75`.
- `weight_popularity` = **0.15** (15%) — Normalized attraction `popularity_score` clamped to `[0.0, 1.0]`.
- `weight_rating` = **0.15** (15%) — `rating / 5.0` clamped to `[0.0, 1.0]`, default `4.0/5.0` if missing.
- `weight_budget` = **0.10** (10%) — Smooth utility curve:
  - Unknown (`None`): neutral prior `0.75` (never silently treated as free)
  - Free (`0.0`): `1.0`
  - Paid: `daily_budget_per_person = (total_budget × 0.25) / (party_size × number_of_days)`, `threshold = max(50.0, daily_budget_per_person / 3.0)`, `S_budget = 1.0 / (1.0 + 0.5 × (fee / threshold))`
- **Composite Score:** Weighted sum divided by sum of weights.
- **Tie-breaker:** `(composite_score, popularity_score, str(attraction.id))` descending (100% deterministic).
- **Candidate Selection for Clustering:** `min(len(all_attractions), duration_days × 4)`.

### B. Spatial K-Means Day Clustering (`clustering.py`)
1. **Validation:** Excludes null, out-of-range WGS84, and null-island `(0, 0)` coordinates.
2. **Adaptive K:** If `n_valid < requested_k`, sets `effective_k = n_valid` and flags `is_k_adjusted = True`. If `requested_k <= 0`, sets `effective_k = 1`.
3. **Local Equirectangular Tangent-Plane Projection:** Converts `(lat, lon)` to metric `(x, y)` km around mean centroid `(origin_lat, origin_lon)` with `EARTH_RADIUS_KM = 6371.0088` and mid-latitude cosine scaling:
   - `x = R · (λ - λ₀) · cos((φ + φ₀) / 2)`
   - `y = R · (φ - φ₀)`
4. **K-Means++:** `sklearn.cluster.KMeans(n_clusters=effective_k, init="k-means++", n_init=10, random_state=42)` (deterministic seed `42`).
5. **Secondary Deterministic Rebalancing (`_rebalance_clusters`):**
   - `N_min = max(1, floor(N / K))`
   - `N_max = max(N_min, ceil(N / K) + (1 if N > 2K else 0))`
   - Moves boundary attractions only if `outlier_ratio <= 2.0` AND colocation guardrail passes (won't split siblings `< 0.35 km` apart if receiver is `> 1.0 km` away).
6. **Natural Day Ordering:** Clusters sorted North-to-South by centroid `y` coordinate descending.

### C. Route Optimization (`route_optimizer.py`)
- **Road Distance Estimation:** `Haversine × ROAD_WINDING_FACTOR (1.30)` — **explicitly labeled as an estimate**, not live road routing.
- **Dual-Engine Solver:**
  1. **Primary — Google OR-Tools (`pywrapcp.RoutingModel`):**
     - First solution strategy: `PATH_CHEAPEST_ARC`
     - Local search metaheuristic: `GUIDED_LOCAL_SEARCH`
     - Time limit: `search_parameters.time_limit.FromMilliseconds(500)` *(fixed in this audit!)*
     - Closed TSP when `accommodation` is set AND `return_to_accommodation=True`; Open TSP with dummy terminal node `n` otherwise.
     - Integer cost matrix scaled to **meters** (`dist_km × 1000`).
     - Returns `OPTIMAL_ORTOOLS`. *(Note: time-limited GLS is heuristic, so it produces high-quality/near-optimal solutions without mathematically proving global optimality for large N.)*
  2. **Fallback — Exact Held-Karp DP (`_solve_tsp_held_karp_open` / `_closed`):**
     - Used if OR-Tools is unavailable or errors. Returns `OPTIMAL_HELD_KARP`.
     - Global optimum via bitmask dynamic programming in `O(n² · 2ⁿ)`.
- **Pace Envelopes:** `Relaxed = 6.0h`, `Moderate = 8.0h`, `Intense = 10.0h`.
- **Feasibility Pruning:** If opening hours, dwell window, or daily pace limit is violated, iteratively prunes the attraction with the lowest `(mcdm_score, str(attraction.id))` and records it in `deferred_attractions`.
- **Transport Modes (Intra-Day, hardcoded in `route_optimizer.py`):**
  - `walking` (4.5 km/h, ₹0 + ₹0/km), `auto` (25 km/h, ₹30 + ₹15/km), `car`/`taxi` (35 km/h, ₹100 + ₹22/km), `rental` (40 km/h, ₹400 + ₹12/km), `public` (20 km/h, ₹10 + ₹4/km).
- **Admission Accounting:** `group_fee = entry_fee × party_size`; base transit fare charged only once per day (on `origin_leg` if accommodation set, otherwise on first inter-attraction leg).

### D. Accommodation Recommendations (`accommodation_service.py`)
- **Three Categories:** `Ultra-Budget`, `Moderate / Mid-Range`, `Ultra-Luxury` (5 properties per destination = 20 total).
- **Room Capacity:** `rooms_needed = max(1, ceil(party_size / max(room_capacity, 1)))`, `total_cost = nights × price_per_night × rooms_needed`.
- **Itinerary-Aware Centrality:** Computes geographic centroid of all planned attraction coordinates across ALL days, plus daily hotel→first stop + last stop→hotel round-trip estimated road distance (`Haversine × 1.30`).
- **Location Suitability Formula:** `0.50 × rel_score + 0.30 × abs_score + 0.20 × centroid_score`.
- **Category-Specific Composite Match Weights (Itinerary-Aware):**
  - *Ultra-Luxury:* Rating 0.25, Amenities 0.25, Location 0.25, Budget 0.15, Provenance 0.10
  - *Ultra-Budget:* Combined Affordability/Budget 0.40, Location 0.25, Rating 0.20, Amenities 0.10, Provenance 0.05
  - *Moderate / Mid-Range:* Budget 0.30, Location 0.25, Rating 0.20, Amenities 0.15, Type 0.05, Provenance 0.05

### E. Conversational AI & Replanning (`conversation.py` & `chat_service.py`)
- **Honest Implementation Status:** Although `GEMINI_API_KEY` and `GEMINI_MODEL` are configurable in `config.py` and `google-genai` is listed in `requirements.txt`, **live Gemini API calls are NOT currently invoked in `conversation.py`**. Both constraint extraction (`extract_constraints_rule_based`) and explanation generation (`generate_explanation`) run **100% deterministically** via regex/rule-based NLU with multi-turn contextual merging and structured template NLG.
- **Unified Pipeline:** Both REST (`POST /api/v1/trips/generate-itinerary`) and Chat (`POST /api/v1/chat/sessions/{id}/messages`) delegate to `PlanningPipelineService.optimize_itinerary_plan()` and `persist_itinerary()`.
- **Smart Replanning:** Updates existing `Trip` (`number_of_days`, inclusive `end_date`, `total_budget`, `title`) and upserts `TripPreference` (no duplicate rows, preserves unspecified fields) while versioning `Itinerary` (`version + 1`, previous marked `is_current = False`) and computing a deterministic `ReplanningDiffSchema`.

---

## 4. Likely External Viva Questions & Answers (35 Q&As)

1. **Q: What problem does Travel Genie solve?**
   A: Manual trip planning ignores multi-criteria trade-offs, spatial grouping, travel times, opening hours, and budgets. Travel Genie automates personalized, time-feasible, multi-day itinerary generation using deterministic algorithms with transparent explanations.
2. **Q: Why didn't you just ask ChatGPT/Gemini to generate the entire itinerary?**
   A: LLMs hallucinate distances, opening hours, coordinates, and prices, and produce non-deterministic results. Our architecture isolates AI/NLU to constraint parsing and explanation while keeping ranking, clustering, routing, and budgeting 100% deterministic.
3. **Q: Is Google Gemini currently called live during the demo?**
   A: No — to be completely transparent, `GEMINI_API_KEY` and `GEMINI_MODEL` are wired in `config.py` and `google-genai` is installed as a dependency, but the active `ConversationalEngine` currently executes its deterministic regex/rule-based parser and template explanation generator. This guarantees zero hallucinations, zero latency spikes, and offline reliability; live Gemini invocation is planned as a future enhancement.
4. **Q: What technology stack did you use?**
   A: Frontend: React 18, TypeScript, Vite, Tailwind CSS, Axios, Leaflet / React-Leaflet. Backend: FastAPI, Pydantic v2, SQLAlchemy 2.x, Alembic. Algorithms: scikit-learn (K-Means++), Google OR-Tools (`pywrapcp`), NumPy, custom Held-Karp DP. Database: SQLite (PostgreSQL-compatible via SQLAlchemy). Security: bcrypt + python-jose HS256 JWT.
5. **Q: How does your MCDM recommender rank attractions?**
   A: Weighted utility sum across 5 normalized criteria: Interest (0.35), Season (0.25), Popularity (0.15), Rating (0.15), and Budget (0.10). Every attraction returns a full `ScoreBreakdown` and human-readable reason string.
6. **Q: Why cosine similarity for interest matching?**
   A: Cosine similarity measures angular alignment between the user's interest vector and an attraction's category+tag vector independent of vector magnitude, returning a cleanly bounded `[0.0, 1.0]` score.
7. **Q: How do you handle paid vs. free vs. unknown entry fees in MCDM?**
   A: Free returns `1.0`. Paid uses a smooth diminishing curve `1 / (1 + 0.5 × fee/threshold)` so high-value paid landmarks can still outrank mediocre free ones. Unknown (`None`) returns a neutral prior `0.75` and is explicitly flagged `unknown` rather than assumed free.
8. **Q: What happens when a user selects "Temples & Spiritual" (`religious`) on the UI?**
   A: During our final audit we caught a vocabulary mismatch (`religious` vs `culture_religious` in the dataset). We added canonical alias mapping in `compute_interest_similarity` (`religious → culture_religious`, `beach → coastal`) so religious landmarks properly match.
9. **Q: Why do you project coordinates before running K-Means?**
   A: K-Means minimizes Euclidean distance, which distorts latitude/longitude degrees (1° longitude shrinks by `cos(lat)`). Equirectangular tangent-plane projection converts degrees to approximate kilometers so Euclidean distance reflects real ground distance.
10. **Q: How is K chosen in K-Means?**
    A: `requested_k` equals the trip duration in days. If fewer eligible attractions exist (`n_valid < requested_k`), adaptive validation lowers `effective_k = n_valid` and the pipeline allocates explicit `LEISURE_DAY` entries for the remaining days.
11. **Q: What is the secondary cluster rebalancing heuristic?**
    A: After K-Means++, `_rebalance_clusters` keeps day sizes within `[N_min, N_max]` by moving boundary attractions only when two guardrails pass: `outlier_ratio <= 2.0` and colocation protection (never separating siblings `< 350 m` apart when the target cluster is `> 1 km` away).
12. **Q: How do you ensure K-Means is reproducible?**
    A: Fixed `DEFAULT_RANDOM_STATE = 42`, `init="k-means++"`, `n_init=10`, and deterministic sorting by `str(attr.id)` during rebalancing and North-to-South centroid ordering.
13. **Q: What TSP formulation does OR-Tools solve?**
    A: Single-vehicle routing (`RoutingModel`) over metric distances scaled to integer meters (`km × 1000`). With accommodation and round-trip enabled, it solves a closed TSP returning to node 0 (hotel). Without return, it inserts a zero-cost dummy terminal node `n` for an open Hamiltonian path.
14. **Q: Does OR-Tools guarantee a globally optimal route?**
    A: No — `GUIDED_LOCAL_SEARCH` with a 500 ms limit is a time-bounded metaheuristic, so it finds high-quality (often optimal for small N ≤ 10) routes rather than a mathematical optimality proof. Our fallback Held-Karp DP solver (`O(n² · 2ⁿ)`) *is* exact.
15. **Q: What bug did you find in OR-Tools during testing?**
    A: `search_parameters.time_limit.milliseconds = 500` threw `AttributeError` in newer protobuf because `Duration` requires `FromMilliseconds(500)`. A broad `except` block was silently falling back to Held-Karp every time. We fixed it and added a regression test asserting `OPTIMAL_ORTOOLS`.
16. **Q: How do you calculate road distance without Google Maps API?**
    A: Great-circle Haversine distance multiplied by an empirical regional `ROAD_WINDING_FACTOR = 1.30`. All UI cards explicitly label these as *estimated* road distances, not live road-network routes.
17. **Q: How are opening hours and daily pace limits enforced?**
    A: `simulate_day_timeline` advances `curr_time` through travel, waiting (if arriving before `opening_time`), and `average_visit_duration`. If an attraction closes before departure or total day duration exceeds pace (`Relaxed=6h`, `Moderate=8h`, `Intense=10h`), `optimize_day_schedule` prunes the lowest `(mcdm_score, id)` stop and logs it in `deferred_attractions`.
18. **Q: How do you prevent double-counting base transit fare or admission fees?**
    A: Base fare is added strictly once per day (on `origin_leg` if hotel-anchored, or on leg `order_idx == 2` otherwise). Group admission fee multiplies per-person fee by `party_size` once per visit.
19. **Q: Why does `OptimizationMetricsCard` say "Sightseeing & Local Transit Cost" instead of "Total Trip Cost"?**
    A: Because it strictly covers attraction admission fees + local intra-day transit. Accommodation, intercity travel, meals, and incidentals are tracked separately so users are never misled.
20. **Q: What are `LEISURE_DAY` entries?**
    A: When requested trip days exceed available effective sightseeing clusters (e.g., 12 days in Dandeli with 10 attractions), extra days are emitted as explicit `LEISURE_DAY` schedules (`cluster_id = -1`, zero cost, zero stops) instead of silently truncating the trip or showing errors.
21. **Q: How does accommodation-aware routing work?**
    A: When a user selects a hotel, it becomes node 0 in the distance/time matrix. The optimizer generates an `accommodation_origin_leg` from hotel to stop 1 and (if round-trip) an `accommodation_return_leg` from the last stop back to the hotel.
22. **Q: How is itinerary-aware accommodation centrality computed?**
    A: `AccommodationService` extracts attraction coordinates across *all* planned days, computes the activity centroid, and estimates each hotel's total round-trip transit and distance to that centroid. Score blends relative transit (`0.50`), absolute daily transit (`0.30`), and centroid proximity (`0.20`).
23. **Q: How are room requirements calculated for groups?**
    A: `rooms_needed = max(1, ceil(party_size / max(room_capacity, 1)))`, multiplying `nights × price_per_night × rooms_needed`.
24. **Q: How does conversational replanning avoid stale Trip records?**
    A: Both REST and Chat share `PlanningPipelineService.optimize_itinerary_plan()` and `persist_itinerary()`. On replanning, `_persist_optimized_itinerary()` preserves `trip.id`, updates `number_of_days`, inclusive `end_date`, `total_budget`, and `title`, upserts `TripPreference` without duplicates (preserving unspecified fields), and creates a new `Itinerary` version marking old versions `is_current=False`.
25. **Q: What bug did you fix in the NLU regex parser?**
    A: Two bugs: (1) `"k" in text_lower` multiplied budget `500` by 1000 whenever a word like `"trekking"`, `"bike"`, or `"walk"` appeared; now it checks whether `k` is attached directly to the matched budget number. (2) `"for 2 people"` matched `2` as `duration_days`; now party-size phrases are stripped before standalone day matching.
26. **Q: How is authentication and authorization implemented?**
    A: Passwords hashed with `bcrypt` salted hashes (`get_password_hash`), verified with `bcrypt.checkpw`. Stateless HS256 JWT tokens issued via `python-jose` with configurable expiration (`ACCESS_TOKEN_EXPIRE_MINUTES = 1440`). Protected routes enforce `get_current_user`.
27. **Q: What security vulnerabilities did you find and fix in the final audit?**
    A: Two IDOR gaps: (1) `TripService.get_trip_by_id()` ignored `user_id`, letting any authenticated user read another user's trip; now verifies `creator_id == user_id` or `TripMember`. (2) `ChatService.create_session()` didn't check ownership of `request.trip_id`; now rejects cross-user linking with HTTP 403.
28. **Q: Why does SQLAlchemy/Alembic protect against SQL injection?**
    A: All queries use ORM bound parameters rather than string interpolation. Tested live with SQLi payload on `/destinations/` which safely returned 404.
29. **Q: How are database migrations managed?**
    A: Alembic (`backend/alembic/versions/0001_initial_schema.py`, `0002_add_accommodations.py`) with `render_as_batch=True` for SQLite compatibility. `Base.metadata.create_all()` was removed from FastAPI `lifespan` to avoid schema drift.
30. **Q: How do saved itineraries survive a browser refresh?**
    A: During this audit we found `GET /api/v1/trips/{trip_id}` did not return `itineraries` and `latest_itinerary_id` picked `trip.itineraries[0]` (oldest!). We added sorted nested `itineraries` (current/highest version first) to `TripDetailResponse` and mapped persisted fields accurately in `ItineraryPage.tsx`.
31. **Q: How does the interactive map work?**
    A: Leaflet + React-Leaflet renders OpenStreetMap tiles, numbered color-coded day markers, optional hotel marker, dashed route polylines, and `MapViewportController` which dynamically fits bounds when clicking Day filter chips or the hotel focus button.
32. **Q: How do you handle missing or unverified data honestly?**
    A: Every dataset (`destinations.json`, `transport_rates.json`, `accommodations.json`, `attractions/*.json`) carries provenance metadata distinguishing verified benchmarks from empirical estimates and unverified assumptions. Unknown fees and missing ratings display explicit warnings rather than fabricated numbers.
33. **Q: How many automated tests does the project have?**
    A: **150 backend pytest tests** across 15 test modules (including 11 new audit regression tests) using an isolated in-memory SQLite fixture (`conftest.py`). Frontend compiles cleanly via `tsc && vite build`.
34. **Q: What are the project's honest limitations?**
    A: (1) Only 4 curated destinations (40 attractions, 20 accommodations). (2) Haversine × 1.30 road-distance estimate rather than live traffic/routing APIs. (3) Static benchmark tariffs & availability (no live hotel/flight booking APIs). (4) Rule-based NLU/NLG active while Gemini API integration is configured but not yet invoked. (5) Minor rate divergence between `data/transport_rates.json` and hardcoded dicts in `route_optimizer.py`. (6) SQLite single-writer DB (suited for demo; PostgreSQL recommended for production). (7) Default development `SECRET_KEY` present in `.env`.
35. **Q: What is your future scope?**
    A: (1) Wire `google-genai` structured output into `ConversationalEngine` with automatic fallback to rule-based parsing. (2) Integrate OpenRouteService/OSRM/Google Directions for live road matrices & traffic. (3) Unify `route_optimizer.py` to read `data/transport_rates.json` directly. (4) Expand curated destinations with live hotel/booking APIs. (5) Add Redis caching, PostgreSQL deployment, and full collaborative voting UI (tables `trip_members` & `user_votes` already exist in the schema).
