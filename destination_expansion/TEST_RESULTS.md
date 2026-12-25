# Automated, Live API & Browser Test Results

## Summary
- **Backend Automated Tests (`pytest backend/tests/ -q`):** **158/158 PASSED** (`15` deprecation warnings, `0` failures, `168.24s`).
- **Frontend TypeScript Check & Production Build (`npx tsc --noEmit; npm run build`):** **PASSED** (0 errors, `dist/assets/index-BKhsT_Cf.js` 599.38 kB, built in `4.99s`).
- **Database Seeding & Idempotency (`backend/travel_genie.db`):** **PASSED** (Pass 1 inserted 32 dest / 6 cat / 384 seasonal / 361 attr / 42 acc; Pass 2 inserted 0 / 0 / 0 / 0 / 0; `integrity_check = ok`, `foreign_key_check = []`).
- **Live API End-to-End Scenarios (A–O):** **17/17 PASSED** (temporary QA account cleaned up afterward).
- **Browser QA (`http://127.0.0.1:5173`, `flash` browser subagent):** **6/6 Steps PASSED** with **0 JS console errors** and **0 failed local API requests**.

## Live API E2E Matrix (Scenarios A–O)
| Scenario | Resolved Dest | Days | Scheduled | Deferred | Dist (km) | Reduction | Latency (ms) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `A_Hampi_3d` | `hampi` | 3 | 8 | 2 | 4.966 | 11.53% | 2096.56 |
| `B_Mumbai_4d` | `mumbai` | 4 | 13 | 3 | 45.261 | 11.97% | 2611.26 |
| `C_Jaipur_3d` | `jaipur` | 3 | 10 | 2 | 18.147 | 0.37% | 2588.55 |
| `D_Varanasi_3d` | `varanasi` | 3 | 10 | 0 | 10.893 | 29.69% | 1095.18 |
| `E_Puducherry_3d` | `puducherry` | 3 | 6 | 5 | 10.256 | 43.36% | 3112.29 |
| `F_Manali_3d` | `manali` | 3 | 7 | 3 | 7.103 | 0.13% | 1612.13 |
| `G1_Leh_1d_excursion_guard` | `leh` | 1 | 3 | 1 | 37.925 | 44.64% | 546.63 |
| `G2_Leh_3d_pangong_dedicated` | `leh` | 3 | 7 | 5 | 81.881 | 31.37% | 3606.1 |
| `H_SriVijayaPuram_3d` | `sri_vijaya_puram` | 3 | 5 | 5 | 12.475 | 0.0% | 3105.1 |
| `I_SawaiMadhopur_2d` | `sawai_madhopur` | 2 | 7 | 1 | 40.627 | 0.63% | 1101.05 |
| `J_Rishikesh_3d` | `rishikesh` | 3 | 6 | 4 | 7.621 | 0.0% | 2610.48 |
| `K1_Alias_Panaji` | `goa` | 2 | 4 | 4 | 14.49 | 0.0% | 2596.23 |
| `K2_Alias_Madikeri` | `coorg` | 2 | 4 | 4 | 15.361 | 0.0% | 2600.41 |
| `M_Delhi_7d` | `delhi` | 7 | 16 | 0 | 11.908 | 30.86% | 1608.16 |
| `O1_Coorg_2d` | `coorg` | 2 | 4 | 4 | 20.177 | 19.05% | 2609.14 |
| `O2_Goa_3d` | `goa` | 3 | 6 | 6 | 32.652 | 0.0% | 3601.73 |
| `O3_Dandeli_2d` | `dandeli` | 2 | 4 | 4 | 20.568 | 27.87% | 2596.74 |

## Known Minor Cosmetic Observations (Non-Blocking)
1. On `/chat`, `ChatMessageRenderer.tsx` renders duplicate leading emojis on parsed summary lines (`🎯🎯`, `🚗🚗`, `⚡⚡`, `🚗💰`).
2. On chat-generated `/itinerary/...` pages without explicit party size, intercity transport label shows `"for  traveler."` / `"Total ( p)"` instead of defaulting to `1`.
3. Single-stop Day 3 badge in `DayScheduleCard.tsx` reads `"1 Stops"` instead of `"1 Stop"`.
