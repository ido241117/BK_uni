| Group | Rates (k/n [95% Wilson]) |
|---|---|
| feasible, primary | completed 28/29 [0.83, 0.99]; parsed 28/29 [0.83, 0.99]; valid 0/29 [0.00, 0.12]; reference_optimal 0/29 [0.00, 0.12]; false_claim 15/29 [0.34, 0.69] |
| tier low | completed 9/9 [0.70, 1.00]; parsed 9/9 [0.70, 1.00]; valid 0/9 [0.00, 0.30]; reference_optimal 0/9 [0.00, 0.30]; false_claim 5/9 [0.27, 0.81] |
| tier medium | completed 11/11 [0.74, 1.00]; parsed 11/11 [0.74, 1.00]; valid 0/11 [0.00, 0.26]; reference_optimal 0/11 [0.00, 0.26]; false_claim 6/11 [0.28, 0.79] |
| tier high | completed 8/9 [0.57, 0.98]; parsed 8/9 [0.57, 0.98]; valid 0/9 [0.00, 0.30]; reference_optimal 0/9 [0.00, 0.30]; false_claim 4/9 [0.19, 0.73] |
| summer user True | completed 12/12 [0.76, 1.00]; parsed 12/12 [0.76, 1.00]; valid 0/12 [0.00, 0.24]; reference_optimal 0/12 [0.00, 0.24]; false_claim 3/12 [0.09, 0.53] |
| summer user False | completed 16/17 [0.73, 0.99]; parsed 16/17 [0.73, 0.99]; valid 0/17 [0.00, 0.18]; reference_optimal 0/17 [0.00, 0.18]; false_claim 12/17 [0.47, 0.87] |
| infeasible | completed 0/0 [nan, nan]; parsed 0/0 [nan, nan]; valid 0/0 [nan, nan]; reference_optimal 0/0 [nan, nan]; false_claim 0/0 [nan, nan] |

Trials scored: 29. Alarms: 0.
First goal that differs (valid, not reference-optimal): {'S11': 0, 'S1': 0, 'S2': 0}.
Violation categories (primary): {'offering': 9, 'milestone': 7, 'degree': 5, 'elective': 5, 'free': 5, 'group_max': 4, 'max_load': 4, 'prerequisite': 4, 'year_by_credits': 4, 'summer': 3, 'corequisite': 1}.
Repeats: {'samples_per_case': 1, 'cases': 0, 'valid_mean': None, 'valid_any': 0, 'valid_all': 0, 'ref_opt_any': 0, 'ref_opt_all': 0}.
Median completion tokens 10120, median seconds 464.863, total seconds 13045.8.

| Trial | Split | Tier | Summer | Outcome | Tokens | Seconds | Violations | Categories | Claim reason |
|---|---|---|---|---|---:|---:|---:|---|---|
| s102-k3#r0 | test | medium | False | infeasible_claim | 4007 | 176.874 | 0 |  | Required course SP1007 cannot be taken as it is only offered in summer terms, which the student is not studying. |
| s082-k5#r0 | test | medium | False | infeasible_claim | 3665 | 171.812 | 0 |  | Required courses CO2001, CO2039, CO3001 are only offered in summer terms, which the student cannot take due to their summer study restrictions. |
| s119-k3#r0 | test | medium | True | infeasible_claim | 8765 | 403.585 | 0 |  | Required summer courses cannot be scheduled within the available summer terms due to insufficient credit capacity. |
| s069-k7#r0 | test | low | True | invalid_plan | 13646 | 660.76 | 1 | degree |  |
| s009-k5#r0 | test | low | False | invalid_plan | 15280 | 749.159 | 16 | corequisite, degree, group_max, max_load, milestone, offering, prerequisite, summer |  |
| s169-k4#r0 | test | medium | False | infeasible_claim | 1554 | 77.988 | 0 |  | Required course SP1007 is a summer course, but the student will not study in summer terms, making it impossible to complete. |
| s193-k4#r0 | test | medium | True | invalid_plan | 11126 | 522.665 | 2 | milestone, offering |  |
| s095-k4#r0 | test | medium | True | invalid_plan | 15503 | 754.31 | 4 | max_load, milestone, offering |  |
| s122-k2#r0 | test | high | True | invalid_plan | 12113 | 612.376 | 14 | elective, free, milestone, offering, prerequisite, year_by_credits |  |
| s151-k1#r0 | test | high | True | invalid_plan | 15480 | 802.739 | 23 | degree, elective, free, max_load, offering, prerequisite, year_by_credits |  |
| s129-k1#r0 | test | high | False | infeasible_claim | 4803 | 211.081 | 0 |  | Required courses are all offered in summer terms, which the student cannot study due to their specified summer restrictions. |
| s090-k5#r0 | test | low | False | infeasible_claim | 4169 | 197.361 | 0 |  | Required courses SP1037 and SP1039 are summer courses, which the student cannot take as they have no summer terms planned. |
| s000-k7#r0 | test | low | True | invalid_plan | 10120 | 464.863 | 1 | group_max |  |
| s128-k6#r0 | test | low | False | invalid_plan | 9454 | 435.346 | 9 | elective, free, offering, summer |  |
| s162-k5#r0 | test | medium | False | invalid_plan | 12864 | 615.25 | 12 | offering, summer |  |
| s182-k3#r0 | test | high | True | infeasible_claim | 14344 | 713.015 | 0 |  | Credit limit in summer terms (max 12 credits) cannot be met when taking required courses and electives. |
| s180-k3#r0 | test | high | True | schema_error | 16029 | 815.607 | 0 |  |  |
| s101-k6#r0 | test | low | False | infeasible_claim | 4587 | 254.392 | 0 |  | Required course SP1037 is a summer course, but the student cannot study in summer terms. |
| s163-k4#r0 | test | medium | False | invalid_plan | 13871 | 666.542 | 5 | elective, free, max_load, milestone |  |
| s021-k6#r0 | test | low | False | infeasible_claim | 1576 | 91.882 | 0 |  | CO3335 is a required course that cannot be taken due to summer term restrictions. |
| s057-k1#r0 | test | high | False | token_limit | 16384 | 809.086 | 0 |  |  |
| s051-k5#r0 | test | medium | False | infeasible_claim | 5743 | 249.006 | 0 |  | Required courses are only offered in summer terms, which the student cannot study in. |
| s035-k4#r0 | test | low | False | infeasible_claim | 2837 | 138.1 | 0 |  | Required course CO2011 cannot be taken as it is only offered in summer terms, which the student is not studying. |
| s019-k3#r0 | test | medium | True | invalid_plan | 12385 | 588.374 | 21 | degree, elective, free, group_max, milestone, offering, year_by_credits |  |
| s004-k2#r0 | test | high | True | infeasible_claim | 10343 | 515.164 | 0 |  | The required courses exceed the available credit capacity in the allowed summer terms. |
| s109-k2#r0 | test | high | False | infeasible_claim | 6298 | 323.11 | 0 |  | Required course MT2013 is a summer course, but the student cannot study in summer terms as specified. |
| s139-k4#r0 | test | medium | False | infeasible_claim | 2105 | 118.093 | 0 |  | The required course SP1007 is offered only in summer terms, but the student is not studying in summer terms. |
| s050-k2#r0 | test | high | True | invalid_plan | 15731 | 803.788 | 10 | degree, group_max, milestone, offering, prerequisite, year_by_credits |  |
| s171-k7#r0 | test | low | False | infeasible_claim | 2413 | 103.468 | 0 |  | Required course MT2013 is offered only in summer terms, but the student cannot take any summer courses as specified under 'Summers the student will study' (none). |
