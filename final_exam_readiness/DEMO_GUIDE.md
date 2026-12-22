# Travel Genie — Live Examination Demo Guide

> **Exam Date Preparation:** Verified on Windows (PowerShell 5.1) with Python 3.13.9, Node.js v24.21.0, npm 11.19.0.

---

## 1. Prerequisites & Environment Configuration

Required runtime components (all verified installed on this machine):
- **Python 3.13.9** inside `backend\venv\`
- **Node.js v24.21.0 / npm 11.19.0** with `frontend\node_modules\` installed
- **Root `.env` file** present at `Travel-Genie\.env` (loaded automatically by `backend/app/core/config.py` regardless of whether Uvicorn is launched from `backend\` or the repo root)
- **Active SQLite database:** `backend\travel_genie.db` (seeded with 4 destinations, 40 attractions, 20 accommodations, 48 seasonal climate records, and 5 attraction categories; Alembic revision `0002_add_accommodations`)

> **Never expose secrets** during screen-sharing. Do NOT open `.env` in front of the examiner.

### Features Requiring Internet Connectivity
| Feature | Needs Internet? | Behavior Offline |
|---------|----------------|------------------|
| Backend API, Auth, MCDM, K-Means, OR-Tools, Chat, Replanning, SQLite | **No** | Works 100% offline locally |
| Accommodation & Intercity Transport Recommendations | **No** | Works 100% offline (curated DB/JSON) |
| Interactive Map Tiles (`tile.openstreetmap.org`) | **Yes** | Markers/routes render, tile background may stay grey offline |
| Google Fonts / Unsplash hero images (if any) | **Yes** | Fallback system fonts/UI render cleanly |
| Google Gemini API | **No** | Currently uses deterministic rule-based NLU & template NLG (no live Gemini HTTP calls made in runtime) |

---

## 2. Exact Windows PowerShell Startup Commands

Open **two separate PowerShell windows** from `C:\Users\kesha\Desktop\Travel-Genie`:

### Window 1 — Backend Server (FastAPI + Uvicorn)
```powershell
cd C:\Users\kesha\Desktop\Travel-Genie\backend
.\venv\Scripts\Activate.ps1
uvicorn app.main:app --host 127.0.0.1 --port 8000
```
Expected confirmation:
```text
INFO:     Uvicorn running on http://127.0.0.1:8000 (Press CTRL+C to quit)
```
Verify quickly:
- API Docs: `http://127.0.0.1:8000/docs`
- Health Check: `http://127.0.0.1:8000/api/v1/health` (must show `"status": "healthy"`, `"database": "connected"`)

### Window 2 — Frontend Server (React + Vite)
```powershell
cd C:\Users\kesha\Desktop\Travel-Genie\frontend
npm run dev -- --port 5173 --host 127.0.0.1
```
Expected confirmation:
```text
VITE v5.4.21  ready
Local: http://127.0.0.1:5173/
```
Open in Chrome/Edge: **`http://127.0.0.1:5173`** (or `http://localhost:5173`).

> **Note:** Both `localhost:5173` and `127.0.0.1:5173` are permitted in `ALLOWED_ORIGINS`.

---

## 3. Recommended Primary Demonstration Scenario

**Why Hampi (3 Days, 2 Travelers, ₹15,000, Heritage, Auto, November) is the best live demo:**
- Verified **paid + free attraction mix** (3 paid + 5 free = 8 scheduled stops across 3 days, 2 safely deferred for feasibility protection).
- **Non-zero optimization savings** (live test: `4.966 km`, `2.67%` saved; low-budget solo Hampi saves `25.91%`).
- **Complete 3-tier accommodation coverage** (5 Hampi properties: 2 Ultra-Budget, 2 Moderate / Mid-Range, 1 Ultra-Luxury).
- **Strong map clustering** (compact heritage ruins render beautifully on Leaflet/OpenStreetMap).
- **Fast deterministic runtime** (~90–150 ms total end-to-end).

### Step-by-Step Presentation Sequence (7–10 Minutes)

1. **Landing Page (`/`):**
   - Highlight the problem statement, 4-stage deterministic architecture (MCDM → K-Means → OR-Tools TSP → Conversational Replanning), and dark/light theme toggle.
2. **Authentication (Sign In / Register):**
   - Use demo account (`<demo-email>` / `<demo-password>`) OR register a fresh examiner-named account live.
   - Mention bcrypt password hashing and HS256 JWT Bearer authentication.
3. **Trip Planner Wizard (`/plan`):**
   - **Step 1 — Destination:** Select **Hampi** → click *Next*.
   - **Step 2 — Constraints:**
     - Duration: **3 Days**, Party Size: **2**, Budget: **₹15,000**, Month: **November**, Start Date: **2026-11-01**, Pace: **Moderate**, Transport: **Auto Rickshaw**, Interest: **Heritage & History**.
     - Scroll down to show **Intercity Transit Assistant** (Bengaluru → Hampi: 6 modes compared with cheapest/fastest/best).
     - Scroll to **Curated Lodging Optimizer** → click filter tabs (*All Stays*, *Ultra-Budget*, *Moderate / Mid-Range*, *Ultra-Luxury*) → select **KSTDC Hotel Mayura Bhuvaneshwari** or **Padma Guest House**.
   - **Step 3 — MCDM Preview:**
     - Click **Preview MCDM Recommendations**.
     - Point out **Rank #1**, **Composite Score**, and transparent **Interest / Season / Popularity / Rating** breakdowns + reason text.
     - Click **Generate Optimal Itinerary 🚀**.
4. **Optimized Itinerary View (`/itinerary/:trip_id`):**
   - Show **Optimization & Efficiency Benchmarks** card (estimated road travel, sightseeing time, distance saved %, and explicit **Sightseeing & Local Transit Cost** disclaimer with 1.30 detour factor disclosure).
   - Show **Deferred Attractions** card explaining feasibility protection.
   - Show **Day 1 / Day 2 / Day 3** cards (opening hours, dwell times, paid vs free admission fees, hotel origin/return legs).
   - Interact with **Spatial Route Map**: click **Day 1**, **Day 2**, **Day 3**, then **All Days** to demonstrate live route filtering.
   - **Refresh the browser (`F5`)** to prove full SQLite persistence (reloads cleanly from `GET /api/v1/trips/{trip_id}`).
5. **Dashboard (`/dashboard`):**
   - Show saved trips and chat sessions. Click the saved Hampi trip card to prove reopening works.
6. **Conversational AI & Smart Replanning (`/chat`):**
   - Send: `Plan a 3-day Hampi trip for 2 people with 15000 budget, heritage interests, auto`
   - After itinerary generates, send: `Change it to 2 days with budget 12000 and relaxed pace`
   - Point out **Smart Replanning Update** diff (changed constraints, removed/moved stops, distance & cost deltas).
   - Mention that parent `Trip` ID is preserved, `end_date` updates inclusively (`2026-11-02`), `TripPreference` updates without creating duplicate rows, and Itinerary v2 becomes current.
   - Click **View Map & Itinerary (2 Days)** to open the replanned route map.
7. **Swagger API Documentation (`/docs`) (Bonus for Examiner):**
   - Open `http://127.0.0.1:8000/docs` to show RESTful OpenAPI contract across all 12 routers.

---

## 4. Alternative Demonstration Scenario (Backup)

Use **Coorg (3 Days, 2 Travelers, ₹18,000, Nature, Car, October)** if you want to showcase higher route distance reduction:
- Live verified result: **19.05% route distance saved**, 5 scheduled stops (4 paid, 1 free), 5 deferred for feasibility, 5 curated Coorg stays (Zostel to Taj Madikeri).

To showcase **AUDIT-09 Leisure Days**:
- Generate a **12-day Dandeli trip** (10 available attractions → **10 sightseeing days + 2 explicit `LEISURE_DAY` rest days** with zero cost and zero travel distance).

---

## 5. Troubleshooting & Emergency Recovery

| Issue | Likely Cause | Fix |
|-------|-------------|-----|
| `Port 8000 already in use` | Old Uvicorn process still running | Run `Get-NetTCPConnection -LocalPort 8000 \| Select-Object OwningProcess` then `Stop-Process -Id <PID> -Force` |
| `Port 5173 already in use` | Old Vite process still running | Stop the PID or run `npm run dev -- --port 5174` (note: update CORS or use `localhost:5173`) |
| `ModuleNotFoundError: No module named 'fastapi'` | Wrong Python interpreter | Always run `.\venv\Scripts\uvicorn.exe` or activate `backend\venv\Scripts\Activate.ps1` |
| `CORS error` in browser | Origin mismatch | Ensure you visit `http://127.0.0.1:5173` or `http://localhost:5173` |
| Map tiles blank / grey | No internet connection | Expected offline behavior; markers & route lines still work. Switch to mobile hotspot if needed. |
| Frontend cannot reach backend | Backend not started or crashed | Check Window 1 logs and hit `http://127.0.0.1:8000/api/v1/health` |
| Need to restore clean database | Accidental demo edits | Stop backend, copy latest backup from `database_backups\backend_travel_genie_backup_*.db` to `backend\travel_genie.db`, restart backend. |
| Chat says "Please sign in" | Expired/missing JWT token | Click Sign In in the navbar and log back in. |
