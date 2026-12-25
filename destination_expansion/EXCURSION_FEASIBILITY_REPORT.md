# Excursion & Operational Feasibility Report (91 Flagged Excursions)

## Architectural Handling in `pipeline_service.py` & `route_optimizer.py`
1. **Dedicated Day Excursions (`excursion_type = "dedicated_day_excursion"`, distance > 22 km from hub):**
   - On **multi-day trips (`duration_days >= 2`)**: separated onto dedicated isolated day cluster(s) (`cluster_id >= 100`, 1 stop per day) so distant excursions never distort urban K-Means centroids or get packed unrealistically alongside city stops.
   - On **1-day trips (`duration_days == 1`)** when distance > 35 km: excluded from the city pack and recorded transparently under `deferred_attractions` with reason `"Requires a separate full-day excursion..."`.
2. **Permit & Closure Disclosure:** `route_optimizer.py` appends `permit_notes`, `seasonal_closure`, `weekly_closure`, and area-anchor notes directly into `visit_notes`. `DayScheduleCard.tsx` renders `Nearby Excursion`, `Dedicated Excursion`, `Permit Required`, and `Experience` badges.
3. **Non-Routable Area-Anchor Experiences:** Pure culinary/intangible experiences (`Hyderabadi biryani`, `Chandni Chowk street food`, `Amritsari kulcha`, `Jigarthanda drink`, `Dinner on Park Street`, `Manek Chowk night market`, `Yoga class in an ashram`, `Guided coffee estate walk`, etc.) carry `experience_type: "experience"`, `is_routable: false`, `anchor_type: "district_or_area_anchor"` with no fabricated venue/operator names.

## Permit-Required Sites
- **`gangtok_tsomgo_lake` (Tsomgo (Changu) Glacial Lake Excursion):** Protected Area Permit mandatory for visitors (arranged via Sikkim Tourism / registered tour operator with photo ID & photos).
- **`leh_khardung_la` (Khardung La Mountain Pass):** Requires Ladakh travel permit beyond South Pullu checkpost; brief stop only due to high altitude.
- **`leh_pangong_tso` (Pangong Tso (High-Altitude Excursion)):** Requires online Ladakh Environment & Development Fee registration for Indian citizens (lahdclehpermit.in) or Protected Area Permit via registered agent for foreign nationals.
- **`manali_rohtang_pass` (Rohtang Pass):** Requires online vehicle permit via Himachal tourism/SDM portal; subject to weather closures & Tuesday maintenance historically.
- **`sawai_jogi_mahal` (Jogi Mahal (Lake Edge)):** Exterior viewing typically part of permitted safari route.
- **`sawai_padam_talao` (Padam Talao Lake (Safari Zone View)):** Accessible only with valid Ranthambore safari zone permit.
- **`sawai_rajbagh_ruins` (Rajbagh Ruins):** Accessible only via permitted park safari routes.
- **`sawai_ranthambore_safari` (Ranthambore National Park Safari):** Mandatory advance safari permit via Rajasthan Forest Department portal (zone assigned at booking).
- **`srinagar_dachigam` (Dachigam National Park):** Forest Department entry permission required.

## Documented Seasonal Closures
- **`munnar_eravikulam_np` (Eravikulam National Park):** Closed annually February 1 to March 31 for Nilgiri Tahr calving season.
- **`rishikesh_ganges_rafting` (Ganges White-Water Rafting (Shivpuri Stretch)):** Typically suspended during heavy monsoon (July–mid-September).
- **`sawai_padam_talao` (Padam Talao Lake (Safari Zone View)):** Core zone closed July 1 to September 30.
- **`sawai_ranthambore_safari` (Ranthambore National Park Safari):** Core Zones 1–5 closed annually July 1 to September 30 (monsoon); limited buffer zones may operate.
- **`srinagar_tulip_garden` (Indira Gandhi Memorial Tulip Garden):** Open briefly only during spring tulip bloom (typically late March to April).
