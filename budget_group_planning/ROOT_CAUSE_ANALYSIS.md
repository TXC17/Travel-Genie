# Root Cause Analysis — ₹60,000 Budget Cap & Missing/Broken Large-Group Accommodations

## Scope Reproduced

```
Destination : Goa
Travellers  : 19
Duration    : 3 days (start_date = 2026-11-01)
Budget      : ₹60,000 (total group budget)
```

## Confirmed Root Causes (Evidence-Based)

### 1. Hardcoded ₹60,000 Maximum Budget Slider (UI Defect)
- **Location:** `frontend/src/pages/TripPlannerPage.tsx` lines 535–550
- **Finding:** `<input type="range" min={2000} max={60000} step={1000} ... />` with hardcoded label `₹60,000 (Luxury)`.
- **Impact:** No manual numeric input existed on Step 2, preventing users from selecting or typing any budget above `₹60,000` (e.g., `₹1,00,000`, `₹1,50,000`, `₹5,00,000`, `₹1 crore`) for families, college trips, or corporate groups.
- **Backend comparison:** Backend Pydantic schemas (`trip.py`, `pipeline.py`, `recommendation.py`, `optimization.py`, `accommodation.py`, `transport.py`, `chat.py`) did **not** impose a `60000` maximum, **but** they lacked explicit finite-value (`NaN`/`Infinity`) guards and precision-bound checks.

### 2. Hardcoded Party-Size UI Limit of 20 (UI/Backend Mismatch)
- **Location:** `frontend/src/pages/TripPlannerPage.tsx` line 514
- **Finding:** `<input type="number" min={1} max={20} ... />` capped travellers at 20, whereas backend APIs already supported `1..50`.

### 3. Off-by-One Nights Calculation Bug (50% Lodging Cost Inflation)
- **Locations:**
  - `frontend/src/components/accommodation/AccommodationPicker.tsx` line 60 (`d.setUTCDate(d.getUTCDate() + Math.max(days, 1))`)
  - `frontend/src/pages/ItineraryPage.tsx` line 198 (`const nights = trip.number_of_days ? Math.max(1, trip.number_of_days) : 2`)
- **Impact:** For a 3-day trip (`2026-11-01` to `2026-11-03` inclusive = **2 nights**), the frontend computed `check_out_date = 2026-11-04` (**3 nights**), inflating total stay costs by **+50%**:
  - Old Quarter Boutique Hostel (`₹1,500/rm × 10 rooms`): `₹45,000` instead of `₹30,000`
  - Santana Beach Resort (`₹3,200/rm × 10 rooms`): `₹96,000` instead of `₹64,000`
  - Taj Fort Aguada Resort & Spa (`₹19,500/rm × 10 rooms`): `₹5,85,000` instead of `₹3,90,000`
- **One-day trip defect:** A 1-day trip (`duration_days = 1`, `0 nights`) was silently forced to `1 night`, instead of displaying a day-trip notice with optional overnight stay.

### 4. Goa 19-Traveller / ₹60,000 Budget Shortfall & Insufficient-BudgetUX Gap
- **Reproduced API behavior:** `AccommodationService.get_recommendations` returned HTTP 200 with all **5 Goa properties** (NOT a DB crash or zero-row query on the active DB `backend/travel_genie.db`).
- **Root cause breakdown:**
  1. **Tight budget allocation:** `₹60,000 / (19 × 2) = ₹1,578.95/person/day` triggered `Budget` tier (`30%` allocation = `₹18,000` lodging target). Even the cheapest Goa property (`The Old Quarter Boutique Hostel`, `₹1,500/rm`, `cap=2`, `10 rooms × 2 nights = ₹30,000`) exceeded the `₹18,000` allocation (`is_within_budget = False`).
  2. **Over-budget ranking inversion:** `Taj Fort Aguada Resort & Spa` (`₹3,90,000`, `₹3,30,000` **over** total budget) ranked **#1 (`0.866`)** ahead of `The Old Quarter Boutique Hostel` (`₹30,000`, `0.796`) because `Ultra-Luxury` weighted `budget_fit_score` at only `0.15` and capped `overage_ratio` at `1.0`.
  3. **Real trip shortfall:** With 10 rooms × 2 nights = `₹30,000` minimum lodging, Bengaluru→Goa intercity train = `₹17,147.50` (`bus` = `₹21,964`, `5 cars` = `₹45,900`), Day 2 attraction fees = `₹9,500` (`₹500 × 19`), local autos (7 autos needed), and meals, `₹60,000` is genuinely below the minimum estimated trip cost for 19 travellers.
  4. **Missing empty/insufficient state separation:** The UI did not distinguish within-budget stays vs. over-budget alternatives, did not display shortfall or revised-budget recommendations, lacked a retry button on failed requests, and lacked a group-availability disclaimer.
  5. **Inventory limitation (expanded destinations):** Out of 36 destinations, 25 newly added destinations have only 1 cataloged benchmark accommodation (e.g., Mumbai `₹22,000`, Bengaluru `₹18,000`, Agra `₹32,000`, Hyderabad `₹28,000`, Varanasi `₹24,000`), so filtering by `Ultra-Budget` yields 0 rows unless explicitly explained.

### 5. Local Group Transport Undercounting (`route_optimizer.py`)
- **Location:** `backend/app/algorithms/route_optimizer.py` lines 371, 443, 537
- **Finding:** `TRANSPORT_RATES` charged **1 single vehicle** regardless of `party_size`. For Goa, 19 travellers, `auto` (capacity 3):
  - Day 1 (14.49 km) reported `₹247.36` (1 auto) instead of `7 autos × ₹247.36 = ₹1,731.52`.
  - Day 3 (18.162 km) reported `₹302.44` (1 auto) instead of `7 autos × ₹302.44 = ₹2,117.08`.
  - Public transport also did not multiply per-person fares by `party_size`.

### 6. Chatbot Indian Currency & Replanning Gaps
- **Locations:** `backend/app/algorithms/conversation.py` lines 222–240; `backend/app/services/chat_service.py` line 162–163
- **Findings:**
  - Rule-based NLU only parsed `k` suffixes and 4–6 digit numbers — failing on `1L`, `1 lakh`, `1.5 lakh`, `2 lakhs`, `10 lakh`, `1 crore`, and `₹1,00,00,000`.
  - No handling for minimum-budget, per-person-cost, cheapest-accommodation, or unspecified budget-increase queries.
  - Changing destination during chat replanning did not clear `trip.selected_accommodation_id`.

### 7. Additional Environment Note
- An older SQLite file (`travel_genie.db`, 344 KB) exists at the repository root alongside the active database (`backend/travel_genie.db`, 1.66 MB, Alembic `0002_add_accommodations`). All scripts/servers targeting the active DB must run with working directory `backend/`.

## Root-Cause Classification Matrix

| Potential Cause | Confirmed? | Evidence |
|---|---|---|
| Hardcoded UI ₹60,000 slider limit | **Yes** | `TripPlannerPage.tsx:538,549` |
| Hardcoded UI party-size max of 20 | **Yes** | `TripPlannerPage.tsx:514` |
| Backend ₹60,000 validation cap | No | Backend schemas had no max; added finite-precision guard |
| Check-out / nights off-by-one bug | **Yes** | `AccommodationPicker.tsx:60`, `ItineraryPage.tsx:198` |
| Insufficient budget & allocation | **Yes** | ₹18,000 alloc < ₹30,000 min stay (2n) / ₹45,000 (3n) |
| Over-budget ranking inversion | **Yes** | `₹3,90,000` luxury stay ranked #1 over `₹30,000` hostel |
| Missing Goa DB inventory | No | All 5 Goa stays exist in `backend/travel_genie.db` |
| Missing inventory in expanded cities | **Yes (Partial)** | 25/36 destinations have 1 property; zero fabricated |
| Local transport group undercounting | **Yes** | `route_optimizer.py` charged 1 vehicle for 19 travellers |
| Chatbot lakh/crore parsing missing | **Yes** | `conversation.py:222-240` |
| Unclear empty/insufficient UI states | **Yes** | `AccommodationPicker.tsx` lacked Cases A–H separation |
