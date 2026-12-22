# Travel Genie — Examination Morning Checklist

Follow this quick 5-minute checklist before entering the examination hall:

## Before Leaving / Setup
- [ ] Laptop fully charged + charger packed.
- [ ] Mobile hotspot ready as backup internet (only needed for OpenStreetMap tiles).
- [ ] Do **NOT** open `.env` or display secrets on screen.
- [ ] Confirm backup DB exists in `database_backups\`.

## Startup Verification (Run 5 Minutes Before Presentation)
- [ ] Open PowerShell Window 1:
  ```powershell
  cd C:\Users\kesha\Desktop\Travel-Genie\backend
  .\venv\Scripts\Activate.ps1
  uvicorn app.main:app --host 127.0.0.1 --port 8000
  ```
- [ ] Open PowerShell Window 2:
  ```powershell
  cd C:\Users\kesha\Desktop\Travel-Genie\frontend
  npm run dev -- --port 5173 --host 127.0.0.1
  ```
- [ ] Visit `http://127.0.0.1:8000/api/v1/health` → confirm `"status": "healthy"`, `"database": "connected"`.
- [ ] Visit `http://127.0.0.1:8000/docs` → confirm Swagger UI loads.
- [ ] Visit `http://127.0.0.1:5173` → confirm Landing Page renders cleanly (no console errors).
- [ ] Sign in using `<demo-email>` / `<demo-password>` (or register a clean presentation account).

## Pre-Flight Demo Dry Run
- [ ] Generate **3-day Hampi** trip (2 travelers, ₹15,000, Heritage, Auto, November).
- [ ] Verify **Intercity Transport** & **Accommodation Picker** tabs load (all 3 tiers visible).
- [ ] Verify **Leaflet map** tiles, markers, route polylines, and Day 1/2/3 filtering.
- [ ] Press **F5 (Refresh)** on `/itinerary/:id` → confirm itinerary reloads cleanly.
- [ ] Open **Chat (`/chat`)** → plan 3-day Hampi → replan to 2 days & ₹12,000 → confirm diff & click **View Map & Itinerary (2 Days)**.
- [ ] Keep **Coorg (3 days, Nature, Car)** in mind as backup demo (shows 19.05% distance reduction).

## Viva Readiness
- [ ] Remember exact MCDM weights: **Interest 35%, Season 25%, Popularity 15%, Rating 15%, Budget 10%**.
- [ ] Remember K-Means details: **Equirectangular projection, `k-means++`, `n_init=10`, `random_state=42`, outlier ratio ≤ 2.0 rebalancing**.
- [ ] Remember OR-Tools details: **`PATH_CHEAPEST_ARC` + `GUIDED_LOCAL_SEARCH` (500 ms limit), `Haversine × 1.30`, exact Held-Karp DP fallback**.
- [ ] Remember **honest answer on Gemini**: currently deterministic rule-based NLU + template NLG; Gemini config (`GEMINI_API_KEY`, `GEMINI_MODEL`, `google-genai`) is present but not yet invoked live.
- [ ] Remember **honest answer on distances/prices**: estimated benchmarks with provenance metadata, not live road-routing or booking APIs.
- [ ] Review `final_exam_readiness\TECHNICAL_VIVA_GUIDE.md` (35 Q&As) once before viva.

## Git Status Check (Optional)
- [ ] All changes are safely uncommitted in working tree on `feature/travel-genie-enhancements` (HEAD `07ebb3a`) — do not accidentally discard them with `git checkout` or `git reset`.
