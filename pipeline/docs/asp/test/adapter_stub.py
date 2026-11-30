"""Test-only adapter: curriculum.json -> facts in the cleaned vocabulary."""
import json, math, sys
cur = json.load(open(sys.argv[1]))
q = lambda s: s.lower()
out = []
courses = {c["id"]: c for c in cur["courses"]}
TOTAL = 128
out.append(f"map(l, total_degree, {TOTAL}).")
in_groups = set()
for g in cur["groups"]:
    gid = q(g["id"]); ids = g["course_ids"]
    if g.get("scope") == "any":   # free elective: any elective course of the curriculum
        ids = sorted({c for h in cur["groups"] if h["type"] == "elective" and h is not g for c in h["course_ids"]})
    out.append(f"group({gid}).")
    if g["type"] == "elective": out.append(f"elective_group({gid}).")
    for c in ids: out.append(f"in({q(c)}, {gid})."); in_groups.add(c)
    if g.get("min_credits"): out.append(f"map(l, {gid}, {g['min_credits']}).")
    if g.get("min_courses"): out.append(f"map(min_courses, {gid}, {g['min_courses']}).")
    if g.get("max_courses"): out.append(f"map(max_courses, {gid}, {g['max_courses']}).")
for mj in cur["majors"]:
    h = q(mj["id"]); out.append(f"major_group({h}).")
    out.append(f"map(l, {h}, {mj['rule']['min_credits']}).")
    out += [f"in({q(c)}, {h})." for c in mj["rule"]["course_ids"]]
for cid, c in courses.items():
    if cid not in in_groups: continue
    out.append(f"map(c, {q(cid)}, {c['credits']}).")
    slots = set(c.get("offered_terms", [1, 2, 3]))
    if not c.get("offered_in_summer", True): slots.discard(3)
    if "allowed_terms" in c: slots &= set(c["allowed_terms"])
    if slots != {1, 2, 3}: out += [f"offered_slot({q(cid)}, {p})." for p in sorted(slots)]
    lvl = c.get("level"); ymin = cur["planning"]["level_min_year"].get(str(lvl)) if lvl else None
    if ymin and ymin > 1: out.append(f"level_need({q(cid)}, {33 * (ymin - 1)}).")
for k, r in enumerate(cur["relations"]):
    pred = {"prerequisite": "prereq_option", "corequisite": "coreq_option", "prior": "prior_option"}.get(r["type"])
    for a in r["any_of"]:
        if pred: out.append(f"{pred}({q(r['course'])}, r{k}, {q(a)}).")
        else: out.append(f"recommended({q(r['course'])}, {q(a)}).")
for m in cur["milestones"]:
    out.append(f"milestone({q(m['course'])}, {math.ceil(TOTAL * m['min_credit_percent'] / 100)}).")
# math group with the end-of-year-2 deadline (term 6)
for c in ["MT1003", "MT1005", "MT1007", "MT2013"]: out.append(f"in({q(c)}, math).")
out.append("deadline(math, 6).")
p = cur["planning"]
out += [f"load_bound(regular, 0, {p['max_load']}).", f"load_bound(summer, 0, {p['summer_max_load']}).",
        f"formal_load(regular, {p['min_load']}, {p['max_load']}).", "formal_load(summer, 0, %d)." % p['summer_max_load']]
print("\n".join(out))
