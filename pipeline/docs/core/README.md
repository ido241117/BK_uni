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
| Regular load limits | School regulation (reviewer statement, 2026-12-07) | H7 and S11; regulatory consequences are reported as warnings | The warning treatment does not make the load limits a planner strategy |
| Preferred regular load of 15–18 credits | Planner strategy | Soft goal S8 | Models real students' preferred load; outside the band is not itself a regulation violation |
| Summer maximum of 12 credits | School regulation (reviewer statement, 2026-12-07) | Hard maximum through `summer_max_load` | Not the same as the preferred summer load of 6–9 credits, which is soft goal S7 |
| Recommended course relation | School regulation, QĐ 285 Đ2.1, p.2 | Advisory through soft goal S6 | The relation's meaning is regulatory; S6's objective priority is planner strategy |
| Offering history | Assumption | Hard or soft through `offering_soft`; soft goal OH | Past offerings are evidence about availability, not a school rule; missing history assumes offered |
| Course retakes and grade selection | School regulation for eligibility and highest-grade counting (reviewer statement, 2026-12-07) | A course may be retaken whenever it is offered; the highest grade counts. Failed-only and request-only retake scheduling are planner strategy | The planner's restrictions on which retakes it schedules must not be attributed to the school's retake rule |
| Pending course assumed passed | School regulation, QĐ 285 Đ15.1, p.11; also useful for planning | Assumed passed unless the request states an assumed failure | Distinct from the planning/evaluation assumption that future planned courses will be passed |

## Agreed classification

### Regular load: school regulation

The regular-term load limits come from the school's regulations. Below 11 credits leads to an
academic warning. Above 25 credits may lead to a warning or removal of registered courses; the
planner represents the consequence as a warning.

These limits must not be relabelled as planner strategy because the planner issues warnings.
The regulatory interpretation here is a **reviewer statement (2026-12-07)**; an exact regulation
citation for the warning and course-removal consequences remains to be added.

H7, S11, and related warnings in [CONSTRAINTS.md](CONSTRAINTS.md) describe the current
implementation. Their treatment does not change the source of the underlying load rule.

### Preferred regular load of 15–18 credits: planner strategy

The preferred band (`preferred_load`, soft goal S8) models the course load that real students
prefer in practice. It is a planning choice intended to produce useful schedules, **not a school
regulation**.

Being outside 15–18 credits is therefore not, by itself, a regulatory violation. Changing the
band or its priority is a planner-strategy decision.

### Summer maximum of 12 credits: school regulation

The summer maximum is a school regulation, not a team preference or a load-balancing strategy.
The planner enforces it as a hard maximum through `summer_max_load`.

Its regulatory status is a **reviewer statement (2026-12-07)**; an exact regulation citation
remains to be added. It must not be grouped with the preferred summer load of 6–9 credits, which
is a separate soft planning goal (S7).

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

The school rule permits a student to retake a course whenever that course is offered, and the
highest grade counts. This regulatory interpretation is a **reviewer statement (2026-12-07)**;
an exact regulation citation remains to be added.

Planning retakes only for failed courses, or planning an improvement retake of a passed course
only when the student explicitly requests it, is **planner strategy**. These restrictions govern
which retakes the planner schedules; they are not the school's definition of retake eligibility.
The `retakes` request, HI, and RT in [CONSTRAINTS.md](CONSTRAINTS.md) describe the current
implementation of that strategy.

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
