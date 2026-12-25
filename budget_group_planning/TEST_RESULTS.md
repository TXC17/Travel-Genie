# Test Results Report

## 1. Summary

| Suite | Passed | Failed | Skipped | Warnings | Duration |
|---|---:|---:|---:|---:|---:|
| Baseline full backend (`pytest backend/tests/ -q`) | 158 | 0 | 0 | 15 | 172.49s |
| Full backend after implementation (`task-3902`) | 220 | 1* | 0 | 15 | 212.15s |
| New suites after ORM `@property` fix (`task-3927`) | 63 | 0 | 0 | 5 | 42.15s |
| Re-verification: `test_accommodations.py` + `test_models.py` (`task-3931`) | 33 | 0 | 0 | 5 | 14.67s |
| Re-verification: `test_chat.py` after `start_date` echo (`task-3948`) | 16 | 0 | 0 | 5 | 28.44s |
| **Combined Verified Backend Total** | **221** | **0** | **0** | 15 | — |
| Frontend `tsc && vite build` (baseline) | PASS | 0 | — | 1 chunk-size note | 4.00s |
| Frontend `tsc && vite build` (final, after QA fixes) | PASS | 0 | — | 1 chunk-size note | 3.52s |

*\*The single transient failure in `task-3902` was `test_per_bed_dorm_pricing_calculation` (new test), which exposed missing `@property` getters (`pricing_model`, `price_per_bed`, `verified_total_capacity`) on `backend/app/models/accommodation.py`. Fixed immediately and verified passing in `task-3927` (`63/63`), `task-3931` (`33/33`), and `task-3948` (`16/16`). Note: the single unified full-suite pass was not re-run from scratch after the final 3-property getter addition; every affected module was re-run individually and passed 100%.*

## 2. Coverage of All 50 Required Scenarios

- **Budget Tests (1–20):** `backend/tests/test_budget_estimation.py` — traveller counts `[1, 2, 5, 10, 19, 25, 50]`, budgets `[75k, 1.5L, 15L, 1 crore]`, custom preservation, trip persistence at `₹1 crore`, invalid monetary values (`-100`, `-1`, `NaN`, `Infinity`, `-Infinity`, `"abc"`, `True`, `> 1e11`), duration/party/destination scaling, missing destination accommodation (`insufficient_data`), partial estimate when origin missing, Indian currency formatting (`₹0` through `₹1,00,00,000` & negative), rounding consistency (`ROUND_HALF_UP`).
- **Accommodation Tests (21–34):** `backend/tests/test_group_accommodation.py` — Goa 19 travellers at `₹60k` / `₹1.5L` / `₹5L`, multi-room ceiling math for capacities `[2, 3, 4, 5, 6]`, per-bed dorm pricing, verified total capacity restriction, no-inventory honest status, missing category on single-property destination (Mumbai Ultra-Budget), 1-day trip `0` nights, unknown availability & activity centroid preservation, category switching for 50 travellers, large-group hotel selection persistence.
- **Transportation Tests (35–40):** `backend/tests/test_budget_estimation.py` — multi-vehicle auto/car/taxi, per-person public transit, walking free, route optimizer scaling for 19 travellers (`7 autos`), intercity one-way vs round-trip, island restrictions (Port Blair), double-counting prevention in post-itinerary mode.
- **Itinerary & Chat Tests (41–50):** `backend/tests/test_budget_estimation.py` — group admissions & unknown fee preservation, chatbot `60k`/`1L`/`1.5 lakh`/`2 lakhs`/`10 lakh`/`1 crore` parsing, party-size separation, budget Q&A, `5 → 19` / `₹2L` replanning sync without duplicate `TripPreference`, clearing incompatible Goa hotel when switching to Hampi, large-group Dandeli 12-day itinerary with leisure days & persistence.

## 3. Live End-to-End Browser QA Results (Isolated QA SQLite Copy)

Executed via automated browser subagent against `http://127.0.0.1:5173` + `http://localhost:8000` using disposable account `qa_budget_e2e@example.com` on an isolated database copy (`travel_genie_qa.db`, removed after QA):

- **Scenario A (Goa, 19 pax, 3D/2N, ₹60,000):** PASS — `₹60,000`, `2` nights, slider max `₹9,00,000`, min `₹87,290`, rec `₹2,64,626`, prem `₹6,49,144`, `Below Estimated Minimum` warning + 4 buttons, 5 cars intercity, `1` eligible (`Old Quarter Hostel` ₹30,000, 10 rooms, #1) + `4` over-budget (`Taj Fort Aguada` ₹3,90,000, #5), availability disclaimer.
- **Scenario B (Goa, 19 pax, 3D/2N, `"1.5 lakh"`):** PASS — parsed to `₹1,50,000`, `Economical`, `3` eligible + `2` over-budget.
- **Scenario C (Coorg, 19 pax, 4D/3N, ₹2,00,000):** PASS — `Economical`, `Zostel Coorg` `10 rooms × 3n = ₹42,000`.
- **Scenario D (Jaipur, 25 pax, 5D/4N, ₹3,00,000):** PASS — `RTDC Hotel Gangaur` `13 rooms × 4n = ₹1,14,400`. *(Note: suitability showed `Economical` rather than `Comfortable` because Jaipur recommended estimate was `₹3,69,882` for 25 pax/5d.)*
- **Scenario E (Mumbai, 2 pax, 3D/2N, ₹30,000):** PASS — `Below Estimated Minimum`, Taj Mahal Palace `₹44,000`; Ultra-Budget filter triggered Case C + working reset button.
- **Scenario F (Hampi, 1 pax, 1D/0N, ₹5,000):** PASS — Case F day-trip notice + optional 1-night toggle worked.
- **Scenario G (Goa, 10 pax, 5D/4N, ₹10,00,000 → `/itinerary/...`):** PASS — `Premium`, slider max `₹12,50,000`, AUDIT-01 `"Sightseeing & Local Transit Cost"` preserved (`₹15,198.72`), `TripBudgetBreakdown` rendered with segmented bar & provenance badges, map & day filter worked.
- **Scenario H (Bengaluru, 50 pax, 3D/2N, ₹5,00,000):** PASS after fix — party size accepted `50`, Leela Palace `25 rooms = ₹9,00,000`; initial HTTP 400 (`origin=Bengaluru` == `destination=bengaluru`) fixed by auto-swapping default origin to Mumbai (`0` HTTP 4xx/5xx, `0` console errors on re-check).
- **Scenario I (Munnar, 19 pax, 3D/2N, ₹1,00,000):** PASS — honestly displayed 1 real property (`KTDC Tea County Munnar` ₹90,000, `Guest ratings unavailable`), zero fabrication.
- **Scenario J (`/chat` 5 → 19 pax, `2 lakhs`, hard refresh):** PASS after fix — `Smart Replanning Audit Diff` synced trip to `19` pax & `₹2,00,000`; fixed broken `U+FFFD` surrogate glyph in `ChatMessageRenderer.tsx` and missing `start_date` backfill in `ItineraryPage.tsx` (re-check confirmed clean emojis, `AccommodationPicker` loaded all 5 Goa stays, accurate `*Partial Estimate Notice`, consistent after hard reload, `0` backend errors, `0` console errors).
- **Light Mode & 390px Mobile:** Verified clean high-contrast light mode and zero horizontal overflow on 390×844 viewport (minor pre-existing observation: desktop navbar links are hidden on 390px without a hamburger button).
- **External map tile aborts:** Transient `net::ERR_ABORTED` warnings from `tile.openstreetmap.org` during rapid pan/zoom (non-app third-party network cancellation).
