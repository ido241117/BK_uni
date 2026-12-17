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
- exp_failed_credits, solver - official: -0.181 [-0.287, -0.078], n 200
- exp_failed_credits, solver - baseline: -0.181 [-0.287, -0.077], n 200
- exp_failed_credits, solver - agent record: +3.569 [+2.069, +5.380], n 200
- cost, solver - official: -8.685 [-9.475, -7.889], n 200
- cost, solver - baseline: -8.500 [-9.205, -7.777], n 200
- cost, solver - agent record: -3.587 [-6.169, -0.681], n 200
- gpa_first, solver - official: +0.009 [-0.001, +0.018], n 200
- gpa_first, solver - baseline: +0.009 [-0.001, +0.018], n 200
- gpa_first, solver - agent record: +0.016 [+0.005, +0.028], n 200

## Break-even scans (solver minus official expected failed credits)

- workload+: difference at 0 -0.181; break-even 0.0028310980677047426; 95% CI [0.001246594363416042, 0.004367001277802604]; bootstrap share without crossing 0.00; bound 1.4285714285714286
- year+: difference at 0 -0.181; break-even 0.018662834222383264; 95% CI [0.00829947944178647, 0.028612781204890792]; bootstrap share without crossing 0.00; bound 3.3333333333333335
- year-: difference at 0 -0.181; break-even None; 95% CI [None, None]; bootstrap share without crossing 1.00; bound -3.3333333333333335

## Realism

- synthetic first attempts 8038, mean 6.56; real 115, mean 8.33
- credits per main semester (k: real; synthetic median [p10, p90]): 1: [14, 14, 14, 14, 16] 16 [14, 16]; 2: [15, 18, 18, 19, 18] 17 [14, 19]; 3: [18, 18, 17, 17, 18] 17 [14, 19]; 4: [17, 17, 18, 15, 17] 16 [14, 18]; 5: [16, 16, 16, 16, 17] 16 [13, 19]; 6: [18, 18, 18, 15, 22] 17 [14, 19]; 7: [13, 19, 13, 16, 14] 16 [9, 18]; 8: [10, 10, 16, 10] 13.5 [3, 17]

## Solver plan loads (condition A)

- main terms 1003: median 24, min 6, max 25, share >= 22 credits 0.800
- summers with courses 176: credits 7 to 12
- summers per plan: {0: 99, 1: 26, 2: 75}; (summer opt-in, plan uses a summer): {('True', True): 101, ('False', False): 99}
- statuses: {('SAT_NOT_PROVEN_OPTIMAL', 'time_limit'): 200}
- plans with a term above 25 credits (S11 > 0): 0
- re-solve (step 3r): 7 flagged of 200, limit [240.0], kept {'resolve': 7}, (first-pass vector, re-solve vector): {((1, 8, 0), (0, 8, 0)): 7}; re-solve statuses {'FEASIBLE': 7}

## Test set (frozen)

- settings: {"pool": "main", "seed": 2026, "n_combos": 120, "time_limit": 30.0, "goals": ["S11", "S1", "S2"], "built": "2026-12-16 05:23"}
- summary: {"states": 1267, "combinations": 120, "kept": 118, "discarded": 2, "tier_shortfall": {"low": 0, "medium": 0, "high": 0}, "split": {"test": 60, "dev": 10, "infeasible": 10}}
- cases 70 by split {'test': 60, 'dev': 10}; remaining required per tier {'low': (0, 9), 'medium': (10, 20), 'high': (21, 30)}
- statuses (CP-SAT, optimized ASP): {('OPTIMAL', 'SAT_NOT_PROVEN_OPTIMAL'): 38, ('OPTIMAL', 'OPTIMAL'): 31, ('SAT_NOT_PROVEN_OPTIMAL', 'OPTIMAL'): 1}
- CP-SAT seconds median 0.87, max 30.4; optimized ASP median 30.04
- goal values differ: 1; invalid plans: 0
- infeasible: 10, mutations {'deadline_before_minimum': 4, 'load_cap_too_low': 3, 'course_not_offered': 3}, statuses {('UNSAT', 'UNSAT'): 10}
- prompt characters: median 6135
- values differ in s180-k3: CP-SAT SAT_NOT_PROVEN_OPTIMAL [0, 10, 97], optimized ASP OPTIMAL [0, 6, 97]
- factor levels over the 70 cases: {('fails', '0'): 30, ('fails', '1'): 23, ('fails', '2+'): 17, ('horizon', 'exact'): 18, ('horizon', 'none'): 19, ('horizon', 'plus1'): 33, ('interests', 'none'): 35, ('interests', 'stated'): 35, ('load', 'heavy'): 23, ('load', 'light'): 25, ('load', 'preferred'): 22, ('progress', 'early'): 21, ('progress', 'late'): 27, ('progress', 'middle'): 22, ('transfer', 'english'): 31, ('transfer', 'none'): 39}
- specializations in the pool: {'(no major)': 41, 'CNDL': 42, 'CNPM': 26, 'MMANM': 19, 'TTNT': 25, 'XLA': 47}
- specializations in the 70 cases: {'(no major)': 14, 'CNDL': 15, 'CNPM': 10, 'MMANM': 6, 'TTNT': 10, 'XLA': 15}

## Conditions A, B and C

### Condition A (load mapping none)
- solver (n 200): legal 200; grad_k 5.01 [4.92, 5.11]; cost 101.32 [100.52, 102.11]; summers 0.88 [0.74, 1.01]; exp_failed_credits 12.90 [10.49, 15.43]; warned_semesters 1.08 [0.83, 1.33]; gpa_first 2.24 [2.13, 2.35]; load_dev 6.97 [6.76, 7.19]
- official (n 200): legal 200; grad_k 8.00 [8.00, 8.00]; cost 110.00 [110.00, 110.00]; summers 0.00 [0.00, 0.00]; exp_failed_credits 13.08 [10.65, 15.64]; warned_semesters 1.90 [1.50, 2.31]; gpa_first 2.23 [2.12, 2.34]; load_dev 1.60 [1.48, 1.72]
- record (n 200): legal 200; grad_k 7.62 [7.42, 7.82]; cost 104.90 [102.16, 107.49]; summers 1.21 [1.01, 1.40]; exp_failed_credits 9.33 [7.95, 10.71]; warned_semesters 1.60 [1.24, 1.97]; gpa_first 2.22 [2.11, 2.34]; load_dev 2.73 [2.53, 2.94]
- solver_minus_official: grad_k -2.98 [-3.08, -2.89]; cost -8.68 [-9.48, -7.89]; exp_failed_credits -0.18 [-0.29, -0.08]; failed_credits -0.26 [-0.58, +0.06]; gpa_first +0.01 [-0.00, +0.02]; load_dev +5.37 [+5.07, +5.65]; interest_match -0.30 [-0.32, -0.28]
- solver_minus_record: grad_k -2.60 [-2.80, -2.40]; cost -3.59 [-6.17, -0.68]; exp_failed_credits +3.57 [+2.07, +5.38]; failed_credits +3.40 [+1.83, +5.22]; gpa_first +0.02 [+0.01, +0.03]; load_dev +4.24 [+3.94, +4.55]; interest_match -0.29 [-0.31, -0.26]
- first pass stopped by: {'time_limit': 200}; final statuses: {('SAT_NOT_PROVEN_OPTIMAL', 'time_limit'): 200}
- re-solve (step 3r): 7 flagged of 200, limit [240.0], kept {'resolve': 7}, (first-pass vector, re-solve vector): {((1, 8, 0), (0, 8, 0)): 7}; re-solve statuses {'FEASIBLE': 7}
- solver graduation semester: {4: 46, 5: 105, 6: 49}
- break-even workload+: difference at 0 -0.181; break-even 0.0028310980677047426; 95% CI [0.001246594363416042, 0.004367001277802604]; bootstrap share without crossing 0.00
- break-even year+: difference at 0 -0.181; break-even 0.018662834222383264; 95% CI [0.00829947944178647, 0.028612781204890792]; bootstrap share without crossing 0.00
- break-even year-: difference at 0 -0.181; break-even None; 95% CI [None, None]; bootstrap share without crossing 1.00

### Condition B (load mapping preferred)
- solver (n 200): legal 200; grad_k 7.22 [7.13, 7.31]; cost 105.53 [104.70, 106.47]; summers 1.23 [1.04, 1.42]; exp_failed_credits 12.78 [10.38, 15.32]; warned_semesters 1.59 [1.23, 1.96]; gpa_first 2.25 [2.14, 2.36]; load_dev 1.60 [1.54, 1.67]
- official (n 200): legal 200; grad_k 8.00 [8.00, 8.00]; cost 110.00 [110.00, 110.00]; summers 0.00 [0.00, 0.00]; exp_failed_credits 13.08 [10.65, 15.64]; warned_semesters 1.90 [1.50, 2.31]; gpa_first 2.23 [2.12, 2.34]; load_dev 1.60 [1.48, 1.72]
- record (n 200): legal 200; grad_k 7.62 [7.42, 7.82]; cost 104.90 [102.16, 107.49]; summers 1.21 [1.01, 1.40]; exp_failed_credits 9.33 [7.95, 10.71]; warned_semesters 1.60 [1.24, 1.97]; gpa_first 2.22 [2.11, 2.34]; load_dev 2.73 [2.53, 2.94]
- solver_minus_official: grad_k -0.78 [-0.87, -0.69]; cost -4.47 [-5.30, -3.53]; exp_failed_credits -0.30 [-0.40, -0.20]; failed_credits -0.57 [-0.88, -0.29]; gpa_first +0.02 [+0.01, +0.03]; load_dev +0.00 [-0.10, +0.11]; interest_match -0.29 [-0.32, -0.27]
- solver_minus_record: grad_k -0.40 [-0.59, -0.19]; cost +0.63 [-1.98, +3.57]; exp_failed_credits +3.45 [+1.95, +5.26]; failed_credits +3.08 [+1.56, +4.88]; gpa_first +0.03 [+0.01, +0.04]; interest_match -0.28 [-0.31, -0.25]
- first pass stopped by: {'proven': 200}; final statuses: {('OPTIMAL', 'proven'): 200}
- re-solve (step 3r): 0 flagged of 200, limit [], kept {}, (first-pass vector, re-solve vector): {}; re-solve statuses {}
- solver graduation semester: {6: 21, 7: 118, 8: 57, 9: 4}
- break-even workload+: difference at 0 -0.297; break-even 0.06801664026350486; 95% CI [0.044267553156299794, 0.10161873742262527]; bootstrap share without crossing 0.00
- break-even year+: difference at 0 -0.297; break-even 0.11420703968720786; 95% CI [0.07704194591681529, 0.16066489052658217]; bootstrap share without crossing 0.00
- break-even year-: difference at 0 -0.297; break-even None; 95% CI [None, None]; bootstrap share without crossing 1.00

### Condition C (load mapping preferred)
- solver (n 200): legal 200; grad_k 7.53 [7.45, 7.61]; cost 103.87 [103.03, 104.72]; summers 0.00 [0.00, 0.00]; exp_failed_credits 12.84 [10.45, 15.33]; warned_semesters 1.72 [1.33, 2.10]; gpa_first 2.24 [2.13, 2.35]; load_dev 1.61 [1.55, 1.67]
- official (n 200): legal 200; grad_k 8.00 [8.00, 8.00]; cost 110.00 [110.00, 110.00]; summers 0.00 [0.00, 0.00]; exp_failed_credits 13.08 [10.65, 15.64]; warned_semesters 1.90 [1.50, 2.31]; gpa_first 2.23 [2.12, 2.34]; load_dev 1.60 [1.48, 1.72]
- record (n 200): legal 200; grad_k 8.01 [7.79, 8.21]; cost 104.15 [101.39, 106.63]; summers 0.00 [0.00, 0.00]; exp_failed_credits 9.36 [7.95, 10.80]; warned_semesters 1.74 [1.34, 2.14]; gpa_first 2.23 [2.12, 2.34]; load_dev 2.83 [2.62, 3.06]
- solver_minus_official: grad_k -0.47 [-0.56, -0.40]; cost -6.13 [-6.97, -5.28]; exp_failed_credits -0.24 [-0.33, -0.15]; failed_credits -0.20 [-0.52, +0.11]; gpa_first +0.01 [+0.00, +0.02]; load_dev +0.01 [-0.10, +0.12]; interest_match -0.29 [-0.32, -0.26]
- solver_minus_record: grad_k -0.48 [-0.69, -0.27]; cost -0.28 [-2.78, +2.55]; exp_failed_credits +3.48 [+1.99, +5.28]; failed_credits +3.46 [+1.97, +5.30]; gpa_first +0.01 [+0.00, +0.03]; interest_match -0.28 [-0.31, -0.25]
- first pass stopped by: {'proven': 200}; final statuses: {('OPTIMAL', 'proven'): 200}
- re-solve (step 3r): 0 flagged of 200, limit [], kept {}, (first-pass vector, re-solve vector): {}; re-solve statuses {}
- solver graduation semester: {7: 105, 8: 85, 9: 10}
- break-even workload+: difference at 0 -0.242; break-even 0.05318869145509359; 95% CI [0.032376440007597825, 0.07985855957312647]; bootstrap share without crossing 0.00
- break-even year+: difference at 0 -0.242; break-even 0.17063323878209133; 95% CI [0.10231985046452953, 0.2598082793202154]; bootstrap share without crossing 0.00
- break-even year-: difference at 0 -0.242; break-even None; 95% CI [None, None]; bootstrap share without crossing 1.00
