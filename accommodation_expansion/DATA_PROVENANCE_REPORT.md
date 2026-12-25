# Data Provenance Report

Every record in `data/accommodations.json` carries a structured `provenance` object documenting category, locality, pricing model & benchmark status, rating source & scale, coordinate verification level, operator type, source references, and verification date (`2026-12-25` for newly researched entries). Full per-record traceability is stored in `accommodation_expansion/SOURCE_TRACEABILITY.json`.

## Summary Counts
- **Existing Baseline Properties Preserved Verbatim:** `62`
- **Newly Researched Operational Properties:** `315`
- **Records with Official Website / Portal URL:** `171`
- **Records with Source-Verified/Documented Ratings:** `334`
- **Records Marked `rating_status = "unavailable"`:** `43` (`42` baseline expansion + `1` new: `amritsar-sgpc-saragarhi-sarai`)
- **Records with Null `rating` in `data/accommodations.json`:** `1`
- **Records with Documented Review Counts:** `9`

## Pricing Provenance Breakdown
- `estimated_benchmark`: `315`
- `baseline_benchmark`: `62`

## Coordinate Verification Breakdown
- `approximate_locality_verified`: `299`
- `baseline_62`: `62`
- `verified_map_pin`: `16`

## Non-Fabrication Policy
- Zero live booking availability claims, phone numbers, total room inventories (`verified_total_capacity: null` when unknown), or synthetic hero photo URLs were invented.
- Legacy SQLite revision `0002_add_accommodations` enforces `NOT NULL` on `accommodations.rating`; `seed.py` stores `4.0` strictly as a non-authoritative storage sentinel for unrated records (`rating=None`, `rating_status="unavailable"`), and Pydantic (`AccommodationBase.sanitize_unavailable_rating`) converts all unavailable-rating records back to `rating: null` in every API response and ranking step.
