# Planner rules: sources and treatment

This is the reference for why a planner rule exists. [CONSTRAINTS.md](CONSTRAINTS.md)
describes what each solver implements; this file separates that behavior from the rule's source.

The two questions are independent:

- **Source**: is this a school regulation, a planner strategy, or an assumption?
- **Planner treatment**: is it a hard constraint, a soft goal, a warning, or only a report?

A regulation does not have to be a hard constraint: a planner can implement its consequence as a warning. Likewise, a soft goal is not automatically a regulation just because it concerns load or
course order.

## Summary table

| Rule | Source | Planner treatment | Important distinction |
|---|---|---|---|
| Regular load limits | QĐ 1260 Đ1.2b → Đ5.3, p.3 (11–25); QĐ 285 Đ37.2, p.24 (underload suspension review), Đ16.1, p.13 (possible course cancellation) | Soft S11 deviations plus actual `low_credits`/`high_credits` warnings; student-imposed limits stay hard | S11 outranks earliest graduation, so the solver does not prefer an overloaded earlier plan |
| Preferred regular load of 15–18 credits | Planner strategy | Soft goal S8 | Models real students' preferred load; outside the band is not itself a regulation violation |
| Summer reference maximum of 12 credits | Team-selected planner reference; neither QĐ 285 nor QĐ 1260 specifies a summer credit maximum | Soft S11 overload plus `high_credits` warning | Not the same as the preferred summer load of 6–9 credits, which is soft goal S7 |
| Recommended course relation | School regulation, QĐ 285 Đ2.1, p.2 | Advisory through soft goal S6 | The relation's meaning is regulatory; S6's objective priority is planner strategy |
| Offering history | Assumption | Hard or soft through `offering_soft`; soft goal OH | Past offerings are evidence about availability, not a school rule; missing history assumes offered |
| Course retakes and grade selection | QĐ 285 Đ22, p.16 (passed-course improvement and highest official grade), with Đ20.1, p.15 for GPA | Failed and passed courses may be retaken under normal registration conditions; the highest completed result counts. Failed-only and request-only retake scheduling are planner strategy | The planner's restrictions on scheduling retakes and its pending-attempt convention must not be attributed to the school's completed-grade rule |
| Pending course assumed passed | School regulation, QĐ 285 Đ15.1, p.11; also useful for planning | Assumed passed unless the request states an assumed failure | Distinct from the planning/evaluation assumption that future planned courses will be passed |

## Agreed classification

### Regular load: school regulation, planner-selected treatment

QĐ 1260 Đ1.2b (new Đ5.3), p.3, effective 16 March 2026, makes **11–25** the ordinary full-time
regular-term limits. It supersedes QĐ 285's original 14–21 range and conditional exceptions.
QĐ 1260 does not establish a general target override. Its only provision above 25 is the distinct
audit-class mechanism, capped at 28 total credits.

For a nonzero registration below the applicable minimum, surviving QĐ 285 Đ37.2, p.24 requires
**forced suspension for one main semester**, subject to its force-majeure consideration. This is
not an academic warning. Đ16.1, p.13 separately permits post-registration cancellation of some
courses when the maximum is violated; it does not prescribe an overload academic warning.

H7, S11, `low_credits`, and `high_credits` in [CONSTRAINTS.md](CONSTRAINTS.md) describe current
implementation. Both school minimum and maximum are soft because students can report reasons in
the school's review. S11 outranks earliest graduation: the solver prefers a slower plan within
range over an overloaded earlier one, while still accepting necessary or explicitly requested
overload with a warning. Explicit student caps remain hard and credit targets never raise them.

### Preferred regular load of 15–18 credits: planner strategy

The preferred band (`preferred_load`, soft goal S8) models the course load that real students
prefer in practice. It is a planning choice intended to produce useful schedules, **not a school
regulation**.

Being outside 15–18 credits is therefore not, by itself, a regulatory violation. Changing the
band or its priority is a planner-strategy decision.

### Summer maximum of 12 credits: team-selected planner limit

Neither QĐ 285 nor QĐ 1260 specifies a summer credit minimum or maximum. The former summer
provisions and QĐ 1260 Đ1.2b's regular-term limits do not supply one. The planner nevertheless
uses **12 credits** as a team-selected soft reference maximum through `summer_max_load`: a larger
summer load may be returned with `high_credits` and S11 excess. This is separate from the preferred
summer load of 6–9 credits, soft goal S7.

### Recommended course relation: school regulation

The school regulation defines what a recommended relation means. The planner follows that
definition: the related course is recommended earlier, but this does not block registration in
the way that a prerequisite or corequisite does.

The relation's meaning therefore comes from the **school regulation**, documented as QĐ 285 Đ2.1,
p.2. Representing broken recommendations through soft goal S6 implements that advisory meaning.
By contrast, S6's position in the objective order—including the option of delaying graduation to
keep recommendations—is **planner strategy**.

### Offering history: assumption

Offering history is an assumption about future course availability based on recorded past terms.
It is neither a school regulation nor evidence that the school guarantees or forbids a future
offering.

Missing offering information also requires an assumption; the planner currently assumes the
course is offered. Whether historical availability is treated as hard or soft (`offering_soft`,
goal OH) is an implementation choice and does not change its classification as an assumption.

### Course retakes and grade selection: regulation plus planner strategy

QĐ 285 Đ22, p.16 permits a student with a passing course result to register again for grade
improvement and states that the highest result among completed attempts is the course's official
result. Đ3, p.3 covers failed-course repetition; Đ20.1, p.15 uses official course results in the
cumulative GPA. Eligibility therefore includes both failed and passed courses, subject to ordinary
registration conditions; the text does not promise availability every term or unlimited attempts.

Planning retakes only for failed courses, or planning an improvement retake of a passed course
only when the student explicitly requests it, is **planner strategy**. The latest-pending fallback
when no attempt has passed is also a planner convention, not part of the completed-grade rule.
The `retakes` request, HI, and RT in [CONSTRAINTS.md](CONSTRAINTS.md) describe the implementation.

### Pending courses assumed passed: regulation and useful planning behavior

An in-progress (pending) course is assumed passed when registering for the next term. This comes
from the **school regulation**, QĐ 285 Đ15.1, p.11, and also suits the planner: a student can plan
future terms before current grades are available.

The request can state an assumed failure instead. This case must not be described as merely a
convenient solver assumption. It is distinct from assuming that every *future planned* course
will be passed, which is a planning/evaluation assumption rather than this registration rule.

## Documenting another rule

When adding a rule, record both its source and its treatment. If the available regulation document
does not contain a needed statement, attribute its regulatory status explicitly to the reviewer
instead of inventing an article citation or silently calling it a team preference.

Use [USER-INPUT.md](USER-INPUT.md) for input fields, [FEATURES.md](FEATURES.md) for supported
behavior, and [PLANNER-PARITY.md](PLANNER-PARITY.md) for solver differences.
