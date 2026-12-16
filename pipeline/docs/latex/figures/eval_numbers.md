# Numbers of eval_figures.py (generated, do not edit)

## Constraint cases by constraint family (`constraint_cases/results/report.md`)

family, cases, check, solve, rows, brute-force rows, passed rows
assumed_fail, 9, 3, 6, 15, 12, 15
condition, 5, 5, 0, 5, 0, 5
corequisite, 3, 2, 1, 3, 1, 3
degree, 12, 6, 6, 15, 9, 15
elective, 5, 0, 5, 9, 9, 9
free-elective, 29, 19, 10, 32, 13, 32
frozen-term, 3, 2, 1, 4, 2, 4
interaction, 6, 0, 6, 15, 15, 15
level, 3, 2, 1, 4, 2, 4
load, 9, 5, 4, 11, 6, 11
locked, 3, 2, 1, 4, 2, 4
milestone, 5, 4, 1, 6, 2, 6
offering, 9, 5, 4, 13, 8, 13
pins, 2, 0, 2, 5, 5, 5
prerequisite, 4, 2, 2, 6, 4, 6
request, 10, 4, 6, 14, 10, 14
retake, 10, 2, 8, 18, 16, 18
specialization, 3, 2, 1, 4, 2, 4
summer, 6, 3, 3, 8, 5, 8
all, 136, 68, 68, 191, 123, 191
families: 19

## Mutation check (`constraint_cases/results/mutation.md`)

mutants: 23; caught (at least one row fails): 23; rows failed min 1, max 20
no-prerequisite (core rule): 16
no-offering (core rule): 20
capbound-le (bound O6): 3
capbound-before (bound O6): 1
retake-credited (retake): 1
retake-not-forced (retake): 11
attempt-from-0 (retake): 14
lb-too-high (retake): 3
sym-credits (elective class): 4
sym-terms (elective class): 2
sym-lock (elective class): 1
sym-prerequisite (elective class): 1
surplus-accumulated (surplus): 1
surplus-unrequested (surplus): 3
redundant-counted (surplus): 3
slot-overshoots (surplus): 1
new-before-requested (surplus): 1
closed-summer-open (request rule): 7
frozen-ignored (request rule): 2
frozen-drops-locks (request rule): 1
failure-without-load (request rule): 5
retake-in-failed-term (request rule): 3
failure-not-an-attempt (request rule): 4

## Benchmark instances (`evaluation/frozen/instance_set.json`)

total: 127
A (unmodified cut states): 47; progress early/middle/late: 17/15/15; open failed courses 0/1/2+: 16/16/15; k 1..7: 7, 10, 5, 10, 7, 6, 2
B (requests): 30; requests 0/1--2/3+: 10/10/10; ban 9, pin 9, deadline 7, cap 7, retake 5, closed summer 4, skipped semester 3, assumed failure 3, frozen term 3; k 1..7: 5, 6, 2, 4, 0, 8, 5
C (infeasible): 20; deadline before minimum 4, load cap too low 4, course not offered 4, pin before prerequisite 4, two causes 4; k 1..7: 3, 4, 2, 8, 2, 1, 0
D (controlled variants): 20; D1 4, D2 4, D4 4, D5 4, D6 4; 4 students; k 1..7: 5, 0, 0, 10, 0, 0, 5
F (check drafts): 10; edits 1/2/3: 5/3/2; retake passed 5, before prerequisite 3, exceed cap 3, drop compulsory 3, after graduation 3; k 1..7: 2, 4, 1, 2, 1, 0, 0
A grid (rows early/middle/late, columns 0/1/2+): 6 6 5; 5 5 5; 5 5 5
