# Duplicate Reconciliation Report

Automated validation (`scratch/merge_and_validate.py`) checked all `377` records (`62` baseline + `315` new) across 36 destinations for:
- Duplicate IDs: **0 found**
- Exact normalized name duplicates within destination: **0 found**
- Exact coordinate duplicates within destination: **0 found**
- Fuzzy name similarity (`SequenceMatcher >= 0.80` or core-token match) and proximity (`< 120 m`): **manually audited; zero duplicate properties found**

## Key Reconciliations & Exclusions During Research
- **The Leela Goa → The St. Regis Goa Resort (Mobor, Cavelossim):** Rebranded property — added strictly once as `goa-st-regis-cavelossim`.
- **Shillong Historic Hotel Orchid (Polo):** Under PPP redevelopment into Aurika Hotel — replaced combined draft entry with the operational **MTDC Orchid Lake Resort (Umiam)** (`shillong-mtdc-orchid`, `25.66260, 91.89704`, official Meghalaya Tourism portal).
- **Non-accommodation listings excluded:** `Bademiya` (restaurant), `Hotel RRR` (restaurant), `PTDC Seagull` (cruise), `Taj Exotica Andamans` (Havelock Island, not Port Blair).
- **Unconfirmed chain branches excluded:** `Zostel Ranthambore`, `Zostel Dandeli`, `Zostel Ahmedabad`, `Zostel Bhubaneswar`.
- **Low-citation hostels excluded:** `The Pandemic Hostel`, `Epeia Backpackers`, `Muffassil`, `Folk Hostel`, `goSTOPS Chandigarh`.

## Audited Legitimate Close-Proximity Pairs (`< 120 m`, Distinct Properties)
All 8 remaining pairs `< 120 m` are genuine distinct neighboring properties:
1. `ahmedabad`: The House of MG vs Lemon Tree Premier, Sabarmati Riverfront (`61 m`)
2. `amritsar`: Taj Swarna vs Sarovar Premiere Amritsar (`115 m`)
3. `jaisalmer`: Zostel Jaisalmer vs Moustache Jaisalmer (`97 m`)
4. `leh`: The Grand Dragon Ladakh vs The Indus Valley (`52 m`)
5. `madurai`: Hotel Supreme vs Hotel Royal Court (`94 m`)
6. `manali`: Zostel Manali (Old Manali) vs The Hosteller Old Manali (`73 m`)
7. `mumbai`: The Taj Mahal Palace vs Bentley's Hotel (`113 m`)
8. `udaipur`: The Hosteller Udaipur vs Moustache Udaipur (`69 m`)
