"""The instance numbers that docs/latex/main.tex quotes, computed from the instance files.

    cd pipeline
    python -m profiling.facts          # -> profiling/reports/hcmut/facts.md and stdout

Reads instances/hcmut (curriculum CS-2023-KHMT, policy/*.json, students/) and instances/toy.
The report's split of the compulsory group into a_1..a_5, b_{3,1}, d follows the curriculum PDF
(instances/hcmut/raw/2023_MT_KHMT.pdf); the lists below are those of main.tex, Table "Groups", and
are checked against the curriculum file. The majors carry the English names of tuition.json.
"""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "instances"
HCMUT = ROOT / "hcmut"
CURRICULUM = HCMUT / "curricula" / "CS-2023-KHMT" / "curriculum.json"
OUT = Path(__file__).resolve().parent / "reports" / "hcmut" / "facts.md"

SPLIT = {  # main.tex Table "Groups", compulsory part
    "a_1": "CH1003 CO1007 CO2011 MT1003 MT1005 MT1007 MT2013 PH1003 PH1007",
    "a_2": "SP1007 SP1031 SP1033 SP1035 SP1037 SP1039",
    "a_3": "CO1005 CO2001",
    "a_4": "LA1003 LA1005 LA1007 LA1009",
    "a_5": "CO1023 CO1027 CO2003 CO2007 CO2013 CO2017 CO2039",
    "b_{3,1}": "CO3001 CO3005 CO3093",
    "d": "CO3335 CO4029 CO4337",
}
MAJOR_NAMES = {"TTNT": "AI", "CNPM": "ASE", "MMANM": "CYB", "CNDL": "DSE", "XLA": "IPCV"}  # data id -> report
ELECTIVE_NAMES = {"G2": "b_{3,2}", "G3": "b_{3,3}", "G4": "b_{3,4}", "G5": "b_{3,5}", "G6": "c"}


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def facts() -> list[str]:
    c = load(CURRICULUM)
    reg, tui, gra = (load(HCMUT / "policy" / f"{n}.json") for n in ("regulation", "tuition", "grading"))
    cr = {x["id"]: x["credits"] for x in c["courses"]}
    groups = {g["id"]: g for g in c["groups"]}
    grouped = set().union(*(set(g["course_ids"]) for g in c["groups"]))
    zero = sorted(x for x in grouped if cr[x] == 0)
    modules = grouped - set(zero)
    comp = groups["G1"]
    split = {k: v.split() for k, v in SPLIT.items()}
    split_union = set().union(*map(set, split.values()))
    rel = Counter(r["type"] for r in c["relations"])
    on_modules = {t: sorted({r["course"] for r in c["relations"] if r["type"] == t and r["course"] in modules})
                  for t in ("prerequisite", "corequisite", "prior")}
    elective_ids = [g for g in groups if groups[g]["type"] == "elective"]
    pool = {g: (groups["G4"]["course_ids"] if groups[g].get("scope") == "any" else groups[g]["course_ids"])
            for g in elective_ids}
    lower = sum(cr[x] for x in comp["course_ids"]) + sum(groups[g]["min_credits"] or 0 for g in elective_ids)
    L = ["# Instance facts quoted in docs/latex/main.tex", "",
         "Written by `python -m profiling.facts` from the instance files. Do not edit by hand.", "",
         "## Curriculum CS-2023-KHMT", "",
         f"- Schema version {c['schema_version']}; courses {len(c['courses'])}, relations {len(c['relations'])}, "
         f"groups {len(c['groups'])}, majors {len(c['majors'])}.",
         f"- Courses in some group: {len(grouped)}; with 0 credits (not modules): {', '.join(zero)}; "
         f"modules: {len(modules)}; courses in no group: {', '.join(sorted(set(cr) - grouped))}.",
         f"- Compulsory group G1: {len(comp['course_ids'])} courses, {sum(cr[x] for x in comp['course_ids'])} credits. "
         f"The report's split covers G1 without its 0-credit courses: {split_union == set(comp['course_ids']) - set(zero)}.",
         "- Split credits: " + ", ".join(f"{k} {sum(cr[x] for x in v)} ({len(v)} courses)" for k, v in split.items()) + ".",
         "- Elective groups: " + "; ".join(
             f"{ELECTIVE_NAMES[g]} ({g}) {len(pool[g])} courses, min credits {groups[g]['min_credits']}, "
             f"min courses {groups[g].get('min_courses')}, max courses {groups[g].get('max_courses')}, "
             f"credits per course {sorted(set(cr[x] for x in pool[g]))}" for g in elective_ids) + ".",
         f"- Sum of the lower bounds (compulsory credits plus elective minimums): {lower}.",
         f"- Elective (course, group) pairs, the variables y: {sum(len(v) for v in pool.values())}.",
         "- Majors: " + "; ".join(
             f"{MAJOR_NAMES[m['id']]} ({m['id']}) {len(m['rule']['course_ids'])} courses, min credits "
             f"{m['rule']['min_credits']}, all in {ELECTIVE_NAMES['G4']}: {set(m['rule']['course_ids']) <= set(groups['G4']['course_ids'])}"
             for m in c["majors"]) + ".",
         *[f"  - {MAJOR_NAMES[m['id']]}: {' '.join(sorted(m['rule']['course_ids']))}" for m in c["majors"]],
         *[f"  - {ELECTIVE_NAMES[g]}: {' '.join(sorted(groups[g]['course_ids']))}" for g in ("G2", "G3", "G5")],
         f"  - {ELECTIVE_NAMES['G4']}: {sorted(groups['G4']['course_ids'])[0]} ... {sorted(groups['G4']['course_ids'])[-1]}",
         "- Relations by type: " + ", ".join(f"{k} {v}" for k, v in sorted(rel.items())) + ".",
         "- Modules with a relation of each type: " + "; ".join(
             f"{t} {len(v)} ({', '.join(v)})" for t, v in on_modules.items()) + ".",
         "- Prerequisite clauses: " + ", ".join(
             f"{r['course']} <- {'|'.join(r['any_of'])}" for r in c["relations"] if r["type"] == "prerequisite") + ".",
         "- Corequisite: " + ", ".join(f"{r['course']} with {'|'.join(r['any_of'])}" for r in c["relations"]
                                       if r["type"] == "corequisite") + "; prior: "
         + ", ".join(f"{r['course']} after {'|'.join(r['any_of'])}" for r in c["relations"] if r["type"] == "prior") + ".",
         "- Recommended relations (course after course): " + ", ".join(
             f"{'|'.join(r['any_of'])} -> {r['course']}" for r in c["relations"] if r["type"] == "recommended") + ".",
         "- Required courses of semester 1 (typical year 1, part 1): " + ", ".join(
             f"{x['id']} ({x['credits']})" for x in c["courses"] if x["id"] in comp["course_ids"]
             and x.get("typical_year") == 1 and x.get("typical_part") == 1)
         + f"; credits {sum(x['credits'] for x in c['courses'] if x['id'] in comp['course_ids'] and x.get('typical_year') == 1 and x.get('typical_part') == 1)}.",
         "- Graduation courses (milestones), with their typical main semester (2 * (year - 1) + part): " + ", ".join(
             f"{m['course']} {m['kind']} {next(2 * (x['typical_year'] - 1) + x['typical_part'] for x in c['courses'] if x['id'] == m['course'])}"
             for m in c["milestones"]) + ".",
         f"- Matrix size: {len(modules)} modules x {reg['max_main_terms'] + reg['max_main_terms'] // 2} terms "
         f"= {len(modules) * (reg['max_main_terms'] + reg['max_main_terms'] // 2)} variables x.", "",
         "## Policy", "",
         f"- Regulation: general synthetic academic standing uses M = {reg['credits_per_year']} credits per study year; "
         f"{reg['max_main_terms']} main semesters at most "
         f"(with one summer per year: {reg['max_main_terms'] + reg['max_main_terms'] // 2} terms); main load "
         f"{reg['min_main_load']} to {reg['max_main_load']}; summer at most {reg['summer_max_load']}; graduation course "
         f"milestones {reg['graduation_course_min_credit_percent']} % of the degree credits.",
         f"- Registration course-level gate: level_min_year {reg['level_min_year']}; year_credit_thresholds "
         f"{reg['year_credit_thresholds']} (M = {reg['year_credit_thresholds'][0]}), so "
         f"{'/'.join(str(x) for x in reg['year_credit_thresholds'])} accumulated credits before a term start study "
         "years 2/3/4. This registration M is distinct from the general standing M.",
         f"- Warning: failed share above {reg['warning']['failed_share_above']}, outstanding failed credits above "
         f"{reg['warning']['outstanding_failed_credits_above']}, term GPA below {reg['warning']['term_gpa_below']}, "
         f"cumulative GPA below {reg['warning']['cumulative_gpa_below_by_year']}; withdrawal after more than "
         f"{reg['withdraw_after_consecutive']} consecutive warnings or suspensions.",
         "- Tuition, regular semesters: " + "; ".join(
             f"{t['condition'].get('min_credits')}-{t['condition'].get('max_credits', '')} credits: "
             + (f"discount {t['discount']} of {t['flat_fee']}" if t["fee_type"] == "flat"
                else f"{t['base_fee']} + {t['rate_per_credit']} per credit over {t['excess_over']}")
             for t in tui["tuition_rules"][0]["fee_model"]["tiers"]) + f"; summer: {tui['tuition_rules'][1]['fee_model']['rate_per_credit']} per credit "
         f"(unit: {tui['money_unit']} {tui['currency']}).",
         "- Grade bands: " + ", ".join(f"{b['grade']} {b['min_score']}-{b['max_score']} -> {b['points']}"
                                       for b in gra["grade_scale"]) + f"; graduation GPA {gra['gpa']['graduation_min']}; "
         f"rounding {gra['gpa']['rounding']['mode']} to {gra['gpa']['rounding']['decimals']} decimals.", "",
         "## Other files", "",
         f"- Oracle students (hand-computed GPAs): {len(load(HCMUT / 'students' / 'khmt2023-oracle.json')['students'])}.",
    ]
    toy = load(ROOT / "toy" / "curricula" / "TOY-2025" / "curriculum.json")
    L.append(f"- Toy curriculum: {len(toy['courses'])} courses, {len(toy['groups'])} groups.")
    return L


def main() -> None:
    text = "\n".join(facts()) + "\n"
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(text, encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
