# Attrition rules: academic warning, forced suspension, forced withdrawal

The rules that decide whether a student is warned, suspended or withdrawn, for regular
(full-time) undergraduate students at HCMUT. **This file and `instances/hcmut/policy/regulation.json`
are the ground truth for modelling failed, warned, suspended and withdrawn students** (the
synthetic pipeline reads the numbers from `regulation.json` through `synthetic/regulations.py`).
Checked against the source texts on 2026-12-02.

Sources (PDFs one folder above the repository):

- **[QD285]** "Quy định về học vụ và đào tạo – Phiên bản hợp nhất", 285/ĐHBK-ĐT, 28/7/2022. Scanned;
  page images read. Its Điều 37 is Điều 14 of the base regulation 2933/QĐ-ĐHBK ("HVu_ĐH").
- **[QD1260]** "1260 QĐ điều chỉnh HVu Đại học 2933" (2026), amends 2933/QĐ-ĐHBK. Text PDF.
  Where it rewrites an article, the newer text wins.

Where the rules live today: `regulation.json` (numbers and sources), `synthetic/regulations.py` and
`synthetic/simulate.py` (the only code that applies them), `evaluation/plan_quality/evaluate.py` (counts the
warnings a plan's first-attempt grades would trigger). The planner and the solvers (old ASP,
optimized ASP, CP-SAT) treat school underload/overload as soft and issue `low_credits` /
`high_credits` warnings. The generator likewise emits a load warning instead of suspending solely
for underload; GPA/failure-based academic standing is unchanged.

## 1. Academic warning (cảnh báo học vụ), QD285 Điều 37.1, p.24

At the end of **each main semester**, a student is warned if **any** of:

| Condition | `regulation.json` |
|---|---|
| Failed credits of the semester > 50% of the credits registered in it | `warning.failed_share_above` = 0.5 |
| Outstanding failed credits since enrollment > 24 | `warning.outstanding_failed_credits_above` = 24 |
| Semester GPA < 0.8 in the first semester, < 1.0 later | `warning.term_gpa_below` |
| Cumulative GPA < 1.2 / 1.4 / 1.6 for year level 1 / 2 / 3, < 1.8 later | `warning.cumulative_gpa_below_by_year` |

The year level comes from accumulated credits (QD285 Điều 24, p.17): year N when
33(N−1) ≤ credits < 33N (`credits_per_year` = 33, the "Kế hoạch" column; the language and
GDQP/GDTC conditions of Điều 24 are not modelled).

No summer term issues a warning (the text says "cuối mỗi học kỳ chính").

## 2. Forced suspension (buộc tạm dừng học), QD285 Điều 37.2, p.24

A student is suspended for **one main semester** if:

- disciplined to the level of suspension (not modelled); or
- **the credits registered in a main semester are below the minimum**. The minimum is **11
  credits** for regular students (QD1260 Điều 1.2b, new text of 5.3, p.3; `min_main_load` = 11).
  The only exception in the text: a registration cancelled for force-majeure reasons is
  considered case by case.

After the suspension the student must apply to be readmitted.

**Regulation vs planner treatment.** The regulation gives no *academic-warning* trigger for
registering under 11 credits: it treats underload as a forced-suspension condition. The planner
still issues a load warning because the student can report reasons in that review, and the current
synthetic model emits `load_warning = "below_minimum"` without setting `suspended_next`. There is
no regulatory final-semester exception. Consequences for modelling:

- The suspension costs a main semester, which counts toward the maximum duration (section 4).
- Suspensions have their own counter: more than 2 consecutive suspended main semesters is a
  withdrawal (section 3). A light semester does not add to the warning streak.

**Team decision, not in the text:** a degree-completing final semester may be under 11 credits
without `low_credits` (team, 28/11/2026). This is separate from the general soft-load policy: it
suppresses only the final-term warning. Other underloaded terms receive a load warning rather
than automatic suspension.

## 3. Forced withdrawal (buộc thôi học), QD1260 Điều 1.7 (new text of 14.3), p.5

A student is withdrawn if any of:

| Condition | `regulation.json` | Modelled |
|---|---|---|
| Disciplined to the level of withdrawal | – | no |
| **Warned in more than 2 consecutive main semesters** (the 3rd warning in a row) | `withdraw_after_consecutive.warnings` = 2 | yes |
| **Suspended for more than 2 consecutive main semesters** | `withdraw_after_consecutive.suspensions` = 2 | yes |
| Temporary leave beyond the allowed time (at most 4 terms, QD285 Điều 32.1) | – | no (no voluntary leave) |
| **Past the maximum duration**, extensions included | `max_main_terms` = 12 | yes |
| **No course registered in a main semester** | `_sources.no_registration` | yes |

The rector may defer a withdrawal for a valid reason, except for discipline and the maximum
duration (not modelled). A withdrawn regular student may be readmitted to the part-time or
distance program (outside the model).

QD1260 replaced QD285's list: QD285 37.3 also withdrew a student who missed every exam of a main
semester ("bỏ học"); QD1260 drops it and adds "no registration in a main semester".

## 4. Maximum duration, QD1260 Điều 1.1, p.2

12 main semesters for a regular 4-year program (`max_main_terms`). Suspended semesters count.
A student exempted from courses by earlier study gets a shorter duration:
semesters removed = ⌊standard semesters × exempted credits / program credits⌋
(p.3; for 8 credits of a 128-credit, 8-semester program: ⌊0.5⌋ = 0).

## 5. Interpretations the text leaves open (model choices)

| Question | Choice in `synthetic/` |
|---|---|
| Does a suspended semester break the warning streak? (no grades, so no warning) | No: the streak is kept across a suspension |
| Does a studied semester reset the suspension streak? | Yes |
| "Outstanding failed credits" | Credits of courses whose latest attempt failed and that were never passed; a failed free elective is not owed (another one is taken) |
| GPA with retakes | The best attempt counts; a failed attempt counts 0 until passed (the retake rules of Điều 22 are not modelled) |
| Exempted (transferred) credits | Count as accumulated credits (year level), not in the GPA |

## 6. Related rules found while checking (not attrition)

- **Internship placement and credit load** (QD1260 Điều 1.2c, new text of 5.5, pp.3–4): the
  internship opens on the summer schedule. For this planner, however, CO3335 is also a **normal
  course** for registration, credit load and fee accounting in the main semester in which the
  student registers it (reviewer-confirmed 2026-12-08). The following summer of practical work is
  recorded as `internship` in synthetic records, not opened for another registration. Every
  engine applies the same offered-term and summer opt-in rules to a course genuinely registered
  in summer; no special bypass can put it into a closed summer.
- **Thesis threshold 82.5%** (same article): QD1260 lowers the thesis requirement to 82.5% of
  program credits (song ngành 86%). `regulation.json` now uses 82.5, so the 128-credit KHMT
  threshold is 106 credits. All solvers, validator, prompts and tests were updated accordingly.
- **GPA ≥ 2.0 to register any graduation course** (same article, from semester 1 of 2025–2026):
  not modelled.
