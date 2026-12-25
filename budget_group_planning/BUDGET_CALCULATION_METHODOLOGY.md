# Dynamic Group Budget Calculation Methodology

**Configuration File:** `data/budget_benchmarks.json`  
**Core Utilities:** `backend/app/core/money.py`  
**Service:** `backend/app/services/budget_estimation_service.py`  
**API Endpoint:** `POST /api/v1/budget/estimate`

## 1. Fundamental Invariant

- Every user-entered budget represents the **TOTAL GROUP BUDGET** (in INR).
- The entered group budget is **never multiplied by the number of travellers**.
- Pre-itinerary estimates use representative destination data; post-itinerary estimates reuse actual scheduled admission and local transit figures directly to guarantee **zero double-counting** with `itinerary.total_estimated_cost`.

## 2. Formulas

| Component | Formula | Provenance Tier |
|---|---|---|
| Stay nights | `max(duration_days - 1, 0)` (or `(check_out - check_in).days` when explicit dates provided) | Tier 3 (Computed) |
| Room-based lodging | `ceil(party_size / room_capacity) × nightly_room_rate × nights` | Tier 2 tariff + Tier 3 math |
| Per-bed lodging | `party_size × price_per_bed × nights` (applied **only** when `provenance.pricing_model == "per_bed"`) | Tier 2 tariff + Tier 3 math |
| Attraction admissions | `sum(known_entry_fee × party_size)`; unknown fees tracked separately and **never treated as free** | Tier 1/2 mixed; unknown disclosed |
| Local transport (per-vehicle) | `ceil(party_size / vehicle_capacity) × (base + distance_km × per_km)` (`auto=3`, `car=4`, `taxi=6`, `rental=5`) | Tier 2 benchmark + Tier 3 math |
| Local transport (per-person) | `party_size × (base + distance_km × per_km)` (`public`) | Tier 2 assumption + Tier 3 math |
| Walking | `₹0` | Tier 1 physical baseline |
| Intercity transport | Reuses `IntercityTransportService` (`one_way` default; `round_trip` multiplies one-way fare by `2`) | Tier 2 benchmark |
| Meals | `party_size × duration_days × daily_meal_benchmark` (`₹350 / ₹650 / ₹1,300` eco/comf/prem) | Tier 2 assumption |
| Incidentals / Contingency | `subtotal × contingency_pct` (`5% / 8% / 12%`) | Tier 2 optional assumption |
| Total expenditure | `accommodation + local_transport + intercity_transport + admissions + meals + incidentals` | Tier 3 (Computed) |
| Remaining budget | `selected_total_budget - estimated_total_expenditure` | Tier 3 (Computed) |
| Budget shortfall | `max(estimated_total_expenditure - selected_total_budget, 0)` | Tier 3 (Computed) |
| Per-person budget | `selected_total_budget / party_size` | Tier 3 (Computed) |
| Daily per-person budget | `selected_total_budget / (party_size × duration_days)` | Tier 3 (Computed) |

## 3. Tier Ordering & Adaptive Slider Bounds

- **Minimum / Economical:** lowest-priced eligible property (preferring `Ultra-Budget`), `public` local transit, cheapest available intercity mode (when origin supplied), `₹350/person/day` meals, `5%` contingency.
- **Comfortable / Recommended:** median eligible property (preferring `Moderate / Mid-Range`), `auto` local transit, balanced intercity mode, `₹650/person/day` meals, `8%` contingency.
- **Premium / Luxury:** highest eligible property (preferring `Ultra-Luxury`), `car` local transit, highest-tier intercity mode, `₹1,300/person/day` meals, `12%` contingency.
- When a destination lacks a category (e.g., Mumbai has only 1 benchmark property), the service reuses the genuine cataloged property and appends an explicit note in `assumptions` — no synthetic properties are fabricated.
- Ordering `Minimum ≤ Recommended ≤ Premium` holds naturally across genuine sorted property prices and transport tiers.
- `suggested_slider_maximum = round_up_nice_inr(max(premium * 1.35, recommended * 1.80, selected_budget * 1.25, 100000))`.
- Precision safety bound: `MAX_SAFE_BUDGET_INR = ₹10,000 crore (1e11)` with `Decimal` `ROUND_HALF_UP` rounding. Rejects `NaN`, `Infinity`, booleans, negative values, and malformed input.

## 4. Partial Estimates & Honesty Guarantees

- Missing `origin_city` → `intercity_transport` excluded, added to `missing_cost_components`, `estimate_completeness = "partial"`.
- Attractions with `entry_fee = None` or `entry_fee_status = "unknown"` → counted in `unknown_fee_attractions_count`, added to `missing_cost_components`, never classified as confirmed free.
- Missing destination accommodations → `accommodation` added to `missing_cost_components`, `estimate_completeness = "insufficient_data"`, `minimum_estimated_budget = None`.
- Post-itinerary mode without a selected hotel → `unselected_accommodation` is **never silently deducted** from the total.
