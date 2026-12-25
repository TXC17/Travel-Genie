# Seasonal Data Report

- **Total Seasonal Records:** **432** (`36 destinations × 12 months`).
- **Existing 4 Destinations (48 records):** Preserved untouched with original `India Meteorological Department (IMD) Climate Normals & State Tourism Advisories` provenance.
- **32 New Destinations (384 records):** Generated faithfully from the workbook `Calendar` worksheet (`Jan`–`Dec` `Yes`/blank columns), properly handling cross-year ranges (`Nov–Feb`, `Oct–Mar`, `Dec–Feb`, `Oct–Apr`, `Oct–Feb`, `Feb–Apr, Oct–Nov`, `Mar–May, Oct–Nov`, `Jun–Sep`, `Apr–Jun`, `Mar–Jun`, `Nov–Dec`).

## Provenance Fix in `backend/app/utils/seed.py`
Previously, `seed.py` hardcoded IMD provenance for every seeded seasonal record. It now preserves `m_data["provenance"]` when present, so all 384 new records explicitly carry:
- `verification_status`: `"WORKBOOK_SUITABILITY_ONLY"`
- `source`: actual hyperlink URL from the workbook `Calendar` sheet (e.g., `audleytravel.com`, `meghalayatourism.in`, `himachaltourism.gov.in`, `cntraveller.in`, `darjeeling-tourism.com`)
- `rainfall_level`: `"Not specified"` | `crowd_demand`: `"Not specified"` (no fabricated weather metrics).

## Known Seasonal Advisories Embedded
- **Munnar (`munnar`, Feb–Mar):** Eravikulam National Park annual calving closure (Feb 1 – Mar 31).
- **Sawai Madhopur (`sawai_madhopur`, Jul–Sep):** Ranthambore core zones (1–5) monsoon closure (Jul 1 – Sep 30).
- **Leh (`leh`, Nov–Apr):** Outside suggested Jun–Sep window; high passes frequently snowbound.
- **Manali (`manali`, Dec–Mar):** Outside suggested Apr–Jun window; high mountain passes may be snowbound.
- **Rishikesh (`rishikesh`, Jul–Aug):** Monsoon period; river rafting typically suspended (`water_sports: false`).
