# Data Provenance & Zero-Fabrication Report

## Core Principle
No source URLs, coordinates, opening hours, entry fees, guest ratings, review counts, phone numbers, booking URLs, weather normals, or live availability were fabricated.

## Attraction Provenance Breakdown (401 Total)
- **Legacy baseline verified records (existing 40):** 40 (unchanged from commit `4e42365`).
- **New verified-free (`entry_fee_status = "free"`):** 128 (public beaches, temples, ghats, parks, open monuments).
- **New verified-paid (`entry_fee_status = "paid"`):** 9 (ASI/official benchmarks: Taj Mahal, Agra Fort, Mehtab Bagh, Itimad-ud-Daulah, Fatehpur Sikri, Red Fort, Qutub Minar, Humayun's Tomb, Amber Fort).
- **New fee-unknown (`entry_fee_status = "unknown"`):** 224 — stored with numeric placeholder `0.0` solely to satisfy the existing NOT NULL DB column, while `MCDMRecommender` uses neutral prior `0.75`, `IntraDayRouteOptimizer` emits `admission_fee_status="unknown"` with `item_admission_fee=null` (never summed as verified ₹0), and UI renders **`Fee Unverified`**.
- **New ratings (`rating_status = "unavailable"`):** 361 — stored with placeholder `4.0` solely for NOT NULL DB schema compatibility; `MCDMRecommender` uses neutral prior `0.75` and never falsely claims `"Highly rated"`.
- **Legacy ratings preserved:** 40.

## Coordinate Sources
- All **32 new destination hubs** and **361 newly added attractions/experiences** were corroborated via live web searches referencing Wikipedia, GeoNames, Mapcarta, Wikidata, GeoView, `tajmahal.gov.in`, `agra.nic.in`, `raisen.nic.in`, `bdlmuseum.org`, `keralatourism.org`, and official property sites.
- Note on **Dandeli**: retains its existing `UNVERIFIED` empirical municipal centroid status from AUDIT-05/06.

## Accommodation Provenance (62 Total)
- **20 existing accommodations** (`dandeli`, `coorg`, `hampi`, `goa`): preserved byte-for-byte intact.
- **42 newly added accommodations** (1–3 per new destination): real heritage/luxury flagships and official state tourism corporation properties (RTDC, KTDC, ITDC, HPTDC, JKTDC, WBTDCL). All marked `is_verified: false`, `price_status: "UNVERIFIED_BENCHMARK"`, `rating_status: "unavailable"`, `booking_url: null`, `contact_phone: null`. Both backend (`AccommodationService`) and frontend (`AccommodationCard`) display **`Guest ratings unavailable`**.

## Limitations & Pending Verification
- 32 new destinations lack complete 3-tier accommodation coverage (especially verified budget/hostel entries with documented prices & ratings); only genuinely verified properties were added rather than inventing hotels.
- Exact live ticket prices and operating hours remain unverified for `224` newly added attractions/experiences (confirm locally before visiting).
- Seasonal data for the 32 new destinations captures **workbook suggested travel windows only** (no fabricated °C temperatures or mm rainfall totals).
