# Rating Verification & Normalization Report

## Scale Breakdown
- `5`: `304`
- `unavailable`: `43`
- `5 (baseline)`: `20`
- `10`: `10`

- 10-point public ratings (Booking.com / Hostelworld / Agoda / Kayak / Trivago) store the original value in `provenance.rating_original`, `provenance.rating_scale = 10`, and normalized `rating = round(rating_original / 2.0, 2)` in `[1.0, 5.0]`.
- Unrated properties (`43` total: `42` baseline + `amritsar-sgpc-saragarhi-sarai`) return `rating: null`, `has_verified_rating: false`, and display **"Guest ratings unavailable"**.
- `min_rating` filtering executes **after** sanitizing unavailable-rating storage sentinels to `None`, preventing unrated stays from falsely passing `min_rating` queries.

## Confidence-Aware Bayesian Ranking Formula
Implemented in `backend/app/services/accommodation_service.py`:
- Prior `C = 3.9 / 5.0`, smoothing constant `m = 50`
- Documented `review_count = v > 0`: `bayes_r = (v / (v + m)) * R + (m / (v + m)) * C`, `confidence = v / (v + m)`
- Verified public aggregate without documented `review_count`: `bayes_r = 0.55 * R + 0.45 * C`, `confidence = 0.35`
- Unavailable rating: neutral prior `rating_score = 0.70`, `confidence = 0.0` (never badged **"Highly Rated"**)
- Example verified in `test_18_confidence_aware_rating_comparison`: `4.7` (`2,000` reviews → `4.68`) decisively outranks `5.0` (`2` reviews → `3.94`).

## Top Rating Sources
| Source | Count |
| :--- | :---: |
| MakeMyTrip | 84 |
| Goibibo | 55 |
| unavailable | 43 |
| Public OTA aggregate | 33 |
| baseline_62_documented | 20 |
| Skyscanner | 10 |
| MakeMyTrip / Goibibo aggregate | 8 |
| Google | 7 |
| Trivago aggregate | 5 |
| Public luxury aggregate | 5 |
| Goibibo / MakeMyTrip | 5 |
| MakeMyTrip / Goibibo | 5 |
| Cleartrip | 5 |
| Agoda aggregate | 4 |
| Justdial | 4 |
| Goibibo / Booking aggregate | 3 |
| Public visitor aggregate | 3 |
| MakeMyTrip / Google aggregate | 3 |
| MakeMyTrip / Trivago aggregate | 3 |
| Google Hotels | 3 |
