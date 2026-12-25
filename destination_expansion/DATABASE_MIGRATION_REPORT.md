# Database Migration & Seeding Report

- **Active Database:** `backend/travel_genie.db`
- **Alembic Schema Version:** `[('0002_add_accommodations',)]` (NO destructive schema migrations required; existing `0001` ↔ `0002` migration tests untouched and passing).
- **Pre-Expansion Backups Created:** `database_backups/backend_travel_genie_pre_expansion_20261225_182736.db` (`561,152` bytes) and `database_backups/root_travel_genie_pre_expansion_20261225_182736.db` (`344,064` bytes).
- **Metadata Strategy:** Rich provenance (`entry_fee_status`, `rating_status`, `experience_type`, `is_routable`, `anchor_type`, `is_excursion`, `excursion_type`, `permit_required`, `seasonal_closure`, `weekly_closure`, `booking_required`, `workbook_source_url`) stored inside the existing JSON `provenance` column for 100% backward compatibility with `Attraction`, `Accommodation`, and `SeasonalData` schemas.

## Before vs. After Table Counts (Post QA Cleanup)

| Table | Before | After | Status |
| --- | ---: | ---: | --- |
| `destinations` | 4 | 36 | +32 new canonical |
| `attraction_categories` | 5 | 11 | +6 workbook-aligned |
| `attractions` | 40 | 401 | +361 verified new |
| `accommodations` | 20 | 62 | +42 verified new |
| `seasonal_data` | 48 | 432 | +384 workbook windows |
| `users` | 6 | 6 | Preserved |
| `trips` | 22 | 22 | Preserved |
| `trip_preferences` | 22 | 22 | Preserved |
| `itineraries` | 22 | 22 | Preserved |
| `itinerary_days` | 71 | 71 | Preserved |
| `itinerary_items` | 150 | 150 | Preserved |
| `chat_sessions` | 48 | 48 | Preserved |
| `chat_messages` | 26 | 26 | Preserved |

## Integrity & Idempotency
- `PRAGMA integrity_check`: `[('ok',)]`
- `PRAGMA foreign_key_check`: `[]`
- Second consecutive seed pass inserted: `destinations=0, categories=0, seasonal_records=0, total_attractions=0, accommodations=0, users=0`.
