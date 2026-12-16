"""Old, patched and new ASP on the same planner input, for the ablation study.

    from evaluation.asp_speed_study.engines import study_input, solve
    facts, ctx = study_input(fixture, scenario)
    run = solve("old", facts, ctx, time_limit=60)

Every version reads the facts of the old adapter (``planner/solvers/asp/asp_set/adapter.build_program``):
  old      planner/solvers/asp/asp_set/core, unchanged
  patched  old with some of the patches in PATCHES (text replacements on the core files)
  new      versions/engine.lp + versions/bridge.lp (old facts -> new vocabulary)

Study scope (memory: asp-optimization-study): the shared core rules; goals S11, S1, S2 only
(``evaluation.goals.study_goals``), the same for every engine, the validator's scorer and CP-SAT.
Internships follow the ordinary summer rules.
"""
from __future__ import annotations

import re
import time
from pathlib import Path
from typing import Any

import clingo

from evaluation.goals import STUDY_GOALS, study_goals
from planner.model.facts import validate_input, with_pinned_retakes
from planner.model.normalize import normalize
from planner.solvers.asp.asp_set import adapter as old_adapter

PIPELINE = Path(__file__).resolve().parents[3]
OLD_CORE = PIPELINE / "planner" / "solvers" / "asp" / "asp_set" / "core"
OLD_FILES = ("encoding.lp", "extension.lp", "@facts", "translate.lp", "exogenous.lp", "student.lp",
             "optimize.lp")
# The study's frozen versions of the new and optimized encodings (the production encoding is
# planner/solvers/asp/asp/planner.lp, with its own adapter).
VERSIONS = Path(__file__).resolve().parents[1] / "versions"
NEW_ENGINE = VERSIONS / "engine.lp"
OPT_ENGINE = VERSIONS / "optimized.lp"
BRIDGE = VERSIONS / "bridge.lp"
ALLOCATION = VERSIONS / "allocation.lp"  # which electives count, shared by both versions

# Facts the new engine (engine.lp) cannot read through bridge.lp: an input with one of them is
# refused. must_retake/1 (a requested retake) is a school rule, so it is in the core (2026-12-02).
# student_major/1 (the declared specialization) is read since 2026-12-02. The optimized encoding
# reads all of them (2026-12-02: every hard constraint of docs/CONSTRAINTS.md but H6).
NOT_IN_CORE = ("sem_min", "deadline", "frozen", "afail")
OPT_REFUSED = ("deadline",)


def study_facts(fixture: dict, scenario: dict, ctx: dict) -> list[str]:
    """Facts for request fields the legacy adapter does not translate: frozen terms (HF) and
    assumed failures (HA). Offering reports are translated by both production adapters."""
    index = ctx["plan_index"]
    out = [f"frozen({index[s]})." for s in scenario.get("frozen_semesters", []) if s in index]
    out += [f'afail("{i["course_code"]}", {index[i["semester_code"]]}).'
            for i in scenario.get("assumed_fail", []) if i["semester_code"] in index]
    return out


def study_input(fixture: dict, scenario: dict, goals: tuple[str, ...] = STUDY_GOALS) -> tuple[str, dict]:
    """(facts, context) of the legacy adapter for the study, plus ``study_facts``."""
    fx = normalize(fixture, scenario)
    scenario = with_pinned_retakes(fx, scenario)
    validate_input(fx, scenario)
    with study_goals(goals):
        facts, ctx = old_adapter.build_program(fx, scenario)
    ctx["fixture"] = fx
    extra = study_facts(fx, scenario, ctx)
    return facts + "\n" + "".join(f + "\n" for f in extra), ctx


# --- Patches on the old core (patched versions) --------------------------------------
# name -> (description, [(file, old text, new text)]). Each old text occurs exactly once, and
# no two patches touch the same text, so any subset applies in any order.

PATCHES: dict[str, tuple[str, list[tuple[str, str, str]]]] = {
    "carry": ("D2: credited-by sets carried forward one term at a time (n rules per course, not n^2)", [
        ("extension.lp",
         "in(E, ok_before(J)) :- in(E, ok(I)), I < J, J = 1..horizon.     % S_{<J}\n"
         "in(E, ok_by(J))     :- in(E, ok(I)), I <= J, J = 1..horizon.    % S_{<=J}\n",
         "in(E, ok_by(J))     :- in(E, ok(J)).                      % S_{<=J}, carried forward\n"
         "in(E, ok_by(J))     :- in(E, ok_by(J - 1)), J = 2..horizon.\n"
         "in(E, ok_before(J)) :- in(E, ok_by(J - 1)), J = 2..horizon.     % S_{<J}\n"),
    ]),
    "once": ("D3: one term per attempt as a direct constraint, without intersection sets", [
        ("extension.lp",
         "empty(int(s(I), s(J))) :- I = 1..horizon, J = 1..horizon, I < J.\n",
         ":- in(X, s(I)), in(X, s(J)), I < J.\n"),
    ]),
    "offer": ("D1a: offering as a direct constraint, without the noff(I) sets", [
        ("extension.lp",
         "in(X, noff(I)) :- base(X, E), I = t+1..horizon, not offered(E, I).\n"
         "empty(int(noff(I), s(I))) :- I = t+1..horizon.\n",
         ":- in(X, s(I)), I > t, base(X, E), not offered(E, I).\n"),
    ]),
    "mile": ("D1b: credit milestone as one aggregate, without the ok_through(C,J) sets", [
        ("extension.lp",
         "in(E, ok_through(C, J)) :-\n"
         "    need_upto(C, _), in(E, ok_by(J)), in(E, credit(total_degree)), E != C.\n"
         "sum(ok_through(C, J), c, geq, Min) :-\n"
         "    need_upto(C, Min), in(C, attempted(J)).\n",
         ":- need_upto(C, Min), in(C, attempted(J)),\n"
         "   not Min <= #sum{ Cr, E : in(E, ok_by(J)), in(E, credit(total_degree)), E != C, map(c, E, Cr) }.\n"),
    ]),
    "sums": ("D4: term and plan credits as direct aggregates, without enumerating every value", [
        ("extension.lp",
         "sum_dom(s(I),  c, 0, Max) :- term_max(I, Max).\n"
         "sum_dom(ok(I), c, 0, Max) :- term_max(I, Max).\n",
         ""),
        ("extension.lp",
         "sum_val(s(I), c, C), C < Min.\n",
         "C = #sum{ Cr, X : in(X, s(I)), map(c, X, Cr) }, C < Min.\n"),
        ("extension.lp",
         "sum_val(s(I), c, C), C > Max.\n",
         "C = #sum{ Cr, X : in(X, s(I)), map(c, X, Cr) }, C > Max.\n"),
        ("extension.lp",
         "semester_credits(I, C) :- used(I), sum_val(s(I), c, C).\n",
         "semester_credits(I, C) :- used(I), C = #sum{ Cr, X : in(X, s(I)), map(c, X, Cr) }.\n"),
        ("extension.lp",
         "semester_earned(I, C)  :- used(I), sum_val(ok(I), c, C).\n",
         "semester_earned(I, C)  :- used(I), C = #sum{ Cr, E : in(E, ok(I)), map(c, E, Cr) }.\n"),
        ("extension.lp",
         "plan_cap(H) :- H = #sum{ Mx, I : term_max(I, Mx), not closed_term(I) }.\n"
         "sum_dom(planned, c, 0, H) :- plan_cap(H).\n"
         "total_planned(T)   :- sum_val(planned, c, T).\n",
         "total_planned(T)   :- T = #sum{ C, X : in(X, planned), map(c, X, C) }.\n"),
        ("extension.lp",
         "in(I, future_term) :- I = t+1..horizon.\n"
         "map(load, I, V)    :- sum_val(s(I), c, V), I > t.\n"
         "sum(future_term, load, geq, B) :- plan_lb(B), B > 0.\n",
         "sum(planned, c, geq, B) :- plan_lb(B), B > 0.\n"),
    ]),
    "grad": ("D5: degree completion by term; no degree work after it, but improvement retakes allowed", [
        ("extension.lp",
         "degree_complete :- total_met, not any_group_unmet.\n",
         "degree_complete :- total_met, not any_group_unmet.\n\n"
         "grad_miss(S) :- S = t..horizon, in(E, comp), not in(E, ok_by(S)).\n"
         "grad_miss(S) :- S = t..horizon, group(G), map(l, G, L),\n"
         "    not L <= #sum{ C, E : in(E, credit(G)), in(E, ok_by(S)), map(c, E, C) }.\n"
         "grad_miss(S) :- S = t..horizon, map(l, total_degree, L),\n"
         "    not L <= #sum{ C, E : in(E, credit(total_degree)), in(E, ok_by(S)), map(c, E, C) }.\n"
         "grad_term(S) :- S = t+1..horizon, grad_miss(S - 1), not grad_miss(S).\n"
         "% Requested improvement retakes add no degree credits and may follow degree work.\n"
         "improvement_attempt(X) :- in(X, s(I)), I > t, base(X, E), X = rt(E, _),\n"
         "    must_retake(E), in(E, ok_hist).\n"
         "% So may a requested course that counts in no group.\n"
         "improvement_attempt(X) :- in(X, s(I)), I > t, base(X, E), in(E, prior), not in(E, credit(total_degree)).\n"
         ":- grad_term(T), in(X, s(I)), I > T, not improvement_attempt(X).\n"),
        ("extension.lp",
         "formal_load(T, Min, _),\n                       max_used(M), I < M,",
         "formal_load(T, Min, _),\n                       grad_term(M), I < M,"),
    ]),
}
PATCH_ORDER = ("carry", "once", "offer", "mile", "sums", "grad")

NEW_EDITS = {
    "noenf": ("D6 removed: every constraint family always on (no enf/2 externals)",
              "#external enf(F,K) : key(F,K).", "enf(F,K) :- key(F,K)."),
    # The production adapter emits no elective_class/3, so the engine's symmetry rule is idle on
    # the study data. This edit derives the classes from the facts (the classes of optimized.lp, O5).
    "sym": ("O5 added: elective_class/3 derived from the facts (same credits, groups, offering, level)",
            "#external enf(F,K) : key(F,K).",
            "#external enf(F,K) : key(F,K).\n"
            "sc_rel(C) :- pre(C,_,_).  sc_rel(A) :- pre(_,_,A).  sc_rel(C) :- co(C,_,_).  sc_rel(A) :- co(_,_,A).\n"
            "sc_rel(C) :- need_before(C,_).  sc_rel(C) :- need_upto(C,_).\n"
            "sc_rel(C) :- compulsory(G), in_group(G,C).\n"
            "sc(C) :- elective(G), in_group(G,C), not sc_rel(C).\n"
            "sc_diff(A,B) :- sc(A), sc(B), A != B, credits(A,X), credits(B,Y), X != Y.\n"
            "sc_diff(A,B) :- sc(A), sc(B), A != B, in_group(G,A), not in_group(G,B).\n"
            "sc_diff(A,B) :- sc(A), sc(B), A != B, in_group(G,B), not in_group(G,A).\n"
            "sc_diff(A,B) :- sc(A), sc(B), A != B, offer(A,S), not offer(B,S).\n"
            "sc_diff(A,B) :- sc(A), sc(B), A != B, offer(B,S), not offer(A,S).\n"
            "sc_diff(A,B) :- sc(A), sc(B), A != B, not_before(A,J), not not_before(B,J).\n"
            "sc_diff(A,B) :- sc(A), sc(B), A != B, not_before(B,J), not not_before(A,J).\n"
            "sc_same(A,B) :- sc(A), sc(B), A != B, not sc_diff(A,B).\n"
            "elective_class(C,K,C) :- sc_same(C,_), K = #min{ X : sc_same(X,C) ; C }."),
}


# Optimized encoding with one optimization removed: name -> (description, [(old, new)]).
OPT_EDITS: dict[str, tuple[str, list[tuple[str, str]]]] = {
    "LB": ("O4 for S2 removed: plain sum of planned credits, no lower-bound offset", [
        ("#minimize{ 1@P,V : s2_over(V), goal(s2,P) }.",
         "#minimize{ Cr@P,C : planned(C), credits(C,Cr), goal(s2,P) }."),
    ]),
    "thresholds": ("O4 for S1 and S11 removed: last term by #max, deficit by an assignment sum", [
        ("#minimize{ 1@P,S : late(S), goal(s1,P) }.",
         "used_t(S) :- take(_,S).\nused_t(S) :- fixed(_,S).\n"
         "last_t(T) :- T = #max{ S : used_t(S) }, used_t(_).\n"
         "#minimize{ T@P : last_t(T), goal(s1,P) }."),
        # S11 underload (the overload term ``excess`` is a plain sum in both versions and stays)
        ("short(S,V) :- plan(S), type(S,Ty), formal_min(Ty,M), V = 1..M, late(S+1),\n"
         "              #sum{ Cr,C,t : take(C,S), credits(C,Cr) ; Cr,C,f : fixed(C,S), credits(C,Cr) } <= M - V.",
         "deficit(S,M-L) :- plan(S), type(S,Ty), formal_min(Ty,M), late(S+1),\n"
         "                  L = #sum{ Cr,C,t : take(C,S), credits(C,Cr) ; Cr,C,f : fixed(C,S), credits(C,Cr) }, L < M."),
        ("#minimize{ 1@P,S,V : short(S,V), goal(s11,P) }.",
         "#minimize{ D@P,S : deficit(S,D), goal(s11,P) }."),
    ]),
    "sym": ("O5 removed: no symmetry breaking between interchangeable electives", [
        (":- next(A,B), take(B,S), not take_by(A,S).", ""),
    ]),
    "capbound": ("O6 capacity bound removed: no late(T+1) when the caps up to T hold fewer than LB credits", [
        ("late(T+1) :- cap_upto(T,K), lb(B), K < B, plan(T+1).\n", ""),
    ]),
    "earliest": ("O1 earliest-term pruning removed (offering, summer, level pruning kept)", [
        ("cell(C,S) :- cell0(C,S), need_n(C,N), N <= #count{ R : met(C,R,S) }.", "cell(C,S) :- cell0(C,S)."),
    ]),
    "once": ("O2 removed: free choice per cell plus pairwise at-most-one-term constraints", [
        ("{ take(C,S) : cell(C,S) } 1 :- plannable(C).",
         "{ take(C,S) } :- cell(C,S).\n:- take(C,S), take(C,S2), S < S2."),
    ]),
}


def _old_sources(patches: tuple[str, ...]) -> list[tuple[str, str]]:
    texts = {f: (OLD_CORE / f).read_text(encoding="utf-8") for f in OLD_FILES if f != "@facts"}
    for name in patches:
        for file, old, new in PATCHES[name][1]:
            if texts[file].count(old) != 1:
                raise ValueError(f"patch {name}: text not found exactly once in {file}: {old[:60]!r}")
            texts[file] = texts[file].replace(old, new)
    return [(f, texts.get(f, "")) for f in OLD_FILES]


def variant_sources(variant: str) -> tuple[str, list[tuple[str, str]]]:
    """Variant name -> (engine family, [(file name, text)]); '@facts' marks where the facts go.

    old | patched:<p1>+<p2>... | new | new:<edit>  (edits from NEW_EDITS) | opt (versions/optimized.lp)
    """
    if variant == "old":
        return "old", _old_sources(())
    if variant.startswith("patched:"):
        names = tuple(x for x in variant.split(":", 1)[1].split("+") if x)
        unknown = [x for x in names if x not in PATCHES]
        if unknown:
            raise ValueError(f"unknown patch {unknown}")
        return "old", _old_sources(names)
    if variant == "new" or variant.startswith("new:"):
        engine = NEW_ENGINE.read_text(encoding="utf-8")
        for name in (variant.split(":", 1)[1].split("+") if ":" in variant else []):
            _, old, new = NEW_EDITS[name]
            if engine.count(old) != 1:
                raise ValueError(f"new edit {name}: text not found exactly once")
            engine = engine.replace(old, new)
        translate = (OLD_CORE / "translate.lp").read_text(encoding="utf-8")
        return "new", [("engine.lp", engine), ("allocation.lp", ALLOCATION.read_text(encoding="utf-8")),
                       ("bridge.lp", BRIDGE.read_text(encoding="utf-8")),
                       ("translate.lp", translate), ("@facts", "")]
    if variant == "opt" or variant.startswith("opt:"):
        # one text, so that an edit can change either file
        engine = OPT_ENGINE.read_text(encoding="utf-8") + "\n" + ALLOCATION.read_text(encoding="utf-8")
        for name in (variant.split(":", 1)[1].split("+") if ":" in variant else []):
            for old, new in OPT_EDITS[name][1]:
                if engine.count(old) != 1:
                    raise ValueError(f"opt edit {name}: text not found exactly once: {old[:50]!r}")
                engine = engine.replace(old, new)
        translate = (OLD_CORE / "translate.lp").read_text(encoding="utf-8")
        return "new", [("optimized.lp", engine),
                       ("bridge.lp", BRIDGE.read_text(encoding="utf-8")),
                       ("translate.lp", translate), ("@facts", "")]
    raise ValueError(f"unknown variant {variant}")


# --- Solve ---------------------------------------------------------------------------

def solve(variant: str, facts: str, ctx: dict, time_limit: float = 60.0, threads: int = 1,
          extra_args: tuple[str, ...] = ()) -> dict[str, Any]:
    """One run. Returns status, plan [(code, term index)], costs and statistics."""
    family, sources = variant_sources(variant)
    if family == "new":
        refused = OPT_REFUSED if variant.startswith("opt") else NOT_IN_CORE
        bad = sorted({p for p in refused if re.search(rf"^{p}[(.]", facts, re.M)})
        if bad:
            raise ValueError(f"input outside the study core for {variant}: {bad}")
    t, n = ctx["t"], ctx["n"]
    args = ["--opt-mode=opt", "--warn=none", "--stats", f"--parallel-mode={threads}",
            f"-c t={t}", f"-c horizon={n}", *extra_args]
    if family == "old" and ctx["allow_summer"]:
        args.append("-c extra_sem=1")
    ctl = clingo.Control(args)
    for name, text in sources:
        ctl.add("base", [], facts if name == "@facts" else text)
    t0 = time.perf_counter()
    ctl.ground([("base", [])])
    ground_s = time.perf_counter() - t0
    assumptions = []
    if family == "new":
        for a in ctl.symbolic_atoms.by_signature("enf", 2):
            if a.is_external:
                ctl.assign_external(a.symbol, None)
                assumptions.append((a.symbol, True))
    best: list[clingo.Symbol] | None = None
    trace: list[tuple[float, list[int]]] = []
    proven = False
    t1 = time.perf_counter()

    def on_model(model: clingo.Model) -> None:
        nonlocal best, proven
        best = list(model.symbols(shown=True))
        trace.append((time.perf_counter() - t1, list(model.cost)))
        proven = model.optimality_proven

    timed_out = False
    with ctl.solve(on_model=on_model, assumptions=assumptions, async_=True) as handle:
        if not handle.wait(max(0.1, time_limit - ground_s)):
            timed_out = True
            handle.cancel()
        outcome = handle.get()
    solve_s = time.perf_counter() - t1
    # A model without any cost (every minimize statement empty, e.g. nothing left to plan) is
    # optimal: clingo then does no optimization and stops after it without marking it proven.
    proven = proven or (best is not None and (outcome.exhausted or not trace[-1][1]))
    status = ("UNSAT" if outcome.unsatisfiable else "TIMEOUT") if best is None else \
        ("OPTIMAL" if proven else "SAT_NOT_PROVEN_OPTIMAL")
    stats = ctl.statistics
    lp = stats["problem"]["lp"]
    solving = stats["solving"]["solvers"]
    plan = _decode(family, best, t) if best is not None else None
    return {
        "variant": variant, "status": status, "plan": plan, "timed_out": timed_out,
        "attempts": _attempts(family, best, t) if best is not None else None,
        "cost": trace[-1][1] if trace else None, "time_to_best": trace[-1][0] if trace else None,
        "models": len(trace), "trace": trace,
        "ground_s": ground_s, "solve_s": solve_s, "total_s": ground_s + solve_s,
        "atoms": int(lp["atoms"]), "rules": int(lp["rules"]),
        "choices": int(solving["choices"]), "conflicts": int(solving["conflicts"]),
    }


def _decode(family: str, symbols: list[clingo.Symbol], t: int) -> list[tuple[str, int]]:
    out = []
    for s in symbols:
        if family == "old" and s.name == "plan" and len(s.arguments) == 2:
            x = s.arguments[0]
            code = x.arguments[0].string if x.type == clingo.SymbolType.Function and x.name == "rt" else x.string
            out.append((code, s.arguments[1].number))
        elif family == "new" and s.name == "take" and len(s.arguments) == 2 and s.arguments[1].number > t:
            out.append((s.arguments[0].string, s.arguments[1].number))
    return sorted(out)


def _attempts(family: str, symbols: list[clingo.Symbol], t: int) -> dict[str, int]:
    """{course: attempt number of its planned attempt}; above 1 is a retake.
    Old: plan(E, I) is attempt 1, plan(rt(E, K), I) attempt K+1. New: attempt(C, S, N)."""
    out = {}
    for s in symbols:
        if family == "old" and s.name == "plan" and len(s.arguments) == 2:
            x = s.arguments[0]
            if x.type == clingo.SymbolType.Function and x.name == "rt":
                out[x.arguments[0].string] = x.arguments[1].number + 1
            else:
                out[x.string] = 1
        elif family == "new" and s.name == "attempt" and len(s.arguments) == 3 and s.arguments[1].number > t:
            out[s.arguments[0].string] = s.arguments[2].number
    return out


def plan_rows(run: dict, ctx: dict) -> list[dict]:
    """Plan of a run in the validator's shape: [{"semester_code", "courses"}]."""
    cal = ctx["calendar"]
    by_term: dict[str, list[str]] = {}
    for code, i in run["plan"] or []:
        by_term.setdefault(cal.code(i), []).append(code)
    return [{"semester_code": s, "courses": sorted(cs)} for s, cs in sorted(by_term.items())]
