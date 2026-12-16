"""Step 4: evaluate from stored data (no solver calls).

4.1 Full plans, per student: solver (3a) vs agent record (step 2) vs official (PDF, the
    student's electives) vs baseline ("follow the curriculum", all passed).
    * Plan metrics: legality, completeness, graduation semester, credits, cost, summer
      use, load fit, interest match.
    * Grade comparison, first attempts only (DESIGN.md B4): every course of a plan is
      scored once at its planned term with the keyed draw of attempt 1, so the same
      course gets the same noise in every plan (common random numbers). The workload
      term uses the plan's credits in that term.
    * Replay after a fail (separate option): the plan is followed with a fixed repair
      rule (retakes, overdue, this term's courses) and real grades; reports extra
      semesters, extra cost and attrition.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from synthetic import grades as G
from synthetic import regulations as R
from synthetic.curriculum import FREE_PREFIX, Curriculum
from synthetic.plans import (MAX_MAIN_CREDITS, MAX_SUMMER_CREDITS, allpass_plan, baseline_spec,
                             canonical, elective_order, entrance_passed, fit, official_spec,
                             plan_completes, plan_errors, slot_credits, spec_plan)

PLANS = ("solver", "record", "official", "baseline")


# --- plans of one student -------------------------------------------------------------

def record_plan(tx: pd.DataFrame) -> dict[str, list[str]]:
    """First attempts of the agent record, by term (transfer credits are not attempts)."""
    first = tx[tx["attempt"] == 1]
    return {s: sorted(g["course"]) for s, g in first.groupby("semester")}


def student_plans(ctx, student, official: dict, solver_result: dict | None,
                  tx: pd.DataFrame) -> dict[str, dict[str, list[str]]]:
    cur = ctx.cur
    order = elective_order(cur, student, ctx.seed)
    entry = set(entrance_passed(cur, student))
    official_plan = {s: [c for c in cs if c not in entry]
                     for s, cs in spec_plan(cur, official_spec(cur, official, order)).items()}
    plans = {
        "record": record_plan(tx),
        "official": official_plan,
        "baseline": allpass_plan(cur, student, baseline_spec(cur, student.specialization, order), entry),
    }
    if solver_result and solver_result.get("plan"):
        plans["solver"] = canonical(solver_result["plan"])
    return plans


# --- 4.1 metrics -----------------------------------------------------------------------

def main_index(cur: Curriculum, term: str) -> int:
    """Main semesters from enrollment up to ``term`` (a summer counts as the one before)."""
    return sum(1 for s in cur.semesters[1:] if not cur.is_summer(s) and s <= term)


def plan_metrics(ctx, student, plan: dict[str, list[str]], passed=(), done=None, dated=None,
                 own_record: bool = False) -> dict:
    """``passed``: courses passed at enrollment (entrance transfers); ``done``: every course
    passed outside the plan (for the record also later transfers), default ``passed``;
    ``dated``: {term: courses} passed outside the plan after enrollment (the record's later
    transfers). They count for legality from their term on (credit milestones), and errors
    about those courses themselves are ignored; they are not planned courses.
    ``own_record``: the plan is the student's record. Its first attempts hold both a failed elective and
    the one taken in its place, so every course counts as requested."""
    cur = ctx.cur
    done = passed if done is None else done
    spec = student.specialization
    terms = sorted(s for s, cs in plan.items() if cs)
    credits = {s: sum(slot_credits(cur, spec, plan[s]).values()) for s in terms}
    mains = [s for s in terms if not cur.is_summer(s)]
    lo, hi = student.preferred_load
    mid = (lo + hi) / 2
    tags = cur.course_tags()
    electives = {c for g in cur.groups(spec) if g["kind"] == "elective" and cur.elective_group_key(g)
                 for c in g["members"]}
    planned_el = [c for s in terms for c in plan[s] if c in electives]
    liked = [c for c in planned_el if tags.get(c, frozenset()) & set(student.interests)]
    last = terms[-1] if terms else None
    if not terms:
        errs = ["empty plan"]
    elif dated:
        planned = {c for cs in plan.values() for c in cs}
        extra = {t: [c for c in cs if c not in planned] for t, cs in dated.items()}
        check = {t: list(plan.get(t, [])) + extra.get(t, []) for t in set(plan) | set(extra)}
        skip = {c for cs in extra.values() for c in cs}
        errs = [e for e in plan_errors(cur, student, check, passed, requested=own_record)
                if e.split(":", 1)[0] not in skip]
    else:
        errs = plan_errors(cur, student, plan, passed, requested=own_record)
    return {
        "legal": not errs,
        "n_errors": len(errs),
        "errors": "; ".join(errs),
        "complete": plan_completes(cur, student, plan, done),
        "grad_term": last,
        "grad_k": main_index(cur, last) if last else None,
        "credits": sum(credits.values()),
        "cost": round(sum(cur.fee(credits[s], cur.is_summer(s)) for s in terms), 3),
        "summers": sum(cur.is_summer(s) for s in terms),
        "load_dev": float(np.mean([abs(credits[s] - mid) for s in mains])) if mains else None,
        "in_band": float(np.mean([lo <= credits[s] <= hi for s in mains])) if mains else None,
        "electives": len(planned_el),
        "interest_match": len(liked) / len(planned_el) if planned_el else None,
    }


def first_attempt_grades(ctx, student, plan: dict[str, list[str]], passed=()) -> dict:
    """Score every course of the plan once at its planned term (attempt 1). ``passed``
    (entrance transfers) adds credits from the start, with no grade."""
    cur = ctx.cur
    p, _, diff = ctx.params(student)
    spec = student.specialization
    exp_failed = drawn_failed = pts = w = 0.0
    passed_cr = sum(slot_credits(cur, spec, passed).values())
    outstanding, warned = 0, 0
    best: dict[str, tuple[float, int]] = {}
    by_k: dict[int, int] = {}
    first = True
    for sem in sorted(plan):
        cr = slot_credits(cur, spec, plan[sem])
        load = sum(cr.values())
        year = ctx.year(sem)
        reg = failed = 0
        s_pts = s_w = 0.0
        for c in plan[sem]:
            ps = ctx.pass_score(c)
            s = ctx.score(student, c, sem, 1, p, diff, load)
            # score() may register an extra free elective and extend the context's difficulty map.
            exp_failed += cr[c] * G.fail_probability(p, student.theta, ctx.difficulty(c, p, diff), year, 1,
                                                     ps, load)
            ok = s >= ps
            reg += cr[c]
            if not ok:
                failed += cr[c]
                if not c.startswith(FREE_PREFIX):
                    outstanding += cr[c]
            else:
                passed_cr += cr[c]
            if cr[c] > 0:
                gp = cur.scale.points(s)
                s_pts += gp * cr[c]
                s_w += cr[c]
                best[c] = (gp, cr[c])
        drawn_failed += failed
        pts += s_pts
        w += s_w
        if not cur.is_summer(sem):
            cw = sum(x[1] for x in best.values())
            reasons = R.warning_reasons(cur.standing,
                registered_credits=reg, failed_credits=failed, outstanding_credits=outstanding,
                semester_gpa=s_pts / s_w if s_w else None, first_semester=first,
                cpa=sum(g * x for g, x in best.values()) / cw if cw else None,
                accumulated_credits=passed_cr)
            warned += bool(reasons)
            first = False
        by_k[main_index(cur, sem)] = passed_cr
    return {"exp_failed_credits": round(exp_failed, 3), "failed_credits": drawn_failed,
            "gpa_first": round(pts / w, 3) if w else None, "warned_semesters": warned,
            "passed_by_k4": max([v for k, v in by_k.items() if k <= 4], default=0),
            "passed_by_k8": max([v for k, v in by_k.items() if k <= 8], default=0)}


# --- replay after a fail (separate option) ----------------------------------------

def replay_policy(ctx, student, plan: dict[str, list[str]]):
    """Follow ``plan`` with real grades: retakes first, then the plan's overdue and this
    term's courses whose prerequisites are met; the rest is pushed later."""
    cur = ctx.cur
    spec = student.specialization
    opt_in = cur.summers_from(cur.start) if student.summer_opt_in else None
    free_terms = sorted(s for s, cs in plan.items() for c in cs if c.startswith(FREE_PREFIX))
    when = {c: s for s, cs in plan.items() for c in cs if not c.startswith(FREE_PREFIX)}

    def policy(state, k, semester, sem_index):
        summer = cur.is_summer(semester)
        planned_now = plan.get(semester, [])
        if summer and not planned_now and not (student.summer_opt_in and state.failed_open):
            return [], "replay"
        retake = sorted(state.failed_open)
        overdue = sorted((c for c, s in when.items() if s < semester and c not in state.passed
                          and c not in state.failed_open), key=lambda c: (when[c], c))
        this = sorted(c for c, s in when.items() if s == semester and c not in state.passed
                      and c not in state.failed_open)
        owed = max(0, sum(s <= semester for s in free_terms)
                   - sum(c.startswith(FREE_PREFIX) for c in state.passed))
        slots = cur.free_slots(spec, state.passed)[:owed]
        ranked = retake + overdue + this + slots
        if summer:
            ranked = [c for c in ranked if c in planned_now or c in retake]
        planned_cr = sum(slot_credits(cur, spec, planned_now).values())
        cap = (min(MAX_SUMMER_CREDITS, max(planned_cr, 12)) if summer
               else min(MAX_MAIN_CREDITS, max(planned_cr, student.preferred_load[1])))
        return fit(cur, state, student, semester, ranked, cap, opt_in), "replay"

    return policy


def replay(ctx, student, plan: dict[str, list[str]]) -> dict:
    from synthetic.simulate import run_student
    o, _, _ = run_student(ctx, student, replay_policy(ctx, student, plan))
    return {"replay_status": o["status"], "replay_reason": o["reason"],
            "replay_main_semesters": o["main_semesters"], "replay_cost": o["cost"]}


def evaluate_full(ctx, students, official: dict, solver_full: dict, transcripts: pd.DataFrame,
                  outcomes: pd.DataFrame, with_replay: bool = False) -> pd.DataFrame:
    tx_by = {sid: g for sid, g in transcripts.groupby("student")}
    out_by = outcomes.set_index("student")
    rows = []
    for s in students:
        tx = tx_by.get(s.id, transcripts.iloc[0:0])
        plans = student_plans(ctx, s, official, solver_full.get(str(s.id)), tx)
        entry = entrance_passed(ctx.cur, s)
        moved_tx = tx[tx["transfer"]] if len(tx) else tx
        moved = set(moved_tx["course"])
        later = moved_tx[~moved_tx["course"].isin(entry)]
        dated = {str(t): sorted(g["course"]) for t, g in later.groupby("semester")}
        for name in PLANS:
            plan = plans.get(name)
            row = {"student": s.id, "plan": name, "available": plan is not None}
            if plan is not None:
                rec = name == "record"
                row.update(plan_metrics(ctx, s, plan, entry, moved if rec else None, dated if rec else None,
                                        own_record=rec))
                row.update(first_attempt_grades(ctx, s, plan, entry))
                if with_replay:
                    row.update(replay(ctx, s, plan))
            if name == "record":
                o = out_by.loc[s.id]
                row.update(record_status=o["status"], record_main_semesters=o["main_semesters"],
                           record_cost=o["cost"])
            if name == "solver" and str(s.id) in solver_full:
                r = solver_full[str(s.id)]
                row.update(status=r["status"], stopped_by=r["stopped_by"], seconds=r["seconds"],
                           solver_violations=len(r["violations"]))
            rows.append(row)
    return pd.DataFrame(rows)


# --- summaries ---------------------------------------------------------------------

def bootstrap_mean(x: np.ndarray, n_boot: int, seed: int = 0) -> dict:
    x = x[~np.isnan(x)]
    if not len(x):
        return {"mean": None, "ci95": [None, None], "n": 0}
    boot = np.random.default_rng(seed).choice(x, (n_boot, len(x))).mean(axis=1)
    return {"mean": float(x.mean()), "ci95": [float(np.quantile(boot, 0.025)),
                                              float(np.quantile(boot, 0.975))], "n": int(len(x))}


FULL_METRICS = ("legal", "complete", "grad_k", "credits", "cost", "summers", "load_dev", "in_band",
                "interest_match", "exp_failed_credits", "failed_credits", "gpa_first",
                "warned_semesters", "passed_by_k4", "passed_by_k8")


PAIRED_METRICS = ("grad_k", "cost", "exp_failed_credits", "failed_credits", "gpa_first", "load_dev",
                  "interest_match")
LOAD_METRICS = ("load_dev",)   # not compared with the record when the solver has the agent's load caps


def summarize_full(df: pd.DataFrame, n_boot: int, on_time: int, load_vs_record: bool = True) -> dict:
    """``load_vs_record=False`` (load mappings other than "none"): the solver plans under the agent's
    own load caps, so solver minus record on the load metrics would agree by construction and is
    left out."""
    out: dict = {"by_plan": {}, "paired": {}}
    av = df[df["available"]]
    for name, g in av.groupby("plan"):
        m = {k: float(pd.to_numeric(g[k], errors="coerce").mean()) for k in FULL_METRICS if k in g}
        m["n"] = int(len(g))
        m["on_time_share"] = float(((g["grad_k"] <= on_time) & g["complete"].astype(bool)).mean())
        if "replay_status" in g:
            # Extra semesters and cost among replays that graduate; attrition separately.
            gr = g[g["replay_status"] == "graduated"]
            m["replay_graduated"] = float((g["replay_status"] == "graduated").mean())
            m["replay_withdrawn"] = float((g["replay_status"] == "withdrawn").mean())
            m["replay_extra_semesters_graduates"] = float((gr["replay_main_semesters"] - gr["grad_k"]).mean())
            m["replay_extra_cost_graduates"] = float((gr["replay_cost"] - gr["cost"]).mean())
        out["by_plan"][name] = m
    rec = df[df["plan"] == "record"]
    if len(rec):
        out["records"] = {"graduated": float((rec["record_status"] == "graduated").mean()),
                          "withdrawn": float((rec["record_status"] == "withdrawn").mean()),
                          "main_semesters_graduates": float(rec.loc[rec["record_status"] == "graduated",
                                                                    "record_main_semesters"].mean())}
    w = av.pivot(index="student", columns="plan")
    for other in ("official", "baseline", "record"):
        if "solver" not in w["grad_k"] or other not in w["grad_k"]:
            continue
        out["paired"][f"solver_minus_{other}"] = {
            k: bootstrap_mean((pd.to_numeric(w[k]["solver"], errors="coerce")
                               - pd.to_numeric(w[k][other], errors="coerce")).to_numpy(float), n_boot)
            for k in PAIRED_METRICS if load_vs_record or other != "record" or k not in LOAD_METRICS}
    return out
