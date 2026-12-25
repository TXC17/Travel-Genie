# Performance Report

Measured directly against the seeded `backend/travel_genie.db` (`377` accommodations, `401` attractions, `2.25 MB`) with zero live external API calls during runtime:

| Operation | Latency | SQL Queries |
| :--- | :---: | :---: |
| `list_goa` | 28.72 ms | 1 |
| `list_jaipur` | 1.29 ms | 1 |
| `list_mumbai` | 1.04 ms | 1 |
| `list_sri_vijaya_puram` | 1.0 ms | 1 |
| `rec_goa_19_60k` | 4.86 ms | 3 |
| `rec_goa_itinerary_aware` | 3.97 ms | 3 |
| `rec_jaipur_25_300k` | 3.22 ms | 3 |
| `rec_bengaluru_50_500k` | 3.02 ms | 3 |
| `budget_goa_19p_3d` | 3.87 ms | 3 |
| `budget_coorg_2p_4d` | 2.38 ms | 3 |
| `budget_jaipur_25p_5d` | 2.31 ms | 3 |
| `budget_mumbai_1p_3d` | 2.36 ms | 3 |
| `budget_hampi_5p_3d` | 2.36 ms | 3 |
| `budget_bengaluru_50p_3d` | 2.25 ms | 3 |
| `budget_leh_4p_5d` | 2.21 ms | 3 |
| `budget_sri_vijaya_puram_6p_5d` | 2.33 ms | 3 |

- **Seed Execution Time:** Run 1 (`+315` rows): `437.3 ms`; Run 2 (`+0` rows): `374.5 ms`.
- **N+1 Check:** All listing endpoints execute **`1` SQL query**; recommendation & dynamic budget endpoints execute **`3` SQL queries**.
- **Map Overlay Guard:** Candidate markers only render when toggled ON and strictly for the current destination and current filters (never all `377` nationwide stays).
- **Full Backend Pytest Time:** `254.08s` (`266` tests).
- **Frontend Production Build Time:** `2.90s`.
