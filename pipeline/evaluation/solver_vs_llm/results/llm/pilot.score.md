| Group | Rates (k/n [95% Wilson]) |
|---|---|
| feasible, primary | completed 0/0 [nan, nan]; parsed 0/0 [nan, nan]; valid 0/0 [nan, nan]; reference_optimal 0/0 [nan, nan]; false_claim 0/0 [nan, nan] |
| tier low | completed 0/0 [nan, nan]; parsed 0/0 [nan, nan]; valid 0/0 [nan, nan]; reference_optimal 0/0 [nan, nan]; false_claim 0/0 [nan, nan] |
| tier medium | completed 0/0 [nan, nan]; parsed 0/0 [nan, nan]; valid 0/0 [nan, nan]; reference_optimal 0/0 [nan, nan]; false_claim 0/0 [nan, nan] |
| tier high | completed 0/0 [nan, nan]; parsed 0/0 [nan, nan]; valid 0/0 [nan, nan]; reference_optimal 0/0 [nan, nan]; false_claim 0/0 [nan, nan] |
| summer user True | completed 0/0 [nan, nan]; parsed 0/0 [nan, nan]; valid 0/0 [nan, nan]; reference_optimal 0/0 [nan, nan]; false_claim 0/0 [nan, nan] |
| summer user False | completed 0/0 [nan, nan]; parsed 0/0 [nan, nan]; valid 0/0 [nan, nan]; reference_optimal 0/0 [nan, nan]; false_claim 0/0 [nan, nan] |
| infeasible | completed 0/0 [nan, nan]; parsed 0/0 [nan, nan]; valid 0/0 [nan, nan]; reference_optimal 0/0 [nan, nan]; false_claim 0/0 [nan, nan] |

Trials scored: 5. Alarms: 0.
First goal that differs (valid, not reference-optimal): {'S11': 0, 'S1': 0, 'S2': 0}.
Violation categories (primary): {}.
Repeats: {'samples_per_case': 0, 'cases': 0, 'valid_mean': None, 'valid_any': 0, 'valid_all': 0, 'ref_opt_any': 0, 'ref_opt_all': 0}.
Median completion tokens 11436, median seconds 734.063, total seconds 3265.6.

| Trial | Split | Tier | Summer | Outcome | Tokens | Seconds | Violations | Categories | Claim reason |
|---|---|---|---|---|---:|---:|---:|---|---|
| s017-k4#r0 | dev | medium | False | infeasible_claim | 2489 | 116.511 | 0 |  | Required courses CO2007, CO3001, CO3005, CO3093, MT2013, SP1035, SP1037, SP1039 are summer courses, but the student cannot take any summer courses as specified in 'Summers the student will study: none'. |
| s066-k5#r0 | dev | medium | True | invalid_plan | 14026 | 953.701 | 9 | elective, free, milestone, offering, prerequisite |  |
| s103-k5#r0 | dev | low | False | infeasible_claim | 11436 | 841.71 | 0 |  | Cannot fulfill group C electives as all required courses are summer and student cannot take summer courses. |
| s093-k5#r0 | dev | low | True | infeasible_claim | 8968 | 619.648 | 0 |  | Cannot fulfill group C's 15 credit requirement as all courses are summer-only and the student can only take 12 credits in term 253 (summer), leaving insufficient credits for the required 15. |
| s161-k4#r0 | dev | low | True | invalid_plan | 12490 | 734.063 | 6 | graduate_by, milestone, offering |  |
