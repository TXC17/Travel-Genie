# Change Log — `feature/dynamic-budget-group-planning`

Base commit: `1f65729` (no commits or pushes performed by this task).

## Newly Created Files (18)

- `data/budget_benchmarks.json` — Configurable Tier 2 meal, incidental, local-transport capacity/billing, and slider headroom benchmark assumptions.
- `backend/app/core/money.py` — Finite monetary validation (`MAX_SAFE_BUDGET_INR = 1e11`), `Decimal` `ROUND_HALF_UP` rounding, canonical `calculate_nights`, `calculate_rooms_required`, Indian currency formatting, and adaptive slider helpers.
- `backend/app/schemas/budget.py` — Pydantic request/response schemas for dynamic budget estimation and itemized breakdowns.
- `backend/app/services/budget_estimation_service.py` — Reusable pre-itinerary and post-itinerary dynamic group budget engine + canonical `compute_local_transport_leg_cost()` helper.
- `backend/app/routers/budget.py` — `POST /api/v1/budget/estimate` endpoint.
- `backend/tests/test_budget_estimation.py` — Automated tests for budget scaling, ₹1 crore support, invalid money, transport scaling, admissions, Indian currency NLU, replanning, and leisure-day continuity.
- `backend/tests/test_group_accommodation.py` — Automated tests for Goa 19 pax scenarios, multi-room capacities, per-bed pricing, total property capacity restrictions, empty/missing categories, 1-day trips, and persistence.
- `frontend/src/utils/currency.ts` — Indian currency formatting, shorthand parsing (`k`/`L`/`lakh`/`crore`), UTC-safe stay-night helpers, adaptive slider range helpers.
- `frontend/src/services/budgetService.ts` — Frontend API client for `/api/v1/budget/estimate` with `AbortSignal`.
- `frontend/src/components/budget/DynamicBudgetPlanner.tsx` — Redesigned Step 2 dynamic group budget input, adaptive slider, quick presets, 3 estimate cards, suitability badge, smart warnings, and debounce/abort guards.
- `frontend/src/components/itinerary/TripBudgetBreakdown.tsx` — Complete trip budget breakdown card with pure-Tailwind segmented bar, provenance badges, partial-estimate notices, and zero double-counting.
- `budget_group_planning/*.md` — 10 documentation reports (progress, root causes, methodology, accommodations, transport, UI, test results, performance, change log, final report).

## Modified Files (23)

- `backend/app/models/accommodation.py` — Added `@property` getters for `pricing_model`, `price_per_bed`, `verified_total_capacity`.
- `backend/app/schemas/trip.py`, `pipeline.py`, `recommendation.py`, `optimization.py`, `transport.py`, `chat.py`, `accommodation.py` — Applied `validate_budget_amount` finite precision guards (zero static ₹60,000 cap); added `room_capacity` up to 50, per-bed/capacity metadata, Case A–H status fields, `RouteLegSchema` vehicle metadata, and `IntercityOptionSchema` `trip_type` / `vehicles_needed` / `billing_type`.
- `backend/app/services/accommodation_service.py` — Alias resolution, per-bed pricing support, `verified_total_capacity` enforcement, progressive total-budget overrun penalty fixing luxury ranking inversion, Case A–H response statuses, availability disclaimer.
- `backend/app/algorithms/route_optimizer.py` — Group vehicle scaling (`ceil(party_size / capacity)`) for `auto`/`car`/`taxi`/`rental` and per-person billing for `public`, emitting vehicle metadata per leg.
- `backend/app/services/intercity_transport_service.py` & `backend/app/routers/transport.py` — Explicit `trip_type` (`one_way` / `round_trip`), `vehicles_needed`, `billing_type`, `one_way_total_cost`.
- `backend/app/algorithms/conversation.py` & `backend/app/services/chat_service.py` — Indian currency parser (`60k`, `1L`, `lakh`, `lakhs`, `crore`, Indian commas), collision guards vs party/duration, budget/cheapest-hotel Q&A intents, clearing incompatible hotel selection on destination change, echoing `start_date`.
- `backend/app/routers/api_v1.py` — Mounted `budget.router`.
- `frontend/src/types/index.ts` — Added budget, group-accommodation, transport, and leg types.
- `frontend/src/components/accommodation/AccommodationPicker.tsx` — Fixed check-out off-by-one bug (`max(days - 1, 0)`), implemented Cases A–H states, split within/over-total-budget cards, error retry button, availability disclaimer.
- `frontend/src/components/accommodation/AccommodationCard.tsx` — Pricing unit (`room`/`bed`), cost per traveller, shortfall, capacity warning, availability disclaimer.
- `frontend/src/components/transport/IntercityTransportCard.tsx` — One-Way / Round-Trip toggle, safe `partySize = 1` default, auto-swap origin when matching destination (prevents Bengaluru HTTP 400).
- `frontend/src/components/itinerary/DayScheduleCard.tsx` — Fixed `"1 Stops"` → `"1 Stop"`.
- `frontend/src/components/chat/ChatMessageRenderer.tsx` — Fixed duplicate stat emojis and Unicode `/u` surrogate-pair stripping (no `U+FFFD` glyphs).
- `frontend/src/pages/TripPlannerPage.tsx` — Raised party size `max={50}`, embedded `DynamicBudgetPlanner`, accurate transport labels, wired origin/trip-type/adjust-budget callbacks.
- `frontend/src/pages/ItineraryPage.tsx` — Fixed persisted nights calculation, embedded `TripBudgetBreakdown`, backfilled missing `start_date`/`duration_days` for chat-generated itineraries on load & refresh.
