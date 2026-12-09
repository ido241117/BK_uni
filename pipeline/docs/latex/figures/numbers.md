# Numbers for main.tex (condition A)

Written by `python docs/latex/figures.py` from stored outputs. Do not edit by hand.

## Graduation semester (students per main semester)

- Agent record (graduates): 7: 59, 8: 63, 9: 23, 10: 10, 11: 4, 12: 1
- Solver plan: 4: 46, 5: 105, 6: 49
- Official plan: 8: 200

## Paired differences, solver minus other plan (mean [95% bootstrap CI], n)

- grad_k, solver - official: -2.985 [-3.085, -2.890], n 200
- grad_k, solver - baseline: -2.985 [-3.085, -2.890], n 200
- grad_k, solver - agent record: -2.605 [-2.800, -2.400], n 200
- exp_failed_credits, solver - official: -0.347 [-0.444, -0.251], n 200
- exp_failed_credits, solver - baseline: -0.347 [-0.443, -0.251], n 200
- exp_failed_credits, solver - agent record: +3.402 [+1.911, +5.223], n 200
- cost, solver - official: -7.216 [-8.160, -6.235], n 200
- cost, solver - baseline: -7.032 [-7.886, -6.152], n 200
- cost, solver - agent record: -2.119 [-4.736, +0.805], n 200
- gpa_first, solver - official: +0.018 [+0.009, +0.028], n 200
- gpa_first, solver - baseline: +0.018 [+0.009, +0.028], n 200
- gpa_first, solver - agent record: +0.026 [+0.014, +0.038], n 200

## Break-even scans (solver minus official expected failed credits)

- workload+: difference at 0 -0.347; break-even 0.005612569335238086; 95% CI [0.004171065459459622, 0.006960725594728038]; bootstrap share without crossing 0.00; bound 1.25
- year+: difference at 0 -0.347; break-even 0.03626186915514842; 95% CI [0.026925067232197373, 0.0455043987183121]; bootstrap share without crossing 0.00; bound 3.3333333333333335
- year-: difference at 0 -0.347; break-even None; 95% CI [None, None]; bootstrap share without crossing 1.00; bound -3.3333333333333335

## Realism

- synthetic first attempts 8038, mean 6.56; real 115, mean 8.33
- credits per main semester (k: real; synthetic median [p10, p90]): 1: [14, 14, 14, 14, 16] 16 [14, 16]; 2: [15, 18, 18, 19, 18] 17 [14, 19]; 3: [18, 18, 17, 17, 18] 17 [14, 19]; 4: [17, 17, 18, 15, 17] 16 [14, 18]; 5: [16, 16, 16, 16, 17] 16 [13, 19]; 6: [18, 18, 18, 15, 22] 17 [14, 19]; 7: [13, 19, 13, 16, 14] 16 [9, 18]; 8: [10, 10, 16, 10] 13.5 [3, 17]

## Solver plan loads (condition A)

- main terms 1003: median 24, min 10, max 26, share >= 22 credits 0.781
- summers with courses 202: credits 9 to 12
- summers per plan: {0: 99, 2: 101}; (summer opt-in, plan uses a summer): {('True', True): 101, ('False', False): 99}
- statuses: {('SAT_NOT_PROVEN_OPTIMAL', 'time_limit'): 200}
- plans with a term above 25 credits (S11 > 0): 6

## Test set (frozen)

- settings: {"pool": "main", "seed": 2026, "n_combos": 120, "time_limit": 30.0, "goals": ["S11", "S1", "S2"], "built": "2026-12-09 09:15"}
- summary: {"states": 1267, "combinations": 120, "kept": 118, "discarded": 2, "tier_shortfall": {"low": 0, "medium": 0, "high": 0}, "split": {"test": 60, "dev": 10, "infeasible": 10}}
- cases 70 by split {'test': 60, 'dev': 10}; remaining required per tier {'low': (0, 9), 'medium': (10, 20), 'high': (21, 30)}
- statuses (CP-SAT, optimized ASP): {('OPTIMAL', 'SAT_NOT_PROVEN_OPTIMAL'): 37, ('OPTIMAL', 'OPTIMAL'): 31, ('SAT_NOT_PROVEN_OPTIMAL', 'OPTIMAL'): 1, ('SAT_NOT_PROVEN_OPTIMAL', 'SAT_NOT_PROVEN_OPTIMAL'): 1}
- CP-SAT seconds median 0.51, max 30.6; optimized ASP median 30.03
- goal values differ: 2; invalid plans: 0
- infeasible: 10, mutations {'deadline_before_minimum': 4, 'load_cap_too_low': 3, 'course_not_offered': 3}, statuses {('UNSAT', 'UNSAT'): 10}
- prompt characters: median 5641
- values differ in s180-k3: CP-SAT SAT_NOT_PROVEN_OPTIMAL [0, 7, 97], optimized ASP OPTIMAL [0, 6, 97]
- values differ in s057-k1: CP-SAT SAT_NOT_PROVEN_OPTIMAL [8, 16, 130], optimized ASP SAT_NOT_PROVEN_OPTIMAL [0, 9, 106]
- factor levels over the 70 cases: {('fails', '0'): 30, ('fails', '1'): 23, ('fails', '2+'): 17, ('horizon', 'exact'): 18, ('horizon', 'none'): 19, ('horizon', 'plus1'): 33, ('interests', 'none'): 35, ('interests', 'stated'): 35, ('load', 'heavy'): 23, ('load', 'light'): 25, ('load', 'preferred'): 22, ('progress', 'early'): 21, ('progress', 'late'): 27, ('progress', 'middle'): 22, ('transfer', 'english'): 31, ('transfer', 'none'): 39}
- specializations in the pool: {'(no major)': 41, 'CNDL': 42, 'CNPM': 26, 'MMANM': 19, 'TTNT': 25, 'XLA': 47}
- specializations in the 70 cases: {'(no major)': 14, 'CNDL': 15, 'CNPM': 10, 'MMANM': 6, 'TTNT': 10, 'XLA': 15}
