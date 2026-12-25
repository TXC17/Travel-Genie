# UI Implementation Report

## Components Updated
1. `frontend/src/types/index.ts` — Provenance fields, `sort_by`, filter flags, `badges`, `rating_display`, `normalized_rating_score`, `rating_confidence`, `has_verified_rating`, `is_unknown_price`, `estimated_price_range`.
2. `frontend/src/components/accommodation/AccommodationCard.tsx`:
   - Category-specific gradient/icon fallback banner (zero broken external image links).
   - Fixed `per_bed` rate display in tier strip (`₹X/bed/night` instead of room rate).
   - Displays locality, star classification (when verified), up to 3 earned badges, original rating scale + source + review count (`+` if floor) OR `"Guest ratings unavailable"`, indicative price range, official website link, **View on Map** preview button, and `Select Lodging`.
3. `frontend/src/components/accommodation/AccommodationPicker.tsx`:
   - Category tabs (`All Stays`, `Ultra-Budget`, `Moderate / Mid-Range`, `Ultra-Luxury`), 7-mode sorting dropdown, real-data filter chips (`Within Budget`, `Rating 4+`, `Private Rooms`, `Dormitories`, `Family Friendly`), **Show Candidates on Map** toggle (current destination & current filters only), honest empty state with `"Clear Filters & View All Stays"`.
   - Fixed `en-IN` INR comma formatting and `per_bed` summary bar copy (`19 Bed(s) (per-bed) · 10 std. rm`).
4. `frontend/src/components/map/MapComponent.tsx`:
   - Distinct slate mini pins for toggled candidate stays + highlighted purple preview marker (`Map Preview (Not Selected)`) with **Return to Overview** button. Fixed popup `per_bed` price and unavailable rating wording.
5. `frontend/src/pages/ItineraryPage.tsx` & `frontend/src/services/tripService.ts`:
   - Persists `Select Lodging` / unselect via `PUT /api/v1/trips/{trip_id}/preferences` (`selected_accommodation_id`), with rollback on failure and accurate `per_bed` restoration on reload/reopen.
   - Passes `tripId` to `ChatWidget` so chatbot hotel queries read active trip constraints & itinerary coordinates.
