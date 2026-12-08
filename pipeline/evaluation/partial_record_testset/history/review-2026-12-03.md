# Test set: plausibility review (Part B step B10)

Check each record against the documentation: could a real HCMUT CS K2023 student have this record and these settings? Fix the generator, not the record, then rebuild.

| Case | Split | Tier | k | Factors | Passed (n) | Failed | Deadline | Max credits | Plausible? | Note |
|---|---|---|---|---|---|---|---|---|---|---|
| s009-k7 | test | low | 7 | fails=0, horizon=exact, interests=none, load=light, progress=late, transfer=english | 38 | - | 271 | 14 | | |
| s000-k7 | test | low | 7 | fails=2+, horizon=plus1, interests=stated, load=light, progress=late, transfer=english | 38 | CO3051|CO4337 | 271 | 14 | | |
| s089-k6 | test | low | 6 | fails=0, horizon=plus1, interests=stated, load=preferred, progress=late, transfer=none | 42 | - | 262 | 19 | | |
| s172-k7 | test | low | 7 | fails=1, horizon=plus1, interests=none, load=preferred, progress=late, transfer=none | 44 | CO3013 | 271 | 19 | | |
| s119-k4 | test | medium | 4 | fails=0, horizon=plus1, interests=none, load=preferred, progress=middle, transfer=none | 22 | - | 262 | 17 | | |
| s085-k4 | test | medium | 4 | fails=1, horizon=exact, interests=stated, load=heavy, progress=middle, transfer=english | 20 | CO2003 | 253 | 25 | | |
| s135-k5 | test | medium | 5 | fails=2+, horizon=none, interests=stated, load=light, progress=late, transfer=none | 22 | CO3093|LA1009|SP1035 | - | 14 | | |
| s066-k5 | test | medium | 5 | fails=2+, horizon=plus1, interests=none, load=heavy, progress=late, transfer=none | 20 | CO2001|LA1009 | 271 | 25 | | |
| s156-k2 | test | high | 2 | fails=1, horizon=plus1, interests=stated, load=light, progress=early, transfer=none | 10 | CO1027 | 262 | 14 | | |
| s140-k1 | test | high | 1 | fails=0, horizon=none, interests=stated, load=heavy, progress=early, transfer=none | 5 | - | - | 25 | | |
| s199-k2 | test | high | 2 | fails=2+, horizon=exact, interests=stated, load=light, progress=early, transfer=english | 11 | CO1007|MT1005|MT1007 | 261 | 14 | | |
| s084-k4 | test | high | 4 | fails=2+, horizon=none, interests=stated, load=light, progress=middle, transfer=none | 18 | CO2039|LA1007 | - | 14 | | |
| s193-k4-deadline_before_minimum | infeasible | medium | 4 | mutation=deadline_before_minimum | 24 | CO2039 | 252 | 19 | | |
| s117-k5-load_cap_too_low | infeasible | low | 5 | mutation=load_cap_too_low | 30 | SP1035 | 261 | 19 | | |
| s081-k3-course_not_offered | infeasible | high | 3 | mutation=course_not_offered | 10 | CO1027|CO2001|CO2017|LA1005|MT1005 | 253 | 25 | | |
| s056-k2-deadline_before_minimum | infeasible | high | 2 | mutation=deadline_before_minimum | 13 | - | 252 | 17 | | |
| s059-k5-load_cap_too_low | infeasible | low | 5 | mutation=load_cap_too_low | 29 | CO3005|CO3093 | 261 | 15 | | |
| s019-k3-course_not_offered | infeasible | medium | 3 | mutation=course_not_offered | 19 | CO2013 | 253 | 18 | | |
| s052-k6-deadline_before_minimum | infeasible | medium | 6 | mutation=deadline_before_minimum | 25 | MT2013|SP1039 | 263 | 14 | | |
| s004-k2-load_cap_too_low | infeasible | high | 2 | mutation=load_cap_too_low | 11 | - | 253 | 13 | | |
| s103-k7-course_not_offered | infeasible | low | 7 | mutation=course_not_offered | 44 | - | 262 | 25 | | |
| s171-k5-deadline_before_minimum | infeasible | medium | 5 | mutation=deadline_before_minimum | 21 | CO2001|CO2011 | 261 | 25 | | |
