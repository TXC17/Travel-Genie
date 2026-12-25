# Performance Benchmark Report

Measured live against `http://127.0.0.1:8000` (FastAPI + SQLite `backend/travel_genie.db`, 36 destinations, 401 attractions, 62 accommodations, 432 seasonal records):

| Operation | Latency (ms) | Notes |
| --- | ---: | --- |
| `GET /api/v1/destinations` (36 records) | **15.59** | Single SQL query |
| `GET /api/v1/destinations?q=port+blair` | **15.81** | Alias search |
| `GET /api/v1/attractions` (all 401 records) | **28.53** | Full catalog load |
| `GET /api/v1/recommendations/seasonal-compare?travel_month=11` | **4.55** | 36 destinations ranked |
| `POST /api/v1/transport/intercity-recommendations` (Chennai → Port Blair) | **26.73** | Island corridor rule |
| `GET /api/v1/accommodations/recommendations/query` (Jaipur) | **23.44** | Honest rating handling |
| Chat Turn 1 (Jaipur 3-day) | **2626.29** | Full pipeline + persistence |
| Chat Replan (Jaipur 3d → 2d, ₹20k → ₹12k) | **1113.68** | Diff + re-optimization |

## Pipeline Stage Breakdown
- **Mumbai 4-Day (`mumbai`):** MCDM `1.75 ms` | K-Means `60.81 ms` | OR-Tools `2509.23 ms` | DB `17.6 ms` | NLG `0.06 ms`.
- **Delhi 7-Day (`delhi`):** MCDM `0.96 ms` | K-Means `61.6 ms` | OR-Tools `1504.04 ms` | DB `11.94 ms` | NLG `0.04 ms`.
- Note: OR-Tools `time_limit.FromMilliseconds(500)` keeps every single-day optimization deterministically bounded even on 7-day metro trips.
