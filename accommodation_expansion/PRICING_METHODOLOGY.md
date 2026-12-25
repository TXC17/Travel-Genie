# Pricing Methodology Report

- **Currency:** 100% `INR` (`0` non-INR records, `0` zero/negative rates).
- **Room-Based Billing (`per_room` — `301` properties):** `total_cost = nights * price_per_night * ceil(party_size / room_capacity)`.
- **Per-Bed Dormitory Billing (`per_bed` — `76` properties):** `total_cost = nights * price_per_bed * party_size`. The NOT NULL `price_per_night` DB column holds a positive room/upper benchmark rate (never `0`), while `AccommodationService`, `BudgetEstimationService`, `AccommodationCard`, `AccommodationPicker`, and `MapComponent` always bill and display `₹X/bed/night` and bed count for `per_bed` stays.
- **Price Ranges:** Stored as `provenance.price_range_min` and `provenance.price_range_max` and displayed when `max > min` (e.g. `₹4,500–₹8,000/night`).
- **Unknown Pricing Guard:** Any record with `pricing_status == "unknown"` is flagged `is_unknown_price = True`, excluded from `lowest_cost_option` and `within_budget_only`, and never treated as `₹0`.
- **Tariff Disclaimer:** All tariffs are indicative public benchmark estimates excluding live seasonal surges, dynamic discounts, GST/local taxes, and live inventory availability.
