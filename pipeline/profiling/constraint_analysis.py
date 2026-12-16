"""What the constraints of CS-2023-KHMT restrict, for the first section of docs/latex/main.tex.

    cd pipeline
    python -m profiling.constraint_analysis     # -> profiling/reports/hcmut/constraint-analysis.md and stdout

Reads the curriculum and policy/regulation.json. No solver runs: the term table is a lower bound for a
student without transfer credit who passes exactly the same load in every regular term and no summer.
"""
from __future__ import annotations

from math import ceil, comb

from profiling.facts import CURRICULUM, HCMUT, load

OUT = HCMUT.parents[1] / "profiling" / "reports" / "hcmut" / "constraint-analysis.md"
HARD = ("prerequisite", "prior", "corequisite")
LOADS = (11, 15, 16, 18, 25)


def first_terms(load_: int, year2: int, year3: int, need: dict[str, int], own: dict[str, int], degree: int) -> dict[str, int]:
    """Earliest regular term of each threshold when every term carries ``load_`` credits.

    Level gates count the credits before the term; milestones count through the term, the course itself
    excluded. The thesis also comes after the internship and the project (prerequisites)."""
    t = {"level 2": ceil(year2 / load_) + 1, "level 3": ceil(year3 / load_) + 1}
    for kind in ("internship", "specialized_project", "thesis"):
        t[kind] = max(ceil((need[kind] + own[kind]) / load_), t["level 3"])
    t["specialized_project"] = max(t["specialized_project"], t["internship"])       # corequisite
    t["thesis"] = max(t["thesis"], t["internship"] + 1, t["specialized_project"] + 1)
    t["degree"] = max(ceil(degree / load_), t["thesis"])
    return t


def analysis() -> list[str]:
    c, reg = load(CURRICULUM), load(HCMUT / "policy" / "regulation.json")
    by_id = {x["id"]: x for x in c["courses"]}
    cr = {k: x["credits"] for k, x in by_id.items()}
    groups = {g["id"]: g for g in c["groups"]}
    modules = sorted(m for m in set().union(*(g["course_ids"] for g in c["groups"])) if cr[m] > 0)
    electives = [g for g in c["groups"] if g["type"] == "elective"]
    degree = sum(cr[m] for m in groups["G1"]["course_ids"]) + sum(g["min_credits"] for g in electives)
    level = {m: int(next(ch for ch in m if ch.isdigit())) for m in modules}
    types = {m: set(by_id[m].get("offered_terms") or [1, 2, 3]) & set(by_id[m].get("allowed_terms") or [1, 2, 3])
             for m in modules}
    milestones = {m["kind"]: m["course"] for m in c["milestones"]}
    year2, year3 = reg["year_credit_thresholds"][:2]
    need = {k: ceil(reg["graduation_course_min_credit_percent"][k] * degree / 100) for k in milestones}
    own = {k: cr[m] for k, m in milestones.items()}
    sets = {
        "a course level above 1": {m for m in modules if level[m] > 1},
        "a term type in which the course is closed": {m for m in modules if len(types[m]) < 3},
        "a hard relation (prerequisite, prior study, corequisite)":
            {r["course"] for r in c["relations"] if r["type"] in HARD} & set(modules),
        "a credit milestone": set(milestones.values()),
    }
    compulsory = {m for m in groups["G1"]["course_ids"] if cr[m] > 0}
    pick = {g["id"]: (len(g["course_ids"]), g["min_credits"] // cr[g["course_ids"][0]])
            for g in electives if g["course_ids"]}
    n_pick = 1
    for n, k in pick.values():
        n_pick *= comb(n, k)
    lo, hi = reg["min_main_load"], reg["max_main_load"]
    band = reg["preferred_load"]
    L = ["# What the constraints restrict (CS-2023-KHMT)", "",
         "Written by `python -m profiling.constraint_analysis` from the curriculum and regulation files. Do not edit by hand.", "",
         f"## Modules restricted by each constraint ({len(modules)} modules, {len(compulsory)} compulsory)", "",
         "| Restricted by | Modules | of them compulsory |", "|---|---|---|",
         *[f"| {k} | {len(v)} | {len(v & compulsory)} |" for k, v in sets.items()],
         f"| none of these | {len(set(modules) - set().union(*sets.values()))} | "
         f"{len(compulsory - set().union(*sets.values()))} |", "",
         f"- Compulsory credits {sum(cr[m] for m in compulsory)} of {degree} ({100 * sum(cr[m] for m in compulsory) / degree:.0f} %); "
         f"elective credits {degree - sum(cr[m] for m in compulsory)}.",
         "- Selections that complete the listed elective groups (members, picked): "
         + ", ".join(f"{g} {n} choose {k}" for g, (n, k) in pick.items()) + f"; product {n_pick}.", "",
         "## Earliest regular term at a constant load", "",
         f"Thresholds: {year2} and {year3} credits before the term (levels 2 and 3); "
         + ", ".join(f"{k} {v}" for k, v in need.items()) + f" credits through the term, own credits excluded; degree {degree}.", "",
         "| Credits per term | Level 2 | Level 3 | Internship | Specialized project | Thesis | Degree complete |",
         "|---|---|---|---|---|---|---|"]
    for x in LOADS:
        t = first_terms(x, year2, year3, need, own, degree)
        L.append(f"| {x} | " + " | ".join(str(t[k]) for k in ("level 2", "level 3", "internship", "specialized_project", "thesis", "degree")) + " |")
    L += ["", f"- School load {lo} to {hi}, preferred load {band[0]} to {band[1]}, at most {reg['max_main_terms']} regular terms.",
          f"- Regular terms needed for {degree} credits: {ceil(degree / lo)} at the school minimum, {ceil(degree / band[0])} and "
          f"{ceil(degree / band[1])} at the two ends of the preferred load, {ceil(degree / hi)} at the school maximum."]
    return L


def main() -> None:
    text = "\n".join(analysis()) + "\n"
    OUT.write_text(text, encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
