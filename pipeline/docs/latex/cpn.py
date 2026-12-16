"""Course prerequisite network (CPN) of CS-2023-KHMT: the measures of main.tex, Section
"Structural Analysis of the HCMUT Instance", and the TikZ figure figures/cpn.tex.

    cd pipeline
    python docs/latex/cpn.py

Data: the database snapshot instances/hcmut/raw/relations-snapshot.json (courses and relations
of CS-2023-KHMT); groups and credits from instances/hcmut/curricula/CS-2023-KHMT/curriculum.json.
Hard relations are prerequisite, prior study and corequisite; a corequisite is undirected, so it
joins components but is not used for direction (strata, degree, paths). Specialized electives are
group G4. The faculty of a course is the two-letter prefix of its code.

Also prints the checks of remarks (R5) credit layers (course levels, groups, and the Reg8 thresholds
and main-semester maximum of instances/hcmut/policy/regulation.json) and (R8) majors.
"""
from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SNAPSHOT = ROOT / "instances/hcmut/raw/relations-snapshot.json"
CURRICULUM = ROOT / "instances/hcmut/curricula/CS-2023-KHMT/curriculum.json"
OUT = Path(__file__).resolve().parent / "figures/cpn.tex"
REGULATION = ROOT / "instances/hcmut/policy/regulation.json"
CODE = "CS-2023-KHMT"
MAJOR_NAME = {"TTNT": "AI", "CNPM": "ASE", "MMANM": "CYB", "CNDL": "DSE", "XLA": "IPCV"}  # report names
HARD = ("prerequisite", "prior", "corequisite")


def load():
    snap = json.loads(SNAPSHOT.read_text(encoding="utf-8"))
    cur = next(c for c in snap["curricula"] if c["code"] == CODE)
    edges = [(r["related_course_code"], r["course_code"], r["type"]) for r in cur["relations"]]
    meta = json.loads(CURRICULUM.read_text(encoding="utf-8"))
    credits = {c["id"]: c["credits"] for c in meta["courses"]}
    groups = {g["id"]: set(g["course_ids"]) for g in meta["groups"]}
    return cur["courses"], edges, credits, groups


def directed(edges):
    return [(a, b) for a, b, t in edges if t != "corequisite"]


def components(nodes, edges):
    parent = {n: n for n in nodes}

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for a, b, _ in edges:
        parent[find(a)] = find(b)
    comps = defaultdict(set)
    for n in nodes:
        comps[find(n)].add(n)
    return sorted(comps.values(), key=lambda c: (-len(c), min(c)))


def strata(nodes, arcs):
    """Stavrinides-Zuev stratification: peel the courses without successors, repeatedly."""
    succ = defaultdict(set)
    for a, b in arcs:
        succ[a].add(b)
    left, layers = set(nodes), []
    while left:
        last = {n for n in left if not (succ[n] & left)}
        layers.append(sorted(last))
        left -= last
    return layers[::-1]


def levels(nodes, arcs):
    """Dependency level: 1 + longest directed path from a course without predecessors."""
    pred = defaultdict(set)
    for a, b in arcs:
        pred[b].add(a)
    memo = {}

    def lv(n):
        if n not in memo:
            memo[n] = 1 + max((lv(p) for p in pred[n]), default=0)
        return memo[n]

    return {n: lv(n) for n in nodes}


def paths(arcs):
    """Pairs (u, v), u != v, with a directed path u -> v."""
    succ = defaultdict(set)
    for a, b in arcs:
        succ[a].add(b)
    out = set()
    for s in list(succ):
        stack, seen = [s], set()
        while stack:
            for v in succ[stack.pop()]:
                if v not in seen:
                    seen.add(v)
                    stack.append(v)
        out |= {(s, v) for v in seen}
    return out


def measure(courses, edges, groups):
    p = print
    kinds = defaultdict(int)
    for *_, t in edges:
        kinds[t] += 1
    hard = [e for e in edges if e[2] in HARD]
    p(f"courses {len(courses)}; relations {len(edges)}: " + ", ".join(f"{k} {v}" for k, v in sorted(kinds.items())))
    p(f"hard relations {len(hard)}; recommended {kinds['recommended']}")
    related = {x for a, b, _ in edges for x in (a, b)}
    iso = sorted(set(courses) - related)
    spec = groups["G4"]
    p(f"isolated courses {len(iso)} of {len(courses)} ({100 * len(iso) / len(courses):.1f}%); "
      f"specialized electives (G4) isolated {len(spec - related)} of {len(spec)}")
    comps = components(sorted(related), edges)
    p(f"related courses {len(related)} in {len(comps)} weakly connected components; sizes {[len(c) for c in comps]}")
    p(f"largest component: {sorted(comps[0])}")
    for name, es in (("all", edges), ("hard", hard)):
        arcs = directed(es)
        st = strata(courses, arcs)
        p(f"strata ({name}) {len(st)}")
        lv = levels(courses, arcs)
        deep = sorted(n for n in courses if lv[n] == len(st))
        p(f"  courses at depth {len(st)} ({name}): {deep}")
    arcs_h = directed(hard)
    lv_h = levels(courses, arcs_h)
    chains = defaultdict(int)
    for comp in components(sorted({x for a, b, _ in hard for x in (a, b)}), hard):
        chains[max(lv_h[n] for n in comp)] += 1
    p(f"hard components by depth (strata spanned): {dict(sorted(chains.items()))}")
    arcs = directed(edges)
    out_all, out_h = defaultdict(list), defaultdict(list)
    for a, b, t in edges:
        if t != "corequisite":
            out_all[a].append(f"{b}:{t}")
            if t in HARD:
                out_h[a].append(b)
    top = sorted(out_all.items(), key=lambda kv: (-len(kv[1]), kv[0]))[:3]
    p("out-degree (all, top 3): " + "; ".join(f"{k} {len(v)} {sorted(v)}" for k, v in top))
    toph = sorted(out_h.items(), key=lambda kv: (-len(kv[1]), kv[0]))[:3]
    p("out-degree (hard, top 3): " + "; ".join(f"{k} {len(v)} {sorted(v)}" for k, v in toph))
    for name, a_ in (("all", arcs), ("hard", arcs_h)):
        ins, outs = {b for _, b in a_}, {a for a, _ in a_}
        p(f"courses on a directed path between two others ({name}): {sorted(ins & outs)}")
    cross = [e for e in edges if e[0][:2] != e[1][:2]]
    p(f"relations crossing faculties (code prefix): {len(cross)} {cross}")
    elective = set().union(*(g for k, g in groups.items() if k != "G1"))
    ep = sorted((u, v) for u, v in paths(arcs) if u in spec and v in spec)
    p(f"directed paths between two specialized electives: {ep}")
    hp = sorted((a, b) for a, b, t in hard if b in elective and t != "corequisite")
    p(f"hard predecessors of electives: {hp}; all compulsory (G1): {all(a in groups['G1'] for a, _ in hp)}")
    p(f"credits of G4 courses: {sorted({CREDITS[c] for c in spec})}")
    return iso, comps


# --- figure -----------------------------------------------------------------------

STYLE = {"prerequisite": "pre", "prior": "pri", "corequisite": "co", "recommended": "rec"}
DX, DY = 2.55, 0.95          # column and row pitch (cm)
SHELF = 7.0                  # columns per shelf


def node(n, x, y, spec):
    st = "spec" if n in spec else "crs"
    return f"\\node[{st}] ({n}) at ({x:.2f},{-y:.2f}) {{{n}\\,{{\\tiny({CREDITS[n]})}}}};"


def esc(n):
    return n.replace("_", "\\_")


def layout_component(comp, edges):
    es = [e for e in edges if e[0] in comp]
    lv = levels(sorted(comp), directed(es))
    for a, b, t in es:                         # corequisites share a column
        if t == "corequisite":
            lv[a] = lv[b] = max(lv[a], lv[b])
    cols = defaultdict(list)
    for n in sorted(comp, key=lambda n: (lv[n], n)):
        cols[lv[n]].append(n)
    pred = defaultdict(list)
    for a, b, _ in es:
        pred[b].append(a)
    row = {}
    for c in sorted(cols):
        def key(n):
            ps = [row[p] for p in pred[n] if p in row]
            return (sum(ps) / len(ps) if ps else 0, n)
        for i, n in enumerate(sorted(cols[c], key=key)):
            row[n] = i
    return {n: (lv[n] - 1, row[n]) for n in comp}, max(cols), max(len(v) for v in cols.values())


def figure(courses, edges, comps, iso, groups):
    spec = groups["G4"]
    pos, shelf_y, shelf_h, x0 = {}, 0.0, 0, 0.0
    for comp in comps:
        local, w, h = layout_component(comp, edges)
        if x0 and x0 + w > SHELF:
            shelf_y += shelf_h + 0.35
            x0, shelf_h = 0.0, 0
        for n, (cx, cy) in local.items():
            pos[n] = ((x0 + cx) * DX, shelf_y + cy * DY)
        x0 += w + 0.5
        shelf_h = max(shelf_h, h)
    width = max(x for x, _ in pos.values()) + 1.0
    lines = [
        "% Generated by docs/latex/cpn.py from instances/hcmut/raw/relations-snapshot.json; do not edit.",
        "% Okabe-Ito colours; line style repeats the relation type for grayscale print.",
        "\\definecolor{cpnpre}{HTML}{D55E00}\\definecolor{cpnpri}{HTML}{E69F00}",
        "\\definecolor{cpnco}{HTML}{CC79A7}\\definecolor{cpnrec}{HTML}{8C8C8C}",
        "\\begin{tikzpicture}[font=\\sffamily\\scriptsize,",
        "  crs/.style={draw=black!70,line width=0.4pt,minimum width=2.0cm,minimum height=0.55cm,fill=white,inner sep=1pt},",
        "  spec/.style={crs,fill=black!12},",
        "  e/.style={-{Stealth[length=1.5mm,width=1.2mm]},line width=0.6pt},",
        "  pre/.style={e,cpnpre,line width=0.8pt}, pri/.style={e,cpnpri,densely dashed,line width=1pt},",
        "  rec/.style={e,cpnrec}, co/.style={cpnco,line width=1.4pt}]",
    ]
    # legend
    lx, ly = -1.0, 0.95
    x = lx
    for st, label, w in (("pre", "prerequisite", 3.0), ("pri", "prior study", 2.9),
                         ("co", "corequisite (undirected)", 4.3), ("rec", "recommended", 3.1)):
        lines.append(f"\\draw[{st}] ({x:.2f},{ly:.2f}) -- ++(0.8,0) node[right,black] {{{label}}};")
        x += w
    x += 0.3
    lines.append(f"\\node[spec,minimum width=0.5cm,minimum height=0.3cm] at ({x:.2f},{ly:.2f}) {{}};")
    lines.append(f"\\node[right] at ({x + 0.3:.2f},{ly:.2f}) {{specialized elective}};")
    lines.append(f"\\draw[black!30,line width=0.3pt] ({lx:.2f},0.55) -- ({width:.2f},0.55);")
    lines += [node(n, x, y, spec) for n, (x, y) in sorted(pos.items())]
    for a, b, t in edges:
        (xa, ya), (xb, yb) = pos[a], pos[b]
        if t == "corequisite":
            lines.append(f"\\draw[co] ({a}) -- ({b});")
        elif abs(xb - xa) <= DX + 1e-6:
            lines.append(f"\\draw[{STYLE[t]}] ({a}.east) to[out=0,in=180] ({b}.west);")
        else:                                   # skip a column: run in the gap between two rows
            gy = ya + (DY / 2 if yb >= ya else -DY / 2)
            lines.append(f"\\draw[{STYLE[t]}] ({a}.east) to[out=0,in=180] ({xa + DX - 1.0:.2f},{-gy:.2f}) -- "
                         f"({xb - DX + 1.0:.2f},{-gy:.2f}) to[out=0,in=180] ({b}.west);")
    # courses without a relation, as grouped text
    y = max(y for _, y in pos.values()) + 0.75
    lines.append(f"\\draw[black!30,line width=0.3pt] ({lx:.2f},{-y:.2f}) -- ({width:.2f},{-y:.2f});")
    other = set(courses) - groups["G1"] - spec
    parts = (("Compulsory", groups["G1"]), ("Specialized electives", spec),
             ("Other electives and requirements", other))
    lines.append(f"\\node[anchor=north west,inner sep=0pt,text width={width - lx:.2f}cm,align=left] "
                 f"at ({lx:.2f},{-(y + 0.2):.2f}) {{\\textbf{{Courses without a relation ({len(iso)})}}\\\\[2pt]")
    for label, g in parts:
        ns = [n for n in iso if n in g]
        lines.append(f"  {label} ({len(ns)}): {', '.join(esc(n) for n in ns)}\\\\[1pt]")
    lines.append("};")
    lines.append("\\end{tikzpicture}")
    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")


def layers_and_majors():
    """(R5) credits by course level and the Reg8 bounds; (R8) overlaps of the major lists."""
    meta = json.loads(CURRICULUM.read_text(encoding="utf-8"))
    reg = json.loads(REGULATION.read_text(encoding="utf-8"))
    level = {c["id"]: c["level"] for c in meta["courses"] if "level" in c}   # ENG_GC has none
    groups = {g["id"]: g for g in meta["groups"]}
    print("--- (R5) credit layers")
    for gid, g in groups.items():
        by = defaultdict(int)
        for c in g["course_ids"]:
            by[level[c]] += CREDITS[c]
        print(f"{gid} min_credits {g.get('min_credits')}: credits of its courses by level {dict(sorted(by.items()))}; "
              f"course credits {sorted({CREDITS[c] for c in g['course_ids']})}")
    comp = groups["G1"]["course_ids"]
    l1 = sum(CREDITS[c] for c in comp if level[c] == 1)
    l2 = sum(CREDITS[c] for c in comp if level[c] == 2)
    l3 = sum(CREDITS[c] for c in comp if level[c] >= 3)
    print(f"compulsory (G1) credits: level 1 = {l1}, level 2 = {l2}, level >= 3 = {l3}")
    for gid in ("G2", "G3", "G4", "G5"):
        print(f"{gid} course levels: " + ", ".join(f"{c}:{level[c]}" for c in sorted(groups[gid]["course_ids"])))
    lower = sum(CREDITS[c] for c in comp) + sum(groups[g]["min_credits"] for g in ("G2", "G3", "G4", "G5", "G6"))
    print(f"sum of lower bounds: {lower}")
    t2, t3 = reg["year_credit_thresholds"][:2]
    mx = reg["max_main_load"]
    eng = sum(CREDITS[c] for c in comp if c.startswith("LA"))
    print(f"Reg8 thresholds: level 2 needs {t2}, level >= 3 needs {t3}; max main load {mx}; English (LA) credits {eng}")
    print(f"before semester 2: <= {mx} < {t2}: {mx < t2}; before semester 3: <= {2 * mx} < {t3}: {2 * mx < t3}")
    print(f"with transfer: {t2} <= {mx + eng}: {t2 <= mx + eng}; {t3} <= {2 * mx + eng}: {t3 <= 2 * mx + eng}")
    print("--- (R8) majors")
    lists = {MAJOR_NAME[m["id"]]: set(m["rule"]["course_ids"]) for m in meta["majors"]}
    for name, L in sorted(lists.items()):
        print(f"{name}: {len(L)} courses, rule {next(m['rule'] for m in meta['majors'] if MAJOR_NAME[m['id']] == name)['min_credits']} "
              f"credits; all in G4: {L <= set(groups['G4']['course_ids'])}; credits {sorted({CREDITS[c] for c in L})}")
    count = defaultdict(list)
    for name, L in lists.items():
        for c in L:
            count[c].append(name)
    multi = sorted(((len(v), c, sorted(v)) for c, v in count.items() if len(v) >= 3), reverse=True)
    print("on three or more lists: " + "; ".join(f"{c} {n} {v}" for n, c, v in multi))
    for a, b in (("IPCV", "AI"),):
        sh = sorted(lists[a] & lists[b])
        print(f"{a} and {b}: {len(sh)} of {len(lists[a])} {a} courses shared {sh}; "
              f"both rules need 15 credits of 3-credit courses: {15 // 3} courses")
    print(f"G4 min_credits {groups['G4']['min_credits']}; G6 (free) min_credits {groups['G6']['min_credits']}, "
          f"scope {groups['G6'].get('scope')}")


if __name__ == "__main__":
    COURSES, EDGES, CREDITS, GROUPS = load()
    iso, comps = measure(COURSES, EDGES, GROUPS)
    figure(COURSES, EDGES, comps, iso, GROUPS)
    layers_and_majors()
    print(f"figure: {OUT.relative_to(ROOT)} ({len(EDGES)} relations, {len(iso)} isolated courses)")
