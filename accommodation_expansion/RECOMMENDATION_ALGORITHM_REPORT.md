# Recommendation Algorithm Report

## Key Enhancements (`backend/app/services/accommodation_service.py`)
1. **Cross-Platform Rating Normalization & Bayesian Confidence:** Normalizes 5-point and 10-point ratings to `[1, 5]`, displays exact original scale & source, and applies `C=3.9, m=50` shrinkage so high-volume verified ratings beat tiny review counts (`test_18`).
2. **Explicit `LEISURE_DAY` Exclusion:** `_extract_itinerary_day_waypoints` explicitly skips `LEISURE_DAY` / `REST_DAY` entries so empty rest days never distort activity centroid coordinates or average daily transit distance (`test_21`).
3. **Deterministic Sorting (`sort_by`):** Supports `recommended`, `price_asc`, `price_desc`, `rating_desc`, `closest_center`, `lowest_travel`, and `best_value` with deterministic tie-breakers (`-cap_rank`, unknown price rank, ..., `total_cost`, `accommodation.id`).
4. **Real-Data Filters:** Supports `within_budget_only`, `min_rating` (post-sanitization), `private_rooms_only`, `dormitories_only`, and `family_friendly`.
5. **Evidence-Based Earned Badges (max 3/card):** `Recommended Overall`, `Lowest Estimated Price`, `Lowest Estimated Travel`, `Centrally Located` (≤8 km from activity center), `Highly Rated` (verified ≥4.3 only), `Best Value`, `Luxury Stay` / `Premium Stay` / `Budget Friendly`, `Within Budget` / `Above Budget`. Never issues `"Guaranteed Group Availability"`.
6. **Preserved AUDIT-01–10 Guarantees:** Itinerary-aware centrality, Haversine × `1.30` detour factor disclosure, activity centroid averaging, progressive over-budget feasibility multiplier, and honest empty states (`INSUFFICIENT_BUDGET`, `NO_CATEGORY_MATCH`, `NO_INVENTORY`, `CAPACITY_LIMITED`).
