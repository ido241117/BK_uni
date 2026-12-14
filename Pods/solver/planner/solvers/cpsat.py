"""Bo giai OR-Tools CP-SAT, to chuc theo ``formulation.md`` (goc repo, 06/12/2026).

Moi khoi code ghi ma luat cua formulation (H1..H15, HC, HS, HF, HA, HM, HI; S1..S9) de doi chieu
tung dong. Cung dau vao (JSON + kich ban) va cung dang dau ra voi engine ASP; chi dung chung phan
kiem tra dau vao va cach doc kich ban trong ``facts.py``.

Tap hop (formulation):
  C        mon trong chuong trinh (``credits``)
  C_p      mon da dat, ke ca mon dang hoc gia dinh dau (``passed``)
  C_o      C \\ C_p, mon con mo (``open_courses``)
  C_improv mon da dat sinh vien xin hoc cai thien (``improv``, HI)
  S        cac ky se xep 1..n (``sems``); S_summer ky he; S_main = S \\ S_summer
Bien quyet dinh: x[c, i] = 1 neu mon c (thuoc C_o hoac C_improv) duoc xep vao ky i.

Ma muc mem trong code giu nguyen (API cua trang Goi y BK_uni dung cac ma nay); doi chieu voi formulation:
  formulation S1 (lech TC muon tung ky)      = code "ST"
  formulation S2 (tong TC, khong du tu chon) = code "S2"
  formulation S3 (doi so voi ban truoc)      = code "S3"
  formulation S4 (mon muon hoc bi bo)        = code "S4"
  formulation S5 (ky nang nhat)              = code "S5"
  formulation S6 (pha khuyen nghi KN)        = code "S6"
  formulation S7 (TC ky he lech khoang dep)  = code "S7"
  formulation S8 (ky chinh lech 15-18 TC)    = code "S8"
  formulation S9 (mon cap 3+, do an o ky he) = code "S9"
  formulation S12 (bam ke hoach giang day)   = code "S12" (07/12, uu tien thap nhat)
  chua co trong formulation: "S1" (ra truong som), "S10" (TC ky he), "S11" (ky chinh duoi 11 TC),
  "OH" (xep vao loai ky mon chua tung mo).
"""

from __future__ import annotations

import time

from typing import Any

from ortools.sat.python import cp_model

from planner.model.facts import (
    assumed_fails,
    base_credit_limits,
    course_level,
    credit_limits,
    graduation_needs,
    improvements,
    is_summer,
    level_enabled,
    offered_pairs,
    offered_terms,
    offering_soft,
    pinned,
    plan_semesters,
    preference_order,
    preferences,
    preferred_load,
    summer_allowed,
    summer_preferred_load,
    summer_specialized,
    required_year,
    semester_year,
    summer_courses,
    teaching_plan_targets,
    validate_input,
    year_thresholds,
)
from planner.model.normalize import normalize
from planner.model.result import make_result


OBJECTIVE_LIMIT = 2 ** 62  # duoi gioi han int64 cua CP-SAT, chua cho cong don


def solve_cpsat(
    fixture: dict[str, Any],
    scenario: dict[str, Any],
    previous_plan: dict[str, str] | None = None,
    time_limit: float = 30.0,
    linearization_level: int | None = None,
) -> dict[str, Any]:
    """``linearization_level=0`` tat noi long tuyen tinh (chi dung de chan doan)."""
    fixture = normalize(fixture)
    validate_input(fixture, scenario)
    semesters = plan_semesters(fixture)
    n = len(semesters)
    index = {code: i for i, code in enumerate(semesters, start=1)}
    sems = range(1, n + 1)
    summer = {i for i in sems if is_summer(semesters[i - 1])}
    in_curriculum = {cc["course_code"] for cc in fixture["curriculum_courses"]}
    credits = {c["code"]: c["credits"] for c in fixture["courses"] if c["code"] in in_curriculum}
    limits = credit_limits(fixture, scenario)
    prefs = preferences(scenario)

    # ======================= Tap hop va bien ==============================
    # C_p: da dat, hoac dang hoc va kich ban gia dinh dau.
    passed: set[str] = set()
    for sc in fixture["student"]["student_courses"]:
        code, status = sc["course_code"], sc["status"]
        if status == "completed" or (
            status == "in-progress" and scenario["in_progress_results"][code] == "pass"
        ):
            passed.add(code)
    open_courses = [c for c in credits if c not in passed]                       # C_o = C \ C_p
    # HI + H9: hoc cai thien chi khi sinh vien xin (``improve``), hoac ghim mot mon da dat.
    improv = sorted((improvements(scenario) | set(pinned(scenario))) & passed & set(credits))
    planned = open_courses + improv                                             # C_open = C_o u C_improv

    model = cp_model.CpModel()
    x = {(c, i): model.new_bool_var(f"x_{c}_{i}") for c in planned for i in sems}
    taken = {c: sum(x[c, i] for i in sems) for c in open_courses}

    def done(c: str):
        """Mon c dat khi ket thuc lo trinh (0/1): da dat, hoac duoc xep."""
        return 1 if c in passed else taken[c] if c in taken else 0

    def before(c: str, i: int, inclusive: bool = False):
        """before(r, i, inclusive): so lan r duoc xep truoc ky i (hoac cung ky neu inclusive); 0 neu r khong mo."""
        if c not in taken:
            return 0
        return sum(x[c, j] for j in sems if j < i or (inclusive and j == i))

    # H1: moi mon trong C_o xep nhieu nhat mot ky.
    for c in open_courses:
        model.add(taken[c] <= 1)
    # HI: mon xin hoc cai thien xep dung mot ky.
    for c in improv:
        model.add(sum(x[c, i] for i in sems) == 1)

    # HA: mon gia dinh rot o ky f: lan hoc do tinh TC cua ky f nhung khong dat; hoc lai sau f.
    fails = {c: index[s] for c, s in assumed_fails(scenario).items() if s in index and c in taken}
    for c, f in fails.items():
        for i in sems:
            if i <= f:
                model.add(x[c, i] == 0)

    # H9: ghim. Moi luat cua truong van ap cho o ghim (bo ``pins_absolute``, formulation 06/12):
    # ghim pha luat thi vo nghiem, ``cli._explain_unsat`` neu cach go. Ghim mon da dat = hoc cai thien (HI).
    pins: dict[str, int] = {}
    for item in scenario.get("locked", []):
        c, i = item["course_code"], index[item["semester_code"]]
        if fails.get(c) == i:
            continue  # ghim dung ky gia dinh rot: lan hoc do la lan rot, da tinh o HA
        if (c, i) in x:
            model.add(x[c, i] == 1)
            pins[c] = i
        else:
            model.add_bool_or([])  # ghim mon khong xep duoc (khong thuoc chuong trinh): khong the thoa

    # ======================= Yeu cau tot nghiep ===========================
    # H3 phu: du TC nhom tu chon (ke ca mon se hoc) tinh sang tu chon tu do (myBK "Da dung de xet TCTD").
    excess_vars = []
    for group in fixture["course_groups"]:
        members = [c for c in group["members"] if c in credits]
        if (group["kind"] == "elective" and group.get("pool_scope", "listed") == "listed" and group["required_credits"]
                and not group.get("parent") and not group.get("specialization")):  # chi khoi goc, tranh dem hai lan
            top = sum(credits[c] for c in members)
            ex = model.new_int_var(0, max(top, 0), f"excess_{len(excess_vars)}")
            model.add(ex <= sum(credits[c] * done(c) for c in members) - group["required_credits"])
            excess_vars.append(ex)
    free_groups = [g for g in fixture["course_groups"] if g.get("_free_slots")]
    for group in fixture["course_groups"]:
        members = [c for c in group["members"] if c in credits]
        if group.get("_free_slots") and members:
            # H13: khoi tu chon tu do = cac o FREE_k; du TC = so o x TC/o, phan du nhom tu chon bu vao.
            per = credits[members[0]]
            # 08/12: normalize da tru phan vuot cua mon da dat (``_free_excess_used``) khi tao o; chi phan vuot moi
            # (mon se hoc) duoc bu them. Truoc day cong lai ca phan cu: rot IM3047 + du nhom C -> khong xep o con thieu.
            share = (sum(excess_vars) - fixture.get("_free_excess_used", 0)) if len(free_groups) == 1 else 0
            model.add(sum(per * done(c) for c in members) + share >= per * len(members))
            continue
        if group["kind"] == "required":
            # H2: moi mon bat buoc dat (da dat, dang hoc gia dinh dau, hoac duoc xep).
            for c in members:
                model.add(done(c) == 1)
            continue
        # H3 (+ H15: khoi chuyen nganh da duoc normalize chon theo chuyen nganh sinh vien khai).
        if group["required_credits"] is not None:
            model.add(sum(credits[c] * done(c) for c in members) >= group["required_credits"])
        if group["required_count"] is not None:
            model.add(sum(done(c) for c in members) >= group["required_count"])

    # ======================= Quan he giua cac mon (QD 285 Dieu 2) ========
    kn_terms = []
    for rel in fixture["course_relations"]:
        c, r, kind = rel["course_code"], rel["related_course_code"], rel["type"]
        if c not in taken or r in passed:
            continue
        if kind == "prerequisite":  # H4 (va H6: normalize doi "prior" thanh "prerequisite")
            for i in sems:
                model.add(x[c, i] <= before(r, i))
        elif kind == "corequisite":  # H5: r dat truoc hoac hoc cung ky
            for i in sems:
                model.add(x[c, i] <= before(r, i, inclusive=True))
        elif kind == "recommended":  # S6: pha khi c hoc ma r chua hoc o ky truoc
            broken = model.new_bool_var(f"kn_{c}_{r}")
            for i in sems:
                model.add(broken >= x[c, i] - before(r, i))
            kn_terms.append(broken)

    # ======================= Ky duoc phep xep =============================
    # H8: khong xep vao ky khong mo (du lieu offerings + kich ban not_offered).
    blocked = [r for r in fixture["offerings"]["records"] if r["status"] == "not-offered"]
    blocked += scenario.get("not_offered", [])
    for rec in blocked:
        key = (rec["course_code"], index.get(rec["semester_code"]))
        if key in x:
            model.add(x[key] == 0)
    # H10: xong moi mon truoc han ``graduate_by``.
    if scenario.get("graduate_by"):
        deadline = index[scenario["graduate_by"]]
        for (c, i), var in x.items():
            if i > deadline:
                model.add(var == 0)
    # HS: ky nghi de trong. HF: ky khoa chi giu mon ghim.
    skipped = {index[s] for s in scenario.get("skip_semesters", []) if s in index}
    frozen = {index[s] for s in scenario.get("frozen_semesters", []) if s in index}
    for (c, i), var in x.items():
        if i in skipped or (i in frozen and pins.get(c) != i):
            model.add(var == 0)

    # ======================= Tin chi va TC tich luy ======================
    # Tai cua ky: mon xep + mon hoc cai thien + lan hoc gia dinh rot. TC tich luy chi tinh mon C_o
    # (hoc cai thien va lan rot khong cong vao TC tich luy hay yeu cau khoi).
    fail_load = {i: sum(credits[c] for c, j in fails.items() if j == i) for i in sems}
    acc_load = {i: sum(credits[c] * x[c, i] for c in open_courses) for i in sems}
    load = {i: acc_load[i] + sum(credits[c] * x[c, i] for c in improv) + fail_load[i] for i in sems}
    base_acc = sum(credits[c] for c in passed if c in credits) + fixture.get("_free_outside_credits", 0)

    def acc_before(i: int):
        """TC tich luy truoc ky i."""
        return base_acc + sum(acc_load[j] for j in sems if j < i)

    # H11: cap do mon (QD 285 Dieu 15.4); nam hoc theo khoa, hoac theo TC tich luy (``year_by_credits``).
    thresholds = year_thresholds(fixture)
    if level_enabled(fixture):
        cohort = fixture["curriculum"]["cohort"]
        for (c, i), var in x.items():
            level = course_level(c)
            if level is None:
                continue
            year = required_year(level)
            if thresholds:  # nam hoc theo TC tich luy (QD 285 Dieu 24)
                if year >= 2:
                    model.add(acc_before(i) >= thresholds[min(year - 2, len(thresholds) - 1)]).only_enforce_if(var)
            elif semester_year(semesters[i - 1], cohort) < year:
                model.add(var == 0)

    # H14: ky he chi co mon khi sinh vien chon hoc ky he do (thuc tap luon duoc).
    for (c, i), var in x.items():
        if i in summer and not summer_allowed(fixture, scenario, c, semesters[i - 1]):
            model.add(var == 0)

    # H12: mon tot nghiep (thuc tap >= 65 %, DACN >= 70 %, DATN >= 85 % tong TC; QD 285 Dieu 15.5).
    # Dem TC tich luy den het ky hoc mon do, khong tinh chinh mon do (cung cach voi ASP va validator).
    for g, need_credits in graduation_needs(fixture).items():
        if g not in taken:
            continue
        for i in sems:
            model.add(acc_before(i) + acc_load[i] - credits[g] >= need_credits).only_enforce_if(x[g, i])

    # H7 + HM: tin chi moi ky trong [min, max]; min ap cho moi ky tru ky cuoi co mon.
    used = {i: model.new_bool_var(f"used_{i}") for i in sems}
    targets = {index[s]: v for s, v in (scenario.get("semester_targets") or {}).items() if s in index}
    # caps: muc toi da THAT cua tung ky (sau khi noi theo so TC muon). Moi bien phu ben duoi
    # (max_load, over, s_over) lay can tren tu day; neu khong thi phan noi bi chan lai im lang (loi 23/11).
    caps: dict[int, int] = {}
    for i in sems:
        hi = limits[semesters[i - 1]][1]
        if i in targets:  # S1 formulation: duoc lech toi 2 TC so voi so sinh vien muon
            hi = max(hi, targets[i] + 2)
        caps[i] = hi
        model.add(load[i] <= hi)
        for c in planned:
            model.add_implication(x[c, i], used[i])
        if fail_load[i]:
            model.add(used[i] == 1)
        else:
            model.add(sum(x[c, i] for c in planned) >= used[i])
    used_after: dict[int, Any] = {}
    for i in sems:
        later = [used[j] for j in sems if j > i]
        if not later:
            continue
        used_after[i] = model.new_bool_var(f"used_after_{i}")
        model.add_max_equality(used_after[i], later)
        model.add(load[i] >= limits[semesters[i - 1]][0]).only_enforce_if(used_after[i])

    # ======================= Muc mem ======================================
    # S11 (code): ky chinh (tru ky cuoi) thieu so voi muc chung 11 TC.
    base_min = base_credit_limits(fixture)[0]
    deficits = []
    for i, flag in used_after.items():
        if i in summer:
            continue
        short = model.new_int_var(0, base_min, f"deficit_{i}")
        model.add(short >= base_min - load[i]).only_enforce_if(flag)
        deficits.append(short)

    # S8: ky chinh lech khoi khoang dep 15-18 TC; ky cuoi khong tinh phan thieu.
    band = preferred_load(fixture, scenario)
    deviation = []
    if band:
        lo_pref, hi_pref = band
        for i in sems:
            if i in summer:
                continue
            over = model.new_int_var(0, caps[i], f"over_{i}")
            model.add(over >= load[i] - hi_pref)
            deviation.append(over)
            if i in used_after:
                under = model.new_int_var(0, lo_pref, f"under_{i}")
                model.add(under >= lo_pref - load[i]).only_enforce_if(used_after[i])
                deviation.append(under)
    # S10 (code): TC hoc o ky he (tru thuc tap). S7: ky he co hoc lech khoi khoang dep.
    internships = summer_courses(fixture)
    summer_load = sum(credits[c] * var for (c, i), var in x.items() if i in summer and c not in internships)
    s_lo, s_hi = summer_preferred_load(fixture)
    summer_dev = []
    regular = [c for c in planned if c not in internships]
    for i in sorted(summer):
        s_load = sum(credits[c] * x[c, i] for c in regular)
        studied = model.new_bool_var(f"summer_used_{i}")
        for c in regular:
            model.add_implication(x[c, i], studied)
        model.add(sum(x[c, i] for c in regular) >= studied)
        s_over = model.new_int_var(0, caps[i], f"s_over_{i}")
        s_under = model.new_int_var(0, s_lo, f"s_under_{i}")
        model.add(s_over >= s_load - s_hi)
        model.add(s_under >= s_lo * studied - s_load)
        summer_dev += [s_over, s_under]
    # S9: TC mon cap 3+ va do an (khong phai thuc tap) xep vao ky he: he uu tien mon chung, co so.
    summer_specialized_load = sum(credits[c] * var for (c, i), var in x.items()
                                  if i in summer and summer_specialized(fixture, c))

    # S1 (code): ky cuoi co mon (ra truong som). S5: ky nang nhat. S2: tong TC. S4: mon muon hoc.
    last = model.new_int_var(0, n, "last")
    for i in sems:
        model.add(last >= i * used[i])
    total_credits = sum(credits[c] * taken[c] for c in open_courses)
    max_cap = max(caps.values(), default=0)
    max_load = model.new_int_var(0, max_cap, "max_load")
    for i in sems:
        model.add(max_load >= load[i])
    wanted = [c for c in prefs["wanted_courses"] if c not in passed]
    # S1 formulation (code "ST"): lech so TC sinh vien muon o tung ky.
    target_dev = []
    for i, want in targets.items():
        d = model.new_int_var(0, max(want, max_cap) + 2, f"target_dev_{i}")
        model.add(d >= load[i] - want)
        model.add(d >= want - load[i])
        target_dev.append(d)
    # OH (code): xep vao loai ky ma mon chua tung mo (lich su mo lop la mem).
    off_history = []
    if offering_soft(fixture):
        for (c, i), var in x.items():
            terms_ok = offered_terms(fixture, c)
            if (terms_ok is not None and semesters[i - 1][-1] not in terms_ok and pins.get(c) != i
                    and (c, semesters[i - 1]) not in offered_pairs(scenario)):
                off_history.append(var)
    # S12: mon con mo co ky ke hoach giang day nam trong lo trinh nhung khong xep dung ky do.
    # Ky ke hoach da qua thi khong tinh (khong phat sinh vien hoc tre hay hoc som hon).
    plan_targets = [(c, index[t]) for c, t in teaching_plan_targets(fixture).items() if c in taken and t in index]
    # S3: mon doi ky so voi ban truoc.
    prev = [(c, index[s]) for c, s in (previous_plan or {}).items() if s in index]
    terms = {
        "ST": (sum(target_dev), sum(max(w, max_cap) + 2 for w in targets.values())),
        "OH": (sum(off_history), len(off_history)),
        "S1": (last, n),
        "S6": (sum(kn_terms), len(kn_terms)),
        "S4": (sum(1 - done(c) for c in wanted), len(wanted)),
        "S2": (total_credits, sum(credits[c] for c in open_courses)),
        "S5": (max_load, max_cap),
        "S3": (sum((1 - x[c, i]) if (c, i) in x else 1 for c, i in prev), len(prev)),
        "S7": (sum(summer_dev), n * (max_cap + s_lo)),
        "S10": (summer_load, sum(credits[c] for c in planned)),
        "S9": (summer_specialized_load, sum(credits[c] for c in planned)),
        "S8": (sum(deviation), n * (max_cap + (band[0] if band else 0))),
        "S11": (sum(deficits), n * base_min),
        "S12": (sum(1 - x[c, i] for c, i in plan_targets), len(plan_targets)),
    }
    # Muc tieu: cac muc gop thanh mot tong co trong so; trong so muc k = tich (ub_j + 1) cua cac muc
    # thap hon, nen muc cao luon thang muc thap (thu tu tu dien).
    # 07/12: tich trong so co the vuot int64 (CP-SAT bao MODEL_INVALID, truoc day hien thanh TIMEOUT), vd thu tu
    # mac dinh co S3 + S12. Khi do chia thanh nhieu chang: giai chang muc cao, chot gia tri, roi toi uu chang
    # sau. Van dung thu tu tu dien; ca thuong chi mot chang nen ket qua y nhu truoc.
    stages, objective, weight = [], 0, 1
    for name in reversed(preference_order(fixture, scenario)):
        expr, ub = terms[name]
        if weight * (ub + 1) > OBJECTIVE_LIMIT and weight > 1:
            stages.append(objective)
            objective, weight = 0, 1
        objective += weight * expr
        weight *= ub + 1
    stages.append(objective)
    stages.reverse()  # chang muc cao nhat truoc

    solver = cp_model.CpSolver()
    solver.parameters.num_workers = 1  # mot luong de so sanh cong bang va lap lai duoc
    if linearization_level is not None:
        solver.parameters.linearization_level = linearization_level
    started = time.monotonic()
    best, proven = None, True
    for k, stage in enumerate(stages):
        model.minimize(stage)
        solver.parameters.max_time_in_seconds = max(1.0, time_limit - (time.monotonic() - started)) if k else time_limit
        code = solver.solve(model)
        if code == cp_model.INFEASIBLE and best is None:
            return make_result(fixture, scenario, "cp-sat", "UNSAT", None, previous_plan)
        if code not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
            if best is None:
                return make_result(fixture, scenario, "cp-sat", "TIMEOUT", None, previous_plan)
            proven = False
            break
        best = [(c, i) for (c, i), var in x.items() if solver.value(var)]
        proven = proven and code == cp_model.OPTIMAL
        if k + 1 < len(stages):
            model.add(stage <= int(solver.objective_value))
            model.clear_hints()
            for var in x.values():
                model.add_hint(var, solver.value(var))
    takes = best
    status = "OPTIMAL" if proven else "SAT_NOT_PROVEN_OPTIMAL"
    return make_result(fixture, scenario, "cp-sat", status, takes, previous_plan, attempts=sorted(fails.items()))
