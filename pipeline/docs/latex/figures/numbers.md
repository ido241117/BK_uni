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
- exp_failed_credits, solver - official: -0.360 [-0.456, -0.266], n 200
- exp_failed_credits, solver - baseline: -0.360 [-0.456, -0.266], n 200
- exp_failed_credits, solver - agent record: +3.390 [+1.900, +5.217], n 200
- cost, solver - official: -7.265 [-8.212, -6.304], n 200
- cost, solver - baseline: -7.080 [-7.932, -6.200], n 200
- cost, solver - agent record: -2.167 [-4.789, +0.755], n 200
- gpa_first, solver - official: +0.018 [+0.009, +0.027], n 200
- gpa_first, solver - baseline: +0.018 [+0.009, +0.028], n 200
- gpa_first, solver - agent record: +0.025 [+0.013, +0.037], n 200

## Break-even scans (solver minus official expected failed credits)

- workload+: difference at 0 -0.360; break-even 0.005834749958792778; 95% CI [0.004393817641735292, 0.007164689197481747]; bootstrap share without crossing 0.00; bound 1.4285714285714286
- year+: difference at 0 -0.360; break-even 0.03780189624387851; 95% CI [0.028436748180167344, 0.04725895091236381]; bootstrap share without crossing 0.00; bound 3.3333333333333335
- year-: difference at 0 -0.360; break-even None; 95% CI [None, None]; bootstrap share without crossing 1.00; bound -3.3333333333333335

## Realism

- synthetic first attempts 8038, mean 6.56; real 115, mean 8.33
- credits per main semester (k: real; synthetic median [p10, p90]): 1: [14, 14, 14, 14, 16] 16 [14, 16]; 2: [15, 18, 18, 19, 18] 17 [14, 19]; 3: [18, 18, 17, 17, 18] 17 [14, 19]; 4: [17, 17, 18, 15, 17] 16 [14, 18]; 5: [16, 16, 16, 16, 17] 16 [13, 19]; 6: [18, 18, 18, 15, 22] 17 [14, 19]; 7: [13, 19, 13, 16, 14] 16 [9, 18]; 8: [10, 10, 16, 10] 13.5 [3, 17]

## Solver plan loads (condition A)

- main terms 1003: median 24, min 10, max 25, share >= 22 credits 0.781
- summers with courses 202: credits 9 to 12
- summers per plan: {0: 99, 2: 101}; (summer opt-in, plan uses a summer): {('True', True): 101, ('False', False): 99}
- statuses: {('SAT_NOT_PROVEN_OPTIMAL', 'time_limit'): 200}
- plans with a term above 25 credits (S11 > 0): 0
- re-solve (step 3r): 6 flagged of 200, limit [240.0], kept {'resolve': 6}, (first-pass vector, re-solve vector): {((1, 8, 0), (0, 8, 0)): 6}; re-solve statuses {'FEASIBLE': 6}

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

## Conditions A, B and C

### Condition A (load mapping none)
- solver (n 200): legal 200; grad_k 5.01 [4.92, 5.11]; cost 102.74 [101.79, 103.70]; summers 1.01 [0.87, 1.15]; exp_failed_credits 12.72 [10.33, 15.23]; warned_semesters 1.06 [0.82, 1.30]; gpa_first 2.25 [2.14, 2.36]; load_dev 6.83 [6.63, 7.05]
- official (n 200): legal 200; grad_k 8.00 [8.00, 8.00]; cost 110.00 [110.00, 110.00]; summers 0.00 [0.00, 0.00]; exp_failed_credits 13.08 [10.65, 15.64]; warned_semesters 1.90 [1.50, 2.31]; gpa_first 2.23 [2.12, 2.34]; load_dev 1.60 [1.48, 1.72]
- record (n 200): legal 200; grad_k 7.62 [7.42, 7.82]; cost 104.90 [102.16, 107.49]; summers 1.21 [1.01, 1.40]; exp_failed_credits 9.33 [7.95, 10.71]; warned_semesters 1.60 [1.24, 1.97]; gpa_first 2.22 [2.11, 2.34]; load_dev 2.73 [2.53, 2.94]
- solver_minus_official: grad_k -2.98 [-3.08, -2.89]; cost -7.26 [-8.21, -6.30]; exp_failed_credits -0.36 [-0.46, -0.27]; failed_credits -0.26 [-0.58, +0.06]; gpa_first +0.02 [+0.01, +0.03]; load_dev +5.23 [+4.95, +5.50]; interest_match -0.32 [-0.34, -0.29]
- solver_minus_record: grad_k -2.60 [-2.80, -2.40]; cost -2.17 [-4.79, +0.76]; exp_failed_credits +3.39 [+1.90, +5.22]; failed_credits +3.40 [+1.92, +5.19]; gpa_first +0.03 [+0.01, +0.04]; load_dev +4.10 [+3.80, +4.41]; interest_match -0.30 [-0.33, -0.27]
- first pass stopped by: {'time_limit': 200}; final statuses: {('SAT_NOT_PROVEN_OPTIMAL', 'time_limit'): 200}
- re-solve (step 3r): 6 flagged of 200, limit [240.0], kept {'resolve': 6}, (first-pass vector, re-solve vector): {((1, 8, 0), (0, 8, 0)): 6}; re-solve statuses {'FEASIBLE': 6}
- solver graduation semester: {4: 46, 5: 105, 6: 49}
- break-even workload+: difference at 0 -0.360; break-even 0.005834749958792778; 95% CI [0.004393817641735292, 0.007164689197481747]; bootstrap share without crossing 0.00
- break-even year+: difference at 0 -0.360; break-even 0.03780189624387851; 95% CI [0.028436748180167344, 0.04725895091236381]; bootstrap share without crossing 0.00
- break-even year-: difference at 0 -0.360; break-even None; 95% CI [None, None]; bootstrap share without crossing 1.00

### Condition B (load mapping preferred)
- solver (n 200): legal 200; grad_k 7.22 [7.13, 7.31]; cost 105.84 [104.98, 106.79]; summers 1.31 [1.12, 1.51]; exp_failed_credits 12.72 [10.35, 15.22]; warned_semesters 1.72 [1.35, 2.10]; gpa_first 2.25 [2.14, 2.36]; load_dev 1.63 [1.56, 1.69]
- official (n 200): legal 200; grad_k 8.00 [8.00, 8.00]; cost 110.00 [110.00, 110.00]; summers 0.00 [0.00, 0.00]; exp_failed_credits 13.08 [10.65, 15.64]; warned_semesters 1.90 [1.50, 2.31]; gpa_first 2.23 [2.12, 2.34]; load_dev 1.60 [1.48, 1.72]
- record (n 200): legal 200; grad_k 7.62 [7.42, 7.82]; cost 104.90 [102.16, 107.49]; summers 1.21 [1.01, 1.40]; exp_failed_credits 9.33 [7.95, 10.71]; warned_semesters 1.60 [1.24, 1.97]; gpa_first 2.22 [2.11, 2.34]; load_dev 2.73 [2.53, 2.94]
- solver_minus_official: grad_k -0.78 [-0.87, -0.69]; cost -4.16 [-5.02, -3.21]; exp_failed_credits -0.36 [-0.47, -0.25]; failed_credits -0.55 [-0.90, -0.23]; gpa_first +0.02 [+0.01, +0.03]; load_dev +0.03 [-0.08, +0.14]; interest_match -0.31 [-0.34, -0.29]
- solver_minus_record: grad_k -0.40 [-0.59, -0.19]; cost +0.94 [-1.70, +3.84]; exp_failed_credits +3.39 [+1.88, +5.17]; failed_credits +3.10 [+1.58, +4.85]; gpa_first +0.03 [+0.02, +0.04]; interest_match -0.30 [-0.33, -0.28]
- first pass stopped by: {'proven': 194, 'time_limit': 6}; final statuses: {('OPTIMAL', 'proven'): 200}
- re-solve (step 3r): 6 flagged of 200, limit [240.0], kept {'resolve': 6}, (first-pass vector, re-solve vector): {((0, 11, 6), (0, 11, 0)): 2, ((0, 11, 9), (0, 11, 0)): 3, ((0, 10, 6), (0, 10, 0)): 1}; re-solve statuses {'OPTIMAL': 6}
- solver graduation semester: {6: 21, 7: 118, 8: 57, 9: 4}
- break-even workload+: difference at 0 -0.362; break-even 0.08271891947408831; 95% CI [0.05322993149525869, 0.12464271926088044]; bootstrap share without crossing 0.00
- break-even year+: difference at 0 -0.362; break-even 0.13068441536921152; 95% CI [0.09101235148073596, 0.17945738601242633]; bootstrap share without crossing 0.00
- break-even year-: difference at 0 -0.362; break-even None; 95% CI [None, None]; bootstrap share without crossing 1.00

### Condition C (load mapping preferred)
- solver (n 200): legal 200; grad_k 7.53 [7.45, 7.61]; cost 103.98 [103.15, 104.88]; summers 0.00 [0.00, 0.00]; exp_failed_credits 12.69 [10.32, 15.19]; warned_semesters 1.77 [1.40, 2.17]; gpa_first 2.25 [2.14, 2.36]; load_dev 1.57 [1.50, 1.63]
- official (n 200): legal 200; grad_k 8.00 [8.00, 8.00]; cost 110.00 [110.00, 110.00]; summers 0.00 [0.00, 0.00]; exp_failed_credits 13.08 [10.65, 15.64]; warned_semesters 1.90 [1.50, 2.31]; gpa_first 2.23 [2.12, 2.34]; load_dev 1.60 [1.48, 1.72]
- record (n 200): legal 200; grad_k 8.01 [7.79, 8.21]; cost 104.15 [101.39, 106.63]; summers 0.00 [0.00, 0.00]; exp_failed_credits 9.36 [7.95, 10.80]; warned_semesters 1.74 [1.34, 2.14]; gpa_first 2.23 [2.12, 2.34]; load_dev 2.83 [2.62, 3.06]
- solver_minus_official: grad_k -0.47 [-0.56, -0.40]; cost -6.02 [-6.85, -5.12]; exp_failed_credits -0.39 [-0.50, -0.28]; failed_credits -0.44 [-0.81, -0.07]; gpa_first +0.02 [+0.01, +0.03]; load_dev -0.03 [-0.15, +0.08]; interest_match -0.33 [-0.35, -0.30]
- solver_minus_record: grad_k -0.48 [-0.69, -0.27]; cost -0.17 [-2.70, +2.69]; exp_failed_credits +3.33 [+1.86, +5.12]; failed_credits +3.22 [+1.69, +5.01]; gpa_first +0.03 [+0.02, +0.04]; interest_match -0.32 [-0.34, -0.29]
- first pass stopped by: {'proven': 193, 'time_limit': 7}; final statuses: {('OPTIMAL', 'proven'): 200}
- re-solve (step 3r): 7 flagged of 200, limit [240.0], kept {'resolve': 7}, (first-pass vector, re-solve vector): {((0, 11, 9), (0, 11, 0)): 7}; re-solve statuses {'OPTIMAL': 7}
- solver graduation semester: {7: 105, 8: 85, 9: 10}
- break-even workload+: difference at 0 -0.391; break-even 0.09279281659978121; 95% CI [0.06330961655539318, 0.13507936487960392]; bootstrap share without crossing 0.00
- break-even year+: difference at 0 -0.391; break-even 0.26395551171142145; 95% CI [0.17998094023929773, 0.3870309035659784]; bootstrap share without crossing 0.00
- break-even year-: difference at 0 -0.391; break-even None; 95% CI [None, None]; bootstrap share without crossing 1.00
