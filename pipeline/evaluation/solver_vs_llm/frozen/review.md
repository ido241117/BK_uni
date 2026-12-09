# Test set: plausibility review (Part B step B10)

Check each record against the documentation: could a real HCMUT CS K2023 student have this record and these settings? Fix the generator, not the record, then rebuild.

| Case | Split | Tier | k | Factors | Passed (n) | Failed | Deadline | Max credits | Plausible? | Note |
|---|---|---|---|---|---|---|---|---|---|---|
| s009-k5 | test | low | 5 | fails=0, horizon=exact, interests=none, load=light, progress=late, transfer=english | 27 | - | 271 | 14 | | |
| s069-k7 | test | low | 7 | fails=1, horizon=exact, interests=stated, load=preferred, progress=late, transfer=none | 32 | CO4029 | 271 | 17 | | |
| s000-k7 | test | low | 7 | fails=2+, horizon=plus1, interests=stated, load=light, progress=late, transfer=english | 38 | CO3043|CO3051|CO4337 | 271 | 14 | | |
| s090-k5 | test | low | 5 | fails=0, horizon=plus1, interests=stated, load=preferred, progress=late, transfer=none | 31 | - | 262 | 19 | | |
| s119-k3 | test | medium | 3 | fails=0, horizon=plus1, interests=none, load=preferred, progress=middle, transfer=none | 16 | - | 262 | 17 | | |
| s102-k3 | test | medium | 3 | fails=1, horizon=exact, interests=stated, load=heavy, progress=middle, transfer=english | 19 | SP1007 | 252 | 25 | | |
| s082-k5 | test | medium | 5 | fails=2+, horizon=none, interests=stated, load=light, progress=late, transfer=none | 22 | CO2039|CO3001|CO3109 | - | 14 | | |
| s169-k4 | test | medium | 4 | fails=1, horizon=none, interests=none, load=light, progress=middle, transfer=english | 17 | SP1007 | - | 14 | | |
| s151-k1 | test | high | 1 | fails=0, horizon=plus1, interests=stated, load=heavy, progress=early, transfer=english | 8 | - | 252 | 25 | | |
| s122-k2 | test | high | 2 | fails=2+, horizon=plus1, interests=none, load=heavy, progress=early, transfer=none | 8 | CO1007|LA1005|PH1007 | 261 | 25 | | |
| s129-k1 | test | high | 1 | fails=1, horizon=none, interests=stated, load=light, progress=early, transfer=none | 4 | MT1003 | - | 14 | | |
| s182-k3 | test | high | 3 | fails=2+, horizon=none, interests=none, load=heavy, progress=middle, transfer=english | 12 | CH1003|MT1005|SP1031 | - | 25 | | |
| s118-k4-deadline_before_minimum | infeasible | medium | 4 | mutation=deadline_before_minimum | 24 | LA1007 | 251 | 25 | | |
| s110-k6-load_cap_too_low | infeasible | medium | 6 | mutation=load_cap_too_low | 25 | CO2039 | 271 | 13 | | |
| s081-k3-course_not_offered | infeasible | high | 3 | mutation=course_not_offered | 11 | CO1027|LA1005|MT1005|PH1007 | 253 | 25 | | |
| s170-k6-deadline_before_minimum | infeasible | low | 6 | mutation=deadline_before_minimum | 26 | SP1035 | 261 | 25 | | |
| s054-k1-load_cap_too_low | infeasible | high | 1 | mutation=load_cap_too_low | 5 | CO1005|CO1023|MT1003 | 272 | 6 | | |
| s038-k6-course_not_offered | infeasible | low | 6 | mutation=course_not_offered | 33 | - | 271 | 14 | | |
| s167-k4-deadline_before_minimum | infeasible | low | 4 | mutation=deadline_before_minimum | 27 | - | 253 | 21 | | |
| s115-k2-load_cap_too_low | infeasible | medium | 2 | mutation=load_cap_too_low | 14 | - | 253 | 6 | | |
| s027-k5-course_not_offered | infeasible | low | 5 | mutation=course_not_offered | 37 | - | 253 | 18 | | |
| s104-k5-deadline_before_minimum | infeasible | low | 5 | mutation=deadline_before_minimum | 34 | - | 252 | 25 | | |
