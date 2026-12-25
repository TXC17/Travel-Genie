# Dynamic Budget Integration Report

Verified `BudgetEstimationService` against the expanded 377-property dataset (read-only benchmark results):

| Scenario | Minimum Budget | Recommended Budget | Premium Budget | Latency (ms) | SQL Queries |
| :--- | :---: | :---: | :---: | :---: | :---: |
| Goa (19 pax, 3d) | ₹57,735 | ₹171,785 | ₹866,107 | 3.87 | 3 |
| Coorg (2 pax, 4d) | ₹8,877 | ₹24,743 | ₹142,695 | 2.38 | 3 |
| Jaipur (25 pax, 5d) | ₹113,925 | ₹433,674 | ₹2,246,093 | 2.31 | 3 |
| Mumbai (1 pax, 3d) | ₹3,091 | ₹15,152 | ₹71,290 | 2.36 | 3 |
| Hampi (5 pax, 3d) | ₹16,270 | ₹48,476 | ₹175,592 | 2.36 | 3 |
| Bengaluru (50 pax, 3d) | ₹138,810 | ₹395,129 | ₹1,699,909 | 2.25 | 3 |
| Leh (4 pax, 5d) | ₹21,168 | ₹76,680 | ₹184,710 | 2.21 | 3 |
| Sri Vijaya Puram (6 pax, 5d) | ₹34,272 | ₹100,116 | ₹245,101 | 2.33 | 3 |

- Strictly preserves `minimum <= recommended <= premium` (`test_36_to_38`).
- Preserves manual custom budgets (`test_39`).
- Zero double counting of selected lodging (`test_40_to_42`).
- 1-day trips compute `0` nights and `₹0` accommodation cost (`test_43`).
