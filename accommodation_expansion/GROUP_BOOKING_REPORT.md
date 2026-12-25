# Large-Group Booking Report

- **Party sizes verified (1, 2, 5, 19, 25, 50):** Automated parametrized tests (`test_26_to_31_party_sizes`) and live Browser QA Scenarios A, B, D, G, H, I passed cleanly.
- **Room math:** `rooms_needed = ceil(party_size / room_capacity)` for `per_room` properties.
- **Per-bed dorm math:** `beds_needed = party_size` and `total_cost = nights * price_per_bed * party_size` for `per_bed` hostels (`76` nationwide).
- **Verified total capacity:** Properties with `verified_total_capacity < party_size` are flagged `can_accommodate_group = False`, sorted last, and excluded from `lowest_cost_option`; if all cataloged properties are undersized, returns `CAPACITY_LIMITED`.
- **Availability disclaimer:** Always states estimated requirements require direct confirmation with the property.
- **Live examples verified:**
  - **Goa (19 pax, 3d, ₹60k):** 19 stays (5 eligible, 14 over-budget); cheapest hostel `Whoopers Hostel Palolem` `₹19,000` (`19 beds × ₹500 × 2 nights`).
  - **Jaipur (25 pax, 5d, ₹3L):** 12 stays (5 eligible including hostels ₹50k–₹80k and RTDC hotels ₹1.14L–₹1.46L).
  - **Bengaluru (50 pax, 3d, ₹5L):** 11 stays (6 eligible from ₹65k hostel to ₹4.25L hotel).
