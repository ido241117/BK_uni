# Instance facts quoted in docs/latex/main.tex

Written by `python -m profiling.facts` from the instance files. Do not edit by hand.

## Curriculum CS-2023-KHMT

- Schema version 3; courses 96, relations 32, groups 6, majors 5.
- Courses in some group: 94; with 0 credits (not modules): MI1003, PE1003, PE1005; modules: 91; courses in no group: ENG_GC, SA4001.
- Compulsory group G1: 37 courses, 99 credits. The report's split covers G1 without its 0-credit courses: True.
- Split credits: a_1 30 (9 courses), a_2 13 (6 courses), a_3 6 (2 courses), a_4 8 (4 courses), a_5 24 (7 courses), b_{3,1} 10 (3 courses), d 8 (3 courses).
- Elective groups: b_{3,2} (G2) 5 courses, min credits 1, min courses 1, surplus transferable False, credits per course [1]; b_{3,3} (G3) 3 courses, min credits 1, min courses 1, surplus transferable False, credits per course [1]; b_{3,4} (G4) 44 courses, min credits 15, min courses 5, surplus transferable True, credits per course [3]; b_{3,5} (G5) 5 courses, min credits 3, min courses 1, surplus transferable False, credits per course [3]; c (G6) 44 courses, min credits 9, min courses None, surplus transferable True, credits per course [3].
- Sum of the lower bounds (compulsory credits plus elective minimums): 128.
- Elective (course, group) pairs, the variables y: 101.
- Majors: DSE (CNDL) 13 courses, min credits 15, all in b_{3,4}: True; ASE (CNPM) 9 courses, min credits 15, all in b_{3,4}: True; CYB (MMANM) 8 courses, min credits 15, all in b_{3,4}: True; AI (TTNT) 16 courses, min credits 15, all in b_{3,4}: True; IPCV (XLA) 8 courses, min credits 15, all in b_{3,4}: True.
  - DSE: CO3021 CO3023 CO3027 CO3029 CO3033 CO3115 CO3129 CO3137 CO3139 CO4031 CO4033 CO4035 CO4039
  - ASE: CO3011 CO3013 CO3015 CO3017 CO3041 CO3065 CO3089 CO3115 CO3131
  - CYB: CO3047 CO3049 CO3051 CO3069 CO3083 CO3089 CO3151 CO3153
  - AI: CO3029 CO3035 CO3037 CO3041 CO3043 CO3045 CO3049 CO3051 CO3061 CO3085 CO3089 CO3117 CO3133 CO3135 CO3137 CO4025
  - IPCV: CO3043 CO3045 CO3049 CO3051 CO3057 CO3059 CO3089 CO3117
  - b_{3,2}: CO3101 CO3103 CO3105 CO3119 CO3127
  - b_{3,3}: CO3107 CO3109 CO3111
  - b_{3,5}: IM1013 IM1023 IM1025 IM1027 IM3001
  - b_{3,4}: CO3011 ... CO4039
- Relations by type: corequisite 1, prerequisite 11, prior 2, recommended 18.
- Modules with a relation of each type: prerequisite 9 (CO2001, CO3005, CO3015, CO3041, CO3135, CO4337, LA1005, LA1007, LA1009); corequisite 1 (CO4029); prior 1 (CO3031).
- Prerequisite clauses: CO2001 <- CO1005, CO3005 <- CO1027, CO3015 <- CO1027, CO3041 <- CO3001, CO3135 <- CO1027, CO3135 <- CO2003, CO4337 <- CO3335, CO4337 <- CO4029, LA1005 <- LA1003, LA1007 <- LA1005, LA1009 <- LA1007.
- Corequisite: CO4029 with CO3335; prior: CO3031 after CO2003, PE1005 after PE1003.
- Recommended relations (course after course): CO1007 -> CO2003, CO1027 -> CO2003, CO1005 -> CO2007, CO1007 -> CO2011, CO1027 -> CO3001, CO3001 -> CO3015, CO2013 -> CO3021, CO2013 -> CO3033, CO3061 -> CO3133, CO2017 -> CO3137, CO2013 -> CO4031, CO2013 -> CO4035, MT1003 -> MT1005, MT1007 -> MT2013, SP1031 -> SP1033, SP1033 -> SP1035, SP1039 -> SP1037, SP1035 -> SP1039.
- Required courses of semester 1 (typical year 1, part 1): CO1005 (3), CO1023 (3), LA1003 (2), MT1003 (4), PE1003 (0), PH1003 (4); credits 16.
- Graduation courses (milestones), with their typical main semester (2 * (year - 1) + part): CO3335 internship 6, CO4337 thesis 8, CO4029 specialized_project 7.
- Matrix size: 91 modules x 18 terms = 1638 variables x.

## Policy

- Regulation: general synthetic academic standing uses M = 33 credits per study year; 12 main semesters at most (with one summer per year: 18 terms); main load 11 to 25; summer at most 12; graduation course milestones {'internship': 65, 'specialized_project': 70, 'thesis': 82.5} % of the degree credits.
- Registration course-level gate: level_min_year {'1': 1, '2': 2, '3': 3}; year_credit_thresholds [28, 56, 84] (M = 28), so 28/56/84 accumulated credits before a term start study years 2/3/4. This registration M is distinct from the general standing M.
- Warning: failed share above 0.5, outstanding failed credits above 24, term GPA below {'first': 0.8, 'later': 1.0}, cumulative GPA below {'1': 1.2, '2': 1.4, '3': 1.6, 'later': 1.8}; withdrawal after more than {'warnings': 2, 'suspensions': 2} consecutive warnings or suspensions.
- Tuition, regular semesters: 0-6 credits: discount 0.45 of 13.75; 7-9 credits: discount 0.3 of 13.75; 10-12 credits: discount 0.15 of 13.75; 13-18 credits: discount 0.0 of 13.75; 19- credits: 13.75 + 0.805 per credit over 18; summer: 1.23 per credit (unit: million VND).
- Grade bands: A+ 9.5-10.0 -> 4.00, A 8.5-9.49 -> 4.00, B+ 8.0-8.49 -> 3.50, B 7.0-7.99 -> 3.00, C+ 6.5-6.99 -> 2.50, C 5.5-6.49 -> 2.00, D+ 5.0-5.49 -> 1.50, D 4.0-4.99 -> 1.00, F 0.0-3.99 -> 0.00; graduation GPA 2.50; rounding half_up to 2 decimals.

## Other files

- Oracle students (hand-computed GPAs): 7.
