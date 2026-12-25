# Performance Measurement Report

Measured directly against the seeded SQLite database (`backend/travel_genie.db`, 36 destinations, 401 attractions, 62 accommodations, 432 seasonal records) using Python 3.13.9 (`time.perf_counter()`), after warm-up of `data/budget_benchmarks.json` cache (`@lru_cache`).

## 1. Dynamic Budget Estimation (`BudgetEstimationService.estimate_budget`)

| Scenario | Group Size | Days (Nights) | Latency | Min Estimate | Recommended | Premium | Slider Max |
|---|---:|---:|---:|---:|---:|---:|---:|
| A: Goa ₹60,000 | 19 | 3 (2) | 2.95 ms | ₹87,290 | ₹2,64,626 | ₹6,49,144 | ₹9,00,000 |
| B: Goa ₹1,50,000 | 19 | 3 (2) | 4.24 ms | ₹87,290 | ₹2,64,626 | ₹6,49,144 | ₹9,00,000 |
| C: Coorg ₹2,00,000 | 19 | 4 (3) | 4.01 ms | ₹98,168 | ₹3,16,421 | ₹7,77,140 | ₹12,50,000 |
| D: Jaipur ₹3,00,000 | 25 | 5 (4) | 3.95 ms | ₹1,93,751 | ₹2,81,761 | ₹17,00,423 | ₹25,00,000 |
| E: Mumbai ₹30,000 | 2 | 3 (2) | 4.06 ms | ₹49,629 | ₹53,661 | ₹63,168 | ₹1,00,000 |
| F: Hampi ₹5,000 | 1 | 1 (0) | 3.54 ms | ₹1,141 | ₹2,017 | ₹8,725 | ₹1,00,000 |
| G: Goa ₹10,00,000 | 10 | 5 (4) | 3.73 ms | ₹69,221 | ₹2,43,240 | ₹5,79,247 | ₹12,50,000 |
| H: Bengaluru ₹5,00,000 | 50 | 3 (2) | 3.96 ms | ₹10,65,028 | ₹11,68,474 | ₹15,40,133 | ₹22,50,000 |
| I: Munnar ₹1,00,000 | 19 | 3 (2) | 3.64 ms | ₹1,27,697 | ₹1,52,662 | ₹2,07,427 | ₹3,00,000 |

- Average budget estimation latency: **3.79 ms** (range: 2.95–4.24 ms).
- Zero TSP/OR-Tools calls are triggered on slider movement!

## 2. Accommodation Recommendations (`AccommodationService.get_recommendations`)

| Scenario | Group Size | Nights | Latency | Result Status | Count (Within Total) |
|---|---:|---:|---:|---|---:|
| Goa ₹60,000 | 19 | 2 | 4.88 ms | `INSUFFICIENT_BUDGET` | 5 (1) |
| Goa ₹1,50,000 | 19 | 2 | 4.76 ms | `SUFFICIENT_BUDGET` | 5 (3) |
| Coorg ₹2,00,000 | 19 | 3 | 4.33 ms | `SUFFICIENT_BUDGET` | 5 (3) |
| Jaipur ₹3,00,000 | 25 | 4 | 3.90 ms | `SUFFICIENT_BUDGET` | 3 (2) |
| Bengaluru ₹5,00,000 | 50 | 2 | 3.35 ms | `INSUFFICIENT_BUDGET` | 1 (0) |
| Mumbai ₹30,000 | 2 | 2 | 3.43 ms | `INSUFFICIENT_BUDGET` | 1 (0) |

- Average accommodation ranking latency: **4.11 ms** (range: 3.35–4.88 ms).

## 3. Frontend Safeguards & Bundle Size

- Debounce: **280 ms** timer on `DynamicBudgetPlanner` requests.
- Stale-response protection: `AbortController` + monotonically increasing `latestReqIdRef`.
- Bundle delta: `599.38 kB` → `637.05 kB` (`+37.67 kB` raw / `+8.59 kB` gzipped), `0` new npm packages.
