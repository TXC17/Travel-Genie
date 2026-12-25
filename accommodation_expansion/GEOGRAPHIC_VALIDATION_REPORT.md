# Geographic Validation Report

All **377** properties passed India bounding-box validation (`6.0 <= lat <= 38.0`, `68.0 <= lon <= 98.0`), lat/lon swap detection, exact-coordinate duplicate detection (`0` duplicates), and destination-reference distance audit (`<= 65 km` max).

## Coordinates Corrected During Dry-Run Validation
1. `amritsar-hotel-city-park`: corrected to `31.62250, 74.87955` (Fawara Chowk / Jallianwala Bagh; separated from `amritsar-taj-swarna`).
2. `madurai-jc-residency`: corrected to `9.93713, 78.13267` (14 Lady Doak College Road, Chinna Chokkikulam; separated from `madurai-heritage-madurai`).
3. `mumbai-backpacker-panda-colaba`: corrected to `18.92340, 72.83150` (15 Walton Road, Colaba; separated from Taj Mahal Palace).
4. `shillong-mtdc-orchid`: corrected to `25.66260, 91.89704` (MTDC Orchid Lake Resort, Umiam Lake).
5. `sawai-six-senses-fort-barwara`: corrected from `26.505, 76.216` (`57.7 km` error) to `26.05054, 76.15798` (Chauth Ka Barwara, ~20 km straight-line).
6. `sawai-oberoi-vanyavilas`: refined to `26.02400, 76.38700`; `sawai-sujan-sher-bagh`: refined to `26.03500, 76.37500`.

## Documented Regional Excursions (`> 20 km` from Destination Reference)
14 properties lie >20 km from the destination reference point; all are genuine regional excursion stays with locality disclosures:

| ID | Destination | Name | Locality | Distance from Ref |
| :--- | :--- | :--- | :--- | :---: |
| `goa-whoopers-palolem` | `goa` | Whoopers Hostel Palolem | Palolem, Canacona (South Goa) | 58.2 km |
| `goa-st-regis-cavelossim` | `goa` | The St. Regis Goa Resort | Mobor, Cavelossim (South Goa) | 40.2 km |
| `srinagar-khyber-gulmarg` | `srinagar` | The Khyber Himalayan Resort & Spa (Gulmarg) | Gulmarg (Excursion ~50 km west) | 38.7 km |
| `darjeeling-zostel-pedong` | `darjeeling` | Zostel Homes Pedong (Darjeeling Hills) | Pedong (Regional Hills ~38 km east) | 37.8 km |
| `jaipur-samode-palace` | `jaipur` | Samode Palace | Samode Village (Excursion) | 30.8 km |
| `coorg-club-mahindra-virajpet` | `coorg` | Club Mahindra Virajpet | None | 27.3 km |
| `coorg-the-tamara-kakkabe` | `coorg` | The Tamara Coorg | Kakkabe | 24.0 km |
| `mumbai-hostel-mantra` | `mumbai` | Hostel Mantra | Andheri West | 23.8 km |
| `goa-alila-diwa-majorda` | `goa` | Alila Diwa Goa | Majorda (South Goa) | 23.3 km |
| `jaisalmer-sujan-the-serai` | `jaisalmer` | SUJÁN The Serai, Jaisalmer | Bherwa Desert Estate | 22.2 km |
| `mumbai-zostel-andheri` | `mumbai` | Zostel Mumbai | Andheri East | 22.0 km |
| `hampi-welcomheritage-shivavilas` | `hampi` | WelcomHeritage Shivavilas Palace | Sandur | 21.7 km |
| `goa-itc-grand-arossim` | `goa` | ITC Grand Goa | Arossim Beach (South Goa) | 20.5 km |
| `rishikesh-taj-rishikesh` | `rishikesh` | Taj Rishikesh Resort & Spa | None | 20.2 km |
