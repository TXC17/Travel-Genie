# Large-Group Accommodation Report

**Services:** `backend/app/services/accommodation_service.py`  
**Schemas:** `backend/app/schemas/accommodation.py`  
**Frontend:** `AccommodationPicker.tsx`, `AccommodationCard.tsx`

## 1. Key Fixes Implemented

1. **Off-by-one nights corrected:**
   - `AccommodationPicker.tsx` now computes `nights = max(duration_days - 1, 0)` (3 days = 2 nights, 5 days = 4 nights, 1 day = 0 nights).
   - `ItineraryPage.tsx` persisted-hotel reconstruction also uses `calculateNights(trip.number_of_days ?? 1)`.
2. **Party-size limit aligned (1–50):**
   - `TripPlannerPage.tsx` party-size input raised from `max={20}` to `max={50}`, matching all backend schemas (`1, 2, 3, 4, 5, 6, 8, 10, 15, 19, 20, 25, 30, 40, 50`).
3. **Room-based & per-bed pricing support:**
   - Standard room billing: `rooms_needed = ceil(party_size / room_capacity)`; `total_cost = rooms_needed × price_per_night × nights`.
   - Per-bed billing: supported when `provenance.pricing_model == "per_bed"` and `price_per_bed` is provided (`beds_needed = party_size`; `total_cost = party_size × price_per_bed × nights`).
   - Current dataset reality: 60 of 62 properties have `room_capacity = 2`, 2 have `room_capacity = 3`, and 0 currently publish verified per-bed tariffs — zero fake per-bed tariffs were invented.
4. **Over-budget ranking inversion fixed:**
   - Added progressive `budget_fit_score` penalty and `feasibility_mult = max(0.35, 1 / (1 + 0.35 * over_total_ratio))` on `match_score` when `total_cost > total_budget`.
   - **Goa, 19 travellers, 2 nights, ₹60,000 result:**
     - **Before:** Taj Fort Aguada (`₹5,85,000` for 3n / `₹3,90,000` for 2n) ranked **#1 (`0.866`)** ahead of Old Quarter Hostel (`₹45,000` / `₹30,000`).
     - **After:** Old Quarter Boutique Hostel (`₹30,000`, `within_total_budget=True`, **`0.79`**) ranks **#1**; Taj Fort Aguada drops cleanly to **#5 (`0.294`)**!
5. **Verified total capacity & availability disclaimer:**
   - When `provenance.verified_total_capacity` is present and `< party_size`, `can_accommodate_group = False` and the property is sorted below eligible options with an explicit warning.
   - When total capacity is unknown (all 62 current records), `can_accommodate_group = None` and every card displays: *"Estimated room requirement. Actual room availability and group booking eligibility must be confirmed with the property."*

## 2. Explicit Status Handling (Cases A–H)

| Case | `result_status` | Behavior |
|---|---|---|
| A: Sufficient budget | `SUFFICIENT_BUDGET` | Eligible properties ranked by centrality, quality, category & affordability |
| B: Insufficient budget | `INSUFFICIENT_BUDGET` | Actionable warning banner, lowest-cost option, over-budget split section, revised-budget button |
| C: Empty category | `NO_CATEGORY_MATCH` | Honest message + button to switch to All Stays |
| D: Missing inventory | `NO_INVENTORY` | Honest message; zero fabricated listings |
| E: Missing dates / party size | UI guard | Preserves missing-constraint prompt (never invents inputs) |
| F: One-day trip | UI day-trip state | *"No overnight accommodation is normally required for this one-day itinerary."* + optional 1-night button |
| G: API failure | Error banner | Clear error message + Retry button (never shown as 0 results) |
| H: Group capacity limit | `CAPACITY_LIMITED` / disclaimer | Discloses unknown inventory or verified capacity shortfall |

## 3. Existing Dataset Coverage Note

Out of 36 destinations, all 36 have ≥1 benchmark property (`0` empty destinations), though 25 expanded destinations currently have only 1 cataloged property. Filtering those destinations by an absent category (e.g., `Ultra-Budget` in Mumbai) cleanly triggers Case C (`NO_CATEGORY_MATCH`). Expanding hotel inventory nationwide remains a separate data-curation task.
