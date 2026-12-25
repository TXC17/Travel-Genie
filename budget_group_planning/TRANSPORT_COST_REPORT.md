# Group Transportation Cost Report

**Modules:**
- `backend/app/services/budget_estimation_service.py` (`compute_local_transport_leg_cost`)
- `backend/app/algorithms/route_optimizer.py` (`IntraDayRouteOptimizer.simulate_day_timeline`)
- `backend/app/services/intercity_transport_service.py` (`IntercityTransportService`)
- `backend/app/schemas/optimization.py`, `backend/app/schemas/transport.py`
- `frontend/src/components/transport/IntercityTransportCard.tsx`

## 1. Local Intra-Day Transport Correction

Previously, `route_optimizer.py` charged **1 single vehicle** regardless of `party_size`. Both local routing and pre-itinerary budget estimation now share the canonical helper `compute_local_transport_leg_cost(mode, distance_km, party_size, include_base_fare)`:

| Mode | Billing Model | Capacity | Formula for `N` Travellers | 19 Travellers Example (10 km, w/ base) |
|---|---|---|---|---|
| `walking` | `free` | — | `₹0` | `₹0` |
| `auto` | `per_vehicle` | 3 | `ceil(N / 3) × (30 + 15 × d)` | `7 autos × ₹180 = ₹1,260` |
| `car` | `per_vehicle` | 4 | `ceil(N / 4) × (100 + 22 × d)` | `5 cars × ₹320 = ₹1,600` |
| `taxi` | `per_vehicle` | 6 | `ceil(N / 6) × (100 + 22 × d)` | `4 taxis × ₹320 = ₹1,280` |
| `rental` | `per_vehicle` | 5 | `ceil(N / 5) × (400 + 12 × d)` | `4 cars × ₹520 = ₹2,080` |
| `public` | `per_person` | 1 | `N × (10 + 4 × d)` | `19 tickets × ₹50 = ₹950` |

- `RouteLegSchema` now exposes `vehicles_needed`, `passengers_per_vehicle`, `billing_type`, and `unit_cost` alongside `estimated_transit_cost`.
- Solo (`party_size = 1`) pricing remains 100% identical to prior behavior, preserving all existing route-optimization tests.
- `ROAD_WINDING_FACTOR = 1.30`, OR-Tools `time_limit.FromMilliseconds(500)`, Held-Karp fallback, and accommodation origin/return legs are completely preserved.

## 2. Intercity Transportation Enhancements

- Verified existing vehicle scaling (`car`: `ceil(party_size / 4)`, `bike`: `ceil(party_size / 2)`) and per-person ticketing (`bus`, `train`, `flight`, `boat`).
- Added explicit `trip_type` support (`"one_way"` default vs `"round_trip"` = `2 × one_way_total_cost`) in both API (`GET/POST /api/v1/transport/intercity-recommendations`) and UI (`IntercityTransportCard.tsx`).
- Added `vehicles_needed`, `billing_type`, `trip_type`, and `one_way_total_cost` to `IntercityOptionSchema`.
- Preserved island accessibility rules (Sri Vijaya Puram / Port Blair disables `car`, `bike`, `bus`, `train`), all 28 curated corridors, and provenance classifications.
- Fixed `IntercityTransportCard.tsx` safe default `partySize = 1` so missing values never render blank `"for  traveler."`.

## 3. Double-Counting Prevention

- Post-itinerary `BudgetEstimationService` reads `itinerary_admission_cost` and `itinerary_local_transit_cost` directly from the generated schedule (`OptimizationMetricsCard` retains the AUDIT-01 `"Sightseeing & Local Transit Cost"` label untouched).
- Accommodation departure and return legs are counted once inside `day_estimated_transit_cost` and never re-added as a separate hotel shuttle fee.
