# Offering history in the HCMUT database

Written by `python -m profiling.offerings` from `offering-history.json` (pulled 2026-12-06 from the
backend). Do not edit by hand. Current use (docs/core/CONSTRAINTS.md, H8): infer
`offered_terms` from the latest two academic years, assume open without recent history,
then apply persistent human reviews, named-term overrides and optional `offering_soft`.

## Coverage

- Curricula 132; distinct course codes 1626; with an offering history 1188; without any 438 (assumed offered already).
- The history is per course: a course has the same history in every curriculum that lists it (checked at pull).
- Terms in the history: 201–261, 19 terms: 7 first, 6 second, 6 summer.

## Recorded offerings per course

| Terms offered | 1 | 2 | 3 | 4–5 | 6–9 | 10–14 | 15–18 | 19+ |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Courses | 59 | 34 | 113 | 141 | 341 | 359 | 125 | 16 |

Courses a threshold "at most N offerings, assumed offered" would cover:

| N | 1 | 2 | 3 | 4 | 5 | 6 |
| --- | --- | --- | --- | --- | --- | --- |
| All courses with history | 59 | 93 | 206 | 270 | 347 | 412 |
| CS-2023-KHMT | 4 | 4 | 10 | 13 | 14 | 19 |

## By term type

- Offered in how many of the 7 first terms (count: courses): 0: 37, 1: 235, 2: 179, 3: 136, 4: 106, 5: 222, 6: 125, 7: 148.
- Offered in how many of the 6 second terms (count: courses): 0: 49, 1: 259, 2: 173, 3: 164, 4: 137, 5: 245, 6: 161.
- Offered in how many of the 6 summer terms (count: courses): 0: 94, 1: 729, 2: 104, 3: 62, 4: 50, 5: 109, 6: 40.
- Term types a course ran in: first/second/summer 1077, first 45, first/second 26, second 23, second/summer 13, first/summer 3, summer 1.

## Courses offered per term

| Term | 201 | 202 | 203 | 211 | 212 | 213 | 221 | 222 | 223 | 231 | 232 | 233 | 241 | 242 | 243 | 251 | 252 | 253 | 261 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Courses | 287 | 260 | 82 | 368 | 539 | 241 | 579 | 618 | 243 | 661 | 681 | 226 | 1011 | 1035 | 1084 | 701 | 703 | 232 | 714 |

## The largest summer

- Summer 243 lists 1084 courses, the most of any summer. Courses whose only summer is it: 719 (only-summer counts per summer: 243: 719, 253: 10).
- Courses with any summer offering: 1094; without counting 243: 375. CS-2023-KHMT (96 courses, 5 without history): 87, without 243: 48.

## Offering input of CS-2023-KHMT (after the window rule)

Read from the curriculum file that `python -m instances.importers.hcmut.offerings` writes (window 2024-25 and 2025-26, then human reviews).

- Courses 96: offered in every term type 84; restricted 6 (CO3129: 2, CO3133: 2/3, CO3135: 2/3, CO3153: 2, CO3335: 1/2, SA4001: 1); no recent offering, assumed offered 6 (CO3131, CO3139, CO3151, ENG_GC, PE1003, PE1005).
- Never in summer by the team placement rule (`allowed_terms` = 1/2): 10 (CO3101, CO3103, CO3105, CO3107, CO3109, CO3111, CO3119, CO3127, CO4029, CO4337).

