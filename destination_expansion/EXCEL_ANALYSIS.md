# Excel Workbook Analysis

- **Source File:** `C:\Users\kesha\Desktop\India_Travel_Guide.xlsx`
- **Extraction Method:** Lossless Python stdlib (`zipfile` + `xml.etree.ElementTree`) preserving all cells, row indices, formulas, and actual hyperlink target URLs (`openpyxl` was not installed in `backend/venv`).
- **Role of Workbook:** Treated as the requested implementation scope and research starting point, not as independently verified factual evidence.

## Worksheet Summary

| Worksheet | Data Rows | Key Columns | Hyperlink Targets Extracted |
| --- | ---: | --- | --- |
| `Destinations` | 35 | City or base, State or UT, Best for, Suggested months, Highlight 1–3, Guide | `incredibleindia.gov.in`, `tourism.rajasthan.gov.in` |
| `Experiences` | 105 | Interest, Experience, City or base, State or UT, Suggested months, Trip note, Source | `incredibleindia.gov.in`, `keralatourism.org`, `kodagu.nic.in`, `hyderabadtourism.travel`, `tourism.rajasthan.gov.in` |
| `Calendar` | 35 | City or base, Suggested months, Jan–Dec (`Yes`/blank), Season guide | `audleytravel.com`, `meghalayatourism.in`, `himachaltourism.gov.in`, `cntraveller.in`, `darjeeling-tourism.com` |

## Unique Workbook Experience Interests (11)
`Adventure`, `Beaches`, `Culture`, `Food`, `History`, `Modern`, `Nature`, `Science`, `Spiritual`, `Wellness`, `Wildlife`

## Traceability Status Summary
- Destinations mapped: **35 / 35**
- Experiences mapped: **105 / 105** (`unmapped_experiences = 0`)
- Calendar rows mapped: **35 / 35**
- Full row-by-row JSON trace: [`WORKBOOK_TRACEABILITY.json`](./WORKBOOK_TRACEABILITY.json)
