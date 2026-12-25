# Change Log — Nationwide Accommodation Expansion

## Added
- `data/accommodations.json`: expanded from `62` → `377` properties (`+315` researched operational stays across all 36 canonical destinations).
- `backend/tests/test_accommodation_expansion.py`: 45 new test functions covering all 50 numbered scenarios.
- `accommodation_expansion/`: 19 documentation & traceability artifacts including `SOURCE_TRACEABILITY.json`.

## Modified (Backend)
- `backend/app/utils/seed.py`: sentinel guard (`4.0`) for legacy SQLite `NOT NULL` rating column when JSON `rating` is `null` (`rating_status='unavailable'`).
- `backend/app/models/accommodation.py`: non-breaking `@property` getters (`locality`, `address`, `rating_original`, `rating_scale`, `rating_source`, `rating_status`, `review_count_is_floor`, `star_classification`, `official_website`, `price_range_min`, `price_range_max`, `pricing_status`, `coordinate_verification_status`, `last_verified_date`, `booking_note`, `effective_rating`).
- `backend/app/schemas/accommodation.py`: provenance-backed fields, `sanitize_unavailable_rating`, `sort_by`, filter flags (`within_budget_only`, `private_rooms_only`, `dormitories_only`, `family_friendly`), `badges`, `rating_display`, `normalized_rating_score`, `rating_confidence`, `has_verified_rating`, `is_unknown_price`, `estimated_price_range`.
- `backend/app/routers/accommodations.py`: exposed `sort_by`, `min_rating`, `within_budget_only`, `private_rooms_only`, `dormitories_only`, `family_friendly` on `GET /recommendations/query`.
- `backend/app/services/accommodation_service.py`: post-sanitization `min_rating`, Bayesian confidence-aware rating normalization, explicit `LEISURE_DAY` exclusion, unknown-pricing guard, 7 deterministic `sort_by` modes, real-data filters, earned badges (max 3/card).
- `backend/app/algorithms/conversation.py` & `backend/app/services/chat_service.py`: read-only hotel recommendation intents using active linked trip constraints (`destination_id`, `number_of_days`, `party_size`, `total_budget`, `start_date`) without mutating persisted hotel selection.

## Modified (Frontend)
- `frontend/src/types/index.ts`
- `frontend/src/services/tripService.ts`
- `frontend/src/components/accommodation/AccommodationCard.tsx`
- `frontend/src/components/accommodation/AccommodationPicker.tsx`
- `frontend/src/components/map/MapComponent.tsx`
- `frontend/src/components/chat/ChatWidget.tsx`
- `frontend/src/pages/ItineraryPage.tsx`

## Modified (Tests)
- `backend/tests/test_accommodations.py`
- `backend/tests/test_expansion.py`
- `backend/tests/test_group_accommodation.py`
