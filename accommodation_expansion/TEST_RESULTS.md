# Test Results Report

## 1. Automated Backend Tests (Final Complete Run)
- **Command:** `.\backend\venv\Scripts\python.exe -m pytest backend/tests/ -q`
- **Result:** **`266 passed, 15 warnings in 254.08s (0:04:14)`** (exit code `0`)
- **Baseline:** `221 passed`
- **New Test File:** `backend/tests/test_accommodation_expansion.py` (**45 test functions** covering all **50 numbered scenarios** in Section 21)

### 4 Pre-Existing Dataset-Snapshot Tests Updated (Behavior Preserved)
1. `test_accommodations.py::test_accommodation_recommendations_category_ultra_luxury` — Hampi now has 4 verified Ultra-Luxury properties (kept assertions on category, `Evolve Back Kamalapura Palace`, total cost math, and luxury reasoning).
2. `test_group_accommodation.py::test_goa_19_travellers_60k_no_silent_empty_and_sensible_ranking` & `test_goa_19_travellers_150k_and_500k` — Goa now has 19 stays including cheaper `per_bed` hostels; preserved affordability, non-luxury-top ranking, and exact `within_budget_count` consistency assertions.
3. `test_group_accommodation.py::test_missing_category_on_single_property_destination` — moved to a synthetic single-category fixture since all 36 real destinations now include Ultra-Budget stays (still verifies `NO_CATEGORY_MATCH`).
4. `test_expansion.py::test_honest_unknown_fee_and_unavailable_rating_handling` — Jaipur now contains both unrated baseline stays (still asserting `rating is None` and `"unavailable"`) and source-verified rated stays (asserting `has_verified_rating is True` and valid `rating_display`).
5. Additionally, 3 legacy tests in `test_accommodations.py` (`group_capacity`, `itinerary_aware_budget_and_capacity_constraints`, `category_switching`) now verify `per_bed` billing (`nights * price_per_bed * beds_needed`) when `pricing_model == "per_bed"` instead of assuming `per_room`.

## 2. Frontend Production Build
- **Command:** `Set-Location frontend; npm run build; Set-Location ..`
- **Result:** `tsc && vite build` **PASS** (`2.90s`, `dist/assets/index-DdaaZiSG.js` `651.08 kB`, 1 non-blocking chunk-size warning).

## 3. Live Browser QA (Isolated QA Database Copy, `acc_qa_live@example.com`)
| Scenario | Status | Notes |
| :--- | :---: | :--- |
| A — Goa (19 pax, 3d, ₹60k, Ultra-Budget) | **PASS** | 19 stays, `per_bed` billing, badges, map pins, preview, sorts, filters, `BEDS / STD. ROOMS` summary |
| B — Goa Moderate Selection | **PASS** | Selecting `GTDC Panaji Residency` / `GTDC Miramar Residency` updates summary & map pin |
| C — Coorg (2 pax, 4d, ₹2L, Ultra-Luxury) | **PASS** | 5 genuine luxury resorts; `₹2,00,000` / `₹1,00,000` Indian comma grouping |
| D — Jaipur (25 pax, 5d, ₹3L) | **PASS** | 12 stays (5 eligible, 7 over-budget), `25 Bed(s) (per-bed) · 13 std. rm` |
| E — Mumbai (1 pax, 3d, ₹10k) | **PASS** | 3 affordable Ultra-Budget hostels (`₹1,600`–`₹2,400`) |
| F — Hampi (5 pax, 3d, ₹35k) | **PASS** | Itinerary-aware centrality badges + `Lowest Travel` sort |
| G — Bengaluru (50 pax, 3d, ₹5L) | **PASS** | 11 stays (6 eligible, 5 over-budget), `25 Room(s) (50 guests)` |
| H — Leh (4 pax, 5d, ₹1L) | **PASS** | 9 stays (6 eligible, 3 over-budget) |
| I — Sri Vijaya Puram (6 pax, 5d, ₹2L) | **PASS** | 11 stays with centrality & INR formatting |
| J — Honest Empty State | **PASS** | `Ultra-Luxury` + `Dormitories` shows empty state + `"Clear Filters & View All Stays"` |
| K — Persist / Reload / Reopen | **PASS** | Initially caught missing API persistence; fixed in `ItineraryPage.tsx` + `tripService.ts`; re-verified `PUT .../preferences` `200 OK` across reload & Dashboard reopen |
| L — Trip-Linked Chatbot Stay Queries | **PASS** | Initially caught unlinked `ChatWidget` session (`trip_id=None`); fixed; re-verified `(19 travellers, 2 nights)`, real itinerary-center distances (`~9.6–15.5 km`), and `"Your current saved hotel selection has NOT been changed."` |
| Light / Dark Mode & Mobile (`390x844`) | **PASS** | Crisp contrast, zero horizontal overflow |
| Browser Console & Backend API Errors | **PASS** | `0` console errors, `0` 4xx/5xx API errors |
