"""Bộ gợi ý lộ trình tham lam, chép từ BK_uni nhánh `prod` (10/12/2026).

Nguồn: `Backend/src/planner/greedy/greedy-solver.ts` và `graph.ts` (commit `cb0ed72`), thiết kế ở `PROD.md` mục 4.
Giữ nguyên luật và dạng kết quả; chỉ đổi cú pháp TS sang Python.

Hàm thuần: nhận đúng đầu vào `core_input.build_planner_input` dựng (cùng dạng `buildPlannerInput` của BK_uni),
trả kết quả cùng dạng `PlanResult`. Không đọc database, không ngẫu nhiên: cùng đầu vào thì cùng kết quả.

Vòng lặp (4.1): từ kỳ sau kỳ hiện tại, mỗi kỳ đặt môn ghim trước, rồi lấy lần lượt các môn còn cần, mở khóa được
(4.2) và hợp lệ ở kỳ đó (4.3), theo khóa sắp (4.4), cho tới khi đủ tải (4.5). Khối tự chọn theo 4.6.
"""
from __future__ import annotations

import math
import re
import time
from typing import Any

DEFAULT_FREE_SLOT_CREDITS = 3
FREE_PREFIX = "FREE_"
TERM_LABEL = {"1": "kỳ 1", "2": "kỳ 2", "3": "kỳ hè"}

# Các lựa chọn what-if bộ tham lam chưa làm (4.7): có giá trị thì báo, không áp dụng.
UNSUPPORTED = [("semester_limits", "giới hạn TC riêng từng kỳ"), ("interests", "sở thích")]


# ----------------------------------------------------------------------------------------------------------------
# Đồ thị điều kiện môn (graph.ts, PROD.md 4.2)
# ----------------------------------------------------------------------------------------------------------------

def semester_index(year: int | None, term: int | None) -> int | None:
    """Kỳ khuyến nghị dạng chỉ số liên tục: năm 1 kỳ 1 = 1, năm 1 kỳ 2 = 2, năm 2 kỳ 1 = 3… (bỏ kỳ hè)."""
    return (year - 1) * 2 + term if year and term and term <= 2 else None


def build_edges(relations: list[dict[str, Any]], recommended: dict[str, int | None],
                known: set[str]) -> list[dict[str, str]]:
    """Cạnh `from` (môn điều kiện) → `to` (môn cần nó), bỏ trùng, bỏ cạnh có đầu ngoài `known`;
    cạnh hai chiều cùng loại bỏ một chiều, giữ chiều từ kỳ khuyến nghị sớm sang muộn (như cây môn)."""
    seen: set[tuple[str, str, str]] = set()
    edges: list[dict[str, str]] = []
    for r in relations:
        a, b = r.get("course_code"), r.get("related_course_code")
        if not a or not b or a not in known or b not in known:
            continue
        key = (b, a, r["type"])
        if key in seen:
            continue
        seen.add(key)
        edges.append({"from": b, "to": a, "type": r["type"]})

    def sem(code: str) -> float:
        value = recommended.get(code)
        return 99 if value is None else value

    def reverse(e: dict[str, str]) -> dict[str, str] | None:
        return next((o for o in edges if o is not e and o["type"] == e["type"] and o["from"] == e["to"]
                     and o["to"] == e["from"]), None)

    dropped: set[int] = set()
    # Hai chiều cùng loại (không phải song hành) trước, rồi song hành; mỗi cặp giữ chiều kỳ sớm → kỳ muộn.
    for coreq in (False, True):
        for e in edges:
            if (e["type"] == "corequisite") != coreq or id(e) in dropped:
                continue
            back = reverse(e)
            if back is None or id(back) in dropped:
                continue
            dropped.add(id(back) if sem(e["from"]) <= sem(e["to"]) else id(e))
    return [e for e in edges if id(e) not in dropped]


def satisfied_before(kind: str, passed: bool, attempted: bool) -> bool:
    """Tiên quyết phải đạt; học trước chỉ cần đã học; song hành / khuyến nghị không chặn ở đây."""
    if kind == "prerequisite":
        return passed
    if kind == "prior":
        return passed or attempted
    return True


def chain_depth(edges: list[dict[str, str]]) -> dict[str, int]:
    """Độ dài chuỗi môn phía sau mà mỗi môn mở khóa (tiên quyết, học trước); có vòng thì cắt."""
    out: dict[str, list[str]] = {}
    for e in edges:
        if e["type"] in ("prerequisite", "prior"):
            out.setdefault(e["from"], []).append(e["to"])
    depth: dict[str, int] = {}
    visiting: set[str] = set()

    def visit(code: str) -> int:
        if code in depth:
            return depth[code]
        if code in visiting:
            return -1  # cạnh khép vòng không tính
        visiting.add(code)
        best = 0
        for nxt in out.get(code, []):
            best = max(best, 1 + visit(nxt))
        visiting.discard(code)
        depth[code] = best
        return best

    for code in list(out):
        visit(code)
    return depth


# ----------------------------------------------------------------------------------------------------------------
# Luật phụ
# ----------------------------------------------------------------------------------------------------------------

def course_level(code: str) -> int | None:
    """Cấp độ môn: chữ số thứ 3 của mã `AA9999` (QĐ 285 PL1); mã khác dạng thì None (không chặn)."""
    m = re.fullmatch(r"[A-Z]{2}(\d)\d{3}", code)
    return int(m.group(1)) if m else None


def required_year(level: int) -> int:
    """QĐ 285 Đ15.4: cấp 1 mọi năm; cấp 2 từ năm 2; cấp 3–5 từ năm 3."""
    return 1 if level <= 1 else 2 if level == 2 else 3


def year_by_credits(credits: float, thresholds: list[int]) -> int:
    """Năm học theo TC tích lũy (QĐ 285 Đ24)."""
    return 1 + sum(1 for t in thresholds if credits >= t)


def main_band(rules: dict[str, Any], max_credits: Any) -> tuple[int, int]:
    """Tải mong muốn kỳ chính (4.5): 15–18 TC; `max_credits` thay trần (không vượt trần cứng)."""
    lo, hi = rules["preferred_load"]
    cap = min(max_credits, rules["credits_max"]) if _is_num(max_credits) and max_credits > 0 else hi
    return min(lo, cap), cap


def _is_summer(semester: str) -> bool:
    return semester.endswith("3")


def _is_num(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _non_empty(value: Any) -> bool:
    if value is None or value == "":
        return False
    if isinstance(value, (list, dict)):
        return len(value) > 0
    return True


def _locale_key(text: str) -> str:
    """Như `localeCompare` của JS cho mã môn: dấu `_` đứng trước chữ số (ASCII thì ngược lại)."""
    return text.replace("_", " ")


class _Unit:
    """Một yêu cầu phải lấp. `name` là tên khối gốc: trang Lộ trình tra ô khối theo tên này.
    So sánh theo đối tượng (như TS), không theo giá trị."""
    __slots__ = ("name", "kind", "members", "credits", "count", "after")

    def __init__(self, name: str, kind: str, members: list[str], credits: int | None, count: int | None,
                 after: list["_Unit"]):
        self.name, self.kind, self.members, self.credits, self.count, self.after = (
            name, kind, members, credits, count, after)


# ----------------------------------------------------------------------------------------------------------------
# Bộ giải
# ----------------------------------------------------------------------------------------------------------------

def solve_greedy(data: dict[str, Any], target_specialization: str | None = None) -> dict[str, Any]:
    started = time.perf_counter()
    rules = data["rules"]
    scenario: dict[str, Any] = data.get("scenario") or {}
    student = data["student"]
    current = student["current_semester"]
    cohort = data["curriculum"]["cohort"]
    warnings: list[str] = []
    items: list[dict[str, Any]] = []
    assumptions: list[str] = []

    credits: dict[str, Any] = {c["code"]: c["credits"] for c in data["courses"]}

    def credit_of(code: str) -> int:
        return credits.get(code) or 0

    conditions = set(data["conditions"])

    # ------------------------------ Trạng thái sinh viên ------------------------------
    results = scenario.get("in_progress_results") or {}
    passed: set[str] = set()
    failed: set[str] = set()
    for sc in student["student_courses"]:
        code, status = sc["course_code"], sc["status"]
        if status == "completed":
            passed.add(code)
        elif status == "in-progress":
            (failed if results.get(code) == "fail" else passed).add(code)
        elif status == "failed":
            failed.add(code)
    failed -= passed
    raw_status = {sc["course_code"]: sc["status"] for sc in student["student_courses"]}

    # ------------------------------ Khối (như normalize.py) ------------------------------
    groups = [{**g, "members": list(g["members"])} for g in data["course_groups"]]
    by_name = {g["name"]: g for g in groups}
    # Bước 0: khối sinh viên chọn cho môn: bỏ môn khỏi mọi khối, thêm vào khối được chọn nếu khối có danh sách.
    to_free: set[str] = set()
    in_curriculum = {c["course_code"] for c in data["curriculum_courses"] if c["course_code"] not in conditions}
    for code, name in (student.get("block_overrides") or {}).items():
        target = by_name.get(name)
        if target is None or code not in credits:
            continue
        for g in groups:
            g["members"] = [c for c in g["members"] if c != code]
        if target["pool_scope"] == "listed":
            target["members"].append(code)
            in_curriculum.add(code)
        else:
            to_free.add(code)
    for g in groups:
        g["members"] = [c for c in g["members"] if c not in conditions]
    roots = [g for g in groups if not g.get("parent")]
    children = [g for g in groups if g.get("parent") and g.get("specialization")]

    # Tổng TC chương trình (mẫu số ngưỡng môn tốt nghiệp): bắt buộc + ngưỡng các khối gốc.
    total = sum(sum(credit_of(c) for c in g["members"]) if g["kind"] == "required" else (g.get("required_credits") or 0)
                for g in roots)

    # Chuyên ngành (4.6): mục tiêu của sinh viên; không có thì chuyên ngành nhiều TC đạt + đang học nhất.
    specs = sorted({g["specialization"] for g in children})
    chosen_spec: str | None = None
    if specs:
        target = target_specialization or student.get("target_specialization")
        if target and target in specs:
            chosen_spec = target
        else:
            def taken(spec: str) -> int:
                codes = {c for g in children if g["specialization"] == spec for c in g["members"]}
                return sum(credit_of(c) for c in codes if raw_status.get(c, "") in ("completed", "in-progress"))
            ranked_specs = sorted(((s, taken(s)) for s in specs), key=lambda x: (-x[1], _locale_key(x[0])))
            if ranked_specs[0][1] > 0:
                chosen_spec = ranked_specs[0][0]
                assumptions.append(f"Chuyên ngành {chosen_spec}: bạn chưa chọn chuyên ngành mục tiêu, lộ trình theo "
                                   f"chuyên ngành có nhiều tín chỉ đã học nhất ({ranked_specs[0][1]} TC).")
            else:
                parents = ", ".join(dict.fromkeys(g["parent"] for g in children))
                warnings.append(f"Bạn chưa chọn chuyên ngành và chưa học môn chuyên ngành nào, nên lộ trình lấp khối "
                                f"{parents} bằng môn bất kỳ trong khối. Hãy chọn chuyên ngành mục tiêu "
                                f"({', '.join(specs)}) để gợi ý đúng hướng hơn.")

    # Yêu cầu phải lấp, theo thứ tự khối của đầu vào.
    units: list[_Unit] = []
    free_slots: list[dict[str, Any]] = []
    free_groups = [g for g in roots if g["pool_scope"] == "any"]
    # Tự chọn tự do (H13, như normalize.py bước 3): trừ phần học vượt khối tự chọn, môn đã đạt ngoài chương trình,
    # môn sinh viên gõ vào ô tự chọn tự do; phần còn lại thành ô `FREE_k_j`.
    excess = sum(max(0, sum(credit_of(c) for c in g["members"] if c in passed) - (g.get("required_credits") or 0))
                 for g in roots if g["kind"] == "elective" and g["pool_scope"] == "listed" and g.get("required_credits"))
    outside = sum(credit_of(c) for c in passed
                  if c not in conditions and (c not in in_curriculum or c in to_free))
    planned_free = sorted({c for c in student.get("free_choices") or []
                           if c in credits and c not in in_curriculum and c not in passed})
    planned_free_credits = sum(credit_of(c) for c in planned_free)
    for index, g in enumerate(roots):
        if g["pool_scope"] == "any":
            need = g.get("required_credits") or 0
            per = g.get("pool_course_credits") or DEFAULT_FREE_SLOT_CREDITS
            used_excess = min(excess, need)
            excess -= used_excess
            used_outside = min(outside, need - used_excess)
            outside -= used_outside
            used_planned = min(planned_free_credits, need - used_excess - used_outside)
            planned_free_credits -= used_planned
            left = max(0, need - used_excess - used_outside - used_planned)
            codes = []
            for j in range(1, math.ceil(left / per) + 1):
                code = f"{FREE_PREFIX}{index + 1}_{j}"
                codes.append(code)
                credits[code] = per
                free_slots.append({"code": code, "credits": per, "group": g["name"]})
            units.append(_Unit(g["name"], "free", codes, None, None, []))
            continue
        if g["kind"] == "required":
            units.append(_Unit(g["name"], "required", g["members"], None, None, []))
            continue
        own = [c for c in children if c["parent"] == g["name"] and c["specialization"] == chosen_spec] if chosen_spec else []
        child_units = [_Unit(g["name"], "required" if c["kind"] == "required" else "elective", c["members"],
                             c.get("required_credits"), c.get("required_count"), []) for c in own]
        units.extend(child_units)
        units.append(_Unit(g["name"], "elective", g["members"], g.get("required_credits"), g.get("required_count"),
                           child_units))
    free_name = free_groups[0]["name"] if free_groups else None

    # ------------------------------ Đồ thị, khóa sắp ------------------------------
    recommended = {c["course_code"]: (c.get("recommended_year"), c.get("recommended_term"))
                   for c in data["curriculum_courses"]}
    known = in_curriculum | set(planned_free)
    edges = build_edges(data["course_relations"],
                        {code: semester_index(y, t) for code, (y, t) in recommended.items()}, known)
    incoming: dict[str, list[dict[str, str]]] = {}
    for e in edges:
        incoming.setdefault(e["to"], []).append(e)
    depth = chain_depth(edges)

    def period(code: str) -> float | None:
        """Kỳ khuyến nghị dạng chỉ số (hè = giữa kỳ 2 và kỳ 1 năm sau); không có thì `(L, 1)` theo cấp độ."""
        y, t = recommended.get(code, (None, None))
        if y and t:
            return (y - 1) * 2 + (2.5 if t >= 3 else t)
        level = course_level(code)
        return (level - 1) * 2 + 1 if level else None

    def derived(code: str) -> int:
        """Cùng chỉ số kỳ: môn có kỳ khuyến nghị thật đứng trước môn chỉ có kỳ suy từ cấp độ."""
        y, t = recommended.get(code, (None, None))
        return 0 if y and t else 1

    def semester_position(semester: str) -> float:
        year = int(semester[:2]) - (cohort % 100) + 1
        term = int(semester[2])
        return (year - 1) * 2 + (2.5 if term == 3 else term)

    # ------------------------------ Luật cứng mỗi kỳ (4.3) ------------------------------
    thresholds = rules.get("graduation_thresholds") or {}
    grad_need: dict[str, int] = {}
    for kind, codes in (data.get("graduation_courses") or {}).items():
        if not thresholds.get(kind) or not total:
            continue
        for code in codes:
            grad_need[code] = math.ceil(thresholds[kind] * total - 1e-9)
    summer_on = set(scenario["summer_opt_in"]) if isinstance(scenario.get("summer_opt_in"), list) else set()
    summer_history = set(data["summer_history"])
    summer_courses = set(rules.get("summer_courses") or [])
    summer_excluded = set(data["summer_excluded"])
    offering: dict[str, list[str]] = data["offering_history"]
    opened: dict[str, list[str]] = data["opened_semesters"]
    known_semesters = {s for v in opened.values() for s in v}
    year_thresholds = rules.get("year_by_credits") or []

    # ------------------------------ Kịch bản what-if (4.7) ------------------------------
    plan_semesters = [s for s in data["semesters"] if s > current]

    def items_of(key: str) -> list[dict[str, str]]:
        raw = scenario.get(key)
        return [x for x in (raw if isinstance(raw, list) else [])
                if isinstance(x, dict) and isinstance(x.get("course_code"), str)
                and isinstance(x.get("semester_code"), str)]

    def strings_of(value: Any) -> list[str]:
        return [x for x in value if isinstance(x, str)] if isinstance(value, list) else []

    not_offered = {(x["course_code"], x["semester_code"]) for x in items_of("not_offered")}
    offered = {(x["course_code"], x["semester_code"]) for x in items_of("offered")}
    skipped = list(dict.fromkeys(strings_of(scenario.get("skip_semesters"))))
    skipped_set = set(skipped)
    frozen = list(dict.fromkeys(strings_of(scenario.get("frozen_semesters"))))
    frozen_set = set(frozen)
    targets: dict[str, int] = {}
    raw_targets = scenario.get("semester_targets")
    for s, v in (raw_targets.items() if isinstance(raw_targets, dict) else []):
        if _is_num(v) and float(v).is_integer() and v > 0:
            targets[s] = int(v)
    graduate_by = scenario.get("graduate_by")
    graduate_by = graduate_by if isinstance(graduate_by, str) and re.fullmatch(r"\d{2}[123]", graduate_by) else None
    max_credits = scenario.get("max_credits")
    max_credits = max_credits if _is_num(max_credits) and max_credits > 0 else None
    prefs = scenario.get("preferences") if isinstance(scenario.get("preferences"), dict) else {}
    wanted = list(dict.fromkeys(strings_of(prefs.get("wanted_courses"))))
    wanted_set = set(wanted)
    # Ưu tiên của trang Lộ trình (S1 ra trường sớm, S8 kỳ chính 15–18 TC, S2 không học dư): bật khi có trong `order`
    # (không gửi `order` = bật hết) và không nằm trong `disabled`.
    pref_order = strings_of(prefs.get("order")) if isinstance(prefs.get("order"), list) else None
    disabled = set(strings_of(prefs.get("disabled")))

    def pref_on(pid: str) -> bool:
        return pid not in disabled and (pref_order is None or pid in pref_order)

    # Thử rớt: môn học ở kỳ X và rớt, tính vào tải kỳ X, học lại từ kỳ sau.
    fail_at: dict[str, str] = {}
    for x in items_of("assumed_fail"):
        code = x["course_code"]
        if code not in credits or code in conditions or code in passed or code.startswith(FREE_PREFIX):
            warnings.append(f"Không thử rớt được {code}: môn đã đạt hoặc không có trong chương trình.")
            continue
        if x["semester_code"] not in plan_semesters:
            warnings.append(f"Không thử rớt được {code} ở kỳ {x['semester_code']}: kỳ này không nằm trong các kỳ còn lại.")
            continue
        fail_at.setdefault(code, x["semester_code"])

    # ------------------------------ Ghim ------------------------------
    pin_at: dict[str, str] = {}
    for pin in items_of("locked"):
        code = pin["course_code"]
        # Khóa kỳ chụp cả ô tự chọn tự do; lần giải này cần ít ô hơn thì bỏ ghim ô không còn.
        if code.startswith(FREE_PREFIX) and code not in credits:
            continue
        if code not in credits or code in conditions:
            warnings.append(f"Không ghim được {code}: môn không có trong chương trình hoặc là điều kiện tốt nghiệp.")
            continue
        if pin["semester_code"] not in plan_semesters:
            warnings.append(f"Không ghim được {code} vào kỳ {pin['semester_code']}: kỳ này không nằm trong các kỳ còn lại.")
            continue
        if code in pin_at:
            continue
        # Ghim trùng hoặc trước kỳ thử rớt: chính là lần học rớt, lần học lại phải sau kỳ đó.
        fail = fail_at.get(code)
        if fail and pin["semester_code"] <= fail:
            continue
        pin_at[code] = pin["semester_code"]

    def band_for(semester: str, push: bool) -> tuple[int, int]:
        """Tải muốn của kỳ: TC muốn riêng kỳ > hạn tốt nghiệp (dồn tải) > ưu tiên S8 / S1 > mặc định 15–18 TC."""
        summer = _is_summer(semester)
        hard = rules["summer_credits_max"] if summer else rules["credits_max"]
        target = targets.get(semester)
        if target:
            return min(target, hard), min(target, hard)
        if summer:
            return rules["summer_preferred_load"][0], min(rules["summer_preferred_load"][1], hard)
        cap = min(max_credits, hard) if max_credits else hard
        if (push and graduate_by and semester <= graduate_by) or (not pref_on("S8") and pref_on("S1")):
            return cap, cap
        band = main_band(rules, max_credits)
        if not pref_on("S8"):
            return min(rules["credits_min"], band[1]), band[1]
        return band

    # ------------------------------ Xếp ------------------------------
    units_of: dict[str, list[_Unit]] = {}
    for u in units:
        for c in u.members:
            units_of.setdefault(c, []).append(u)
    candidates_pool = sorted(units_of)

    def run(push: bool) -> dict[str, Any]:
        """Một lượt xếp. `push`: dồn tải tới trần ở các kỳ chính tới hạn tốt nghiệp."""
        failed_now = set(failed)
        reserved = dict(pin_at)
        pins: dict[str, list[str]] = {}
        for code, s in pin_at.items():
            pins.setdefault(s, []).append(code)
        placed_at: dict[str, str] = {}
        tried: dict[str, str] = {}
        block_of: dict[str, str | None] = {}

        def has(code: str) -> bool:
            return code in passed or code in placed_at or code in reserved

        def need(u: _Unit) -> int:
            if u.kind != "elective":
                return sum(1 for c in u.members if not has(c))
            if u.credits:
                return max(0, u.credits - sum(credit_of(c) for c in u.members if has(c)))
            if u.count:
                return max(0, u.count - sum(1 for c in u.members if has(c)))
            return 0

        def is_open(u: _Unit) -> bool:
            return need(u) > 0 and all(need(a) == 0 for a in u.after)

        def needed(code: str) -> bool:
            return not has(code) and any(is_open(u) for u in units_of.get(code, []))

        def complete() -> bool:
            return all(need(u) == 0 for u in units)

        def set_block(code: str) -> None:
            if code in block_of:
                return
            own = units_of.get(code, [])
            unit = next((u for u in own if is_open(u)), own[0] if own else None)
            block_of[code] = unit.name if unit is not None and unit.kind != "required" else None

        out: list[dict[str, Any]] = []
        acc = sum(credit_of(c) for c in passed if c not in conditions)
        empty_mains = 0

        for semester in plan_semesters:
            summer = _is_summer(semester)
            pinned = pins.get(semester, [])
            fails = sorted(c for c, s in fail_at.items() if s == semester)
            pending = any(s >= semester for s in [*reserved.values(), *fail_at.values()])
            if complete() and not pending:
                break
            off = semester not in summer_on if summer else semester in skipped_set
            if off and not pinned and not fails:
                continue

            year = year_by_credits(acc, year_thresholds)
            position = semester_position(semester)
            here: set[str] = set()

            def passed_before(code: str) -> bool:
                return code in passed or (code in placed_at and code not in here)

            def attempted_before(code: str) -> bool:
                return passed_before(code) or code in failed_now

            def eligible(code: str) -> bool:
                if code in conditions or code in reserved:
                    return False
                if (code, semester) in not_offered:
                    return False
                # Môn thử rớt: tới hết kỳ thử rớt mới được xếp lần học lại.
                fail = fail_at.get(code)
                if fail and fail >= semester:
                    return False
                if code.startswith(FREE_PREFIX):
                    return True
                # Sinh viên báo "kỳ này có mở": bỏ qua lịch sử mở lớp (vẫn giữ luật đồ án không học hè).
                told = (code, semester) in offered
                if summer and (code in summer_excluded
                               or (not told and not (code in summer_history or code in summer_courses))):
                    return False
                terms = offering.get(code)
                if not told and terms is not None and semester[2] not in terms:
                    return False
                if not told and semester in known_semesters and semester not in opened.get(code, []):
                    return False
                level = course_level(code)
                if level is not None and year < required_year(level):
                    return False
                if grad_need.get(code, 0) > acc:
                    return False
                return all(satisfied_before(e["type"], passed_before(e["from"]), attempted_before(e["from"]))
                           for e in incoming.get(code, []))

            def bundle_for(code: str) -> list[str] | None:
                """Môn cùng các môn song hành chưa học phải kéo theo vào kỳ này; None nếu có môn song hành
                không xếp được."""
                bundle = [code]
                stack = [code]
                while stack:
                    x = stack.pop()
                    for e in incoming.get(x, []):
                        if e["type"] != "corequisite":
                            continue
                        y = e["from"]
                        if passed_before(y) or y in here or y in bundle or y in conditions:
                            continue
                        if not eligible(y):
                            return None
                        bundle.append(y)
                        stack.append(y)
                return bundle

            def place(code: str) -> None:
                here.add(code)
                placed_at[code] = semester
                set_block(code)

            for code in pinned:
                reserved.pop(code, None)
                place(code)
            for code in fails:
                set_block(code)
            load = sum(credit_of(c) for c in [*here, *fails])
            # Kỳ nghỉ / hè chưa bật chỉ giữ môn ghim; kỳ khóa giữ nguyên môn đã ghim, không thêm môn.
            if not off and semester not in frozen_set:
                lo, hi = band_for(semester, push)

                def key(code: str) -> tuple:
                    p = period(code)
                    late = code in failed_now or (p is not None and p < position)
                    return (0 if late else 1, 0 if code in wanted_set else 1, math.inf if p is None else p,
                            derived(code), -depth.get(code, 0), -credit_of(code), _locale_key(code))

                ranked = sorted((c for c in candidates_pool if needed(c) and eligible(c)), key=key)
                for code in ranked:
                    if load >= lo:
                        break
                    if code in here or not needed(code):
                        continue
                    bundle = bundle_for(code)
                    if bundle is None:
                        continue
                    add = sum(credit_of(c) for c in bundle)
                    if load + add > hi:
                        continue
                    for c in bundle:
                        place(c)
                    load += add

            if not here and not fails:
                if not summer and semester not in frozen_set:
                    empty_mains += 1
                    if empty_mains >= 2:
                        break
                continue
            empty_mains = 0
            acc += sum(credit_of(c) for c in here if c not in passed)

            def card(code: str, attempt: bool) -> dict[str, Any]:
                block = block_of.get(code)
                locked = attempt or code in pinned
                free = code.startswith(FREE_PREFIX) or code in planned_free
                if code in failed_now:
                    reason = "retake"
                elif free:
                    reason = "free_elective"
                elif any(u.kind == "elective" and u.name == block for u in units_of.get(code, [])):
                    reason = "elective"
                else:
                    reason = "required"
                course = {"code": code, "credits": credit_of(code), "reason": reason, "locked": locked,
                          "block": free_name if free else block, "slot": not locked and (free or block is not None)}
                if attempt:
                    course["assumed_fail"] = True
                return course

            out.append({
                "semester_code": semester,
                "credits": load,
                "courses": sorted([*(card(c, False) for c in here), *(card(c, True) for c in fails)],
                                  key=lambda c: c["code"]),
            })
            for code in fails:
                failed_now.add(code)
                tried[code] = semester
        return {"out": out, "placed_at": placed_at, "reserved": reserved, "tried": tried, "need": need, "has": has}

    def unfinished(r: dict[str, Any]) -> int:
        return sum(1 for u in units if r["need"](u) > 0) + len(r["reserved"])

    def end_of(r: dict[str, Any]) -> str:
        return r["out"][-1]["semester_code"] if r["out"] else current

    plan = run(False)
    # Hạn tốt nghiệp: trễ hạn thì giải lại, dồn tải tới trần ở các kỳ chính tới hạn; chỉ nhận nếu xong sớm hơn.
    if graduate_by and end_of(plan) > graduate_by:
        alt = run(True)
        if unfinished(alt) <= unfinished(plan) and end_of(alt) < end_of(plan):
            plan = alt
    out_semesters: list[dict[str, Any]] = plan["out"]
    placed_at: dict[str, str] = plan["placed_at"]
    reserved: dict[str, str] = plan["reserved"]
    tried: dict[str, str] = plan["tried"]
    need = plan["need"]
    has = plan["has"]

    # ------------------------------ Cảnh báo ------------------------------
    for k, label in UNSUPPORTED:
        if _non_empty(scenario.get(k)):
            warnings.append(f'Bộ gợi ý tham lam chưa hỗ trợ "{label}"; lựa chọn này chưa được áp dụng.')

    for code in reserved:
        warnings.append(f"Chưa xếp được môn ghim {code}.")
    missing: list[str] = []
    for u in units:
        left = need(u)
        # Khối cha còn chờ khối con chuyên ngành: khối con đã báo thiếu, không báo trùng.
        waiting = any(need(a) > 0 for a in u.after)
        if not left or waiting:
            continue
        if u.kind == "elective":
            missing.append(f'khối "{u.name}" còn thiếu {left} {"TC" if u.credits else "môn"}')
        else:
            missing.extend(f"ô tự chọn tự do {c}" if c.startswith(FREE_PREFIX) else c
                           for c in u.members if not has(c))
    if missing:
        warnings.append(f"Chưa xếp được trong các kỳ còn lại: {', '.join(dict.fromkeys(missing))}. "
                        "Môn có thể đang chờ môn tiên quyết, chưa đủ tín chỉ tích lũy, hoặc không mở ở loại kỳ phù hợp.")
    mains = [s for s in out_semesters if not _is_summer(s["semester_code"])]
    last = out_semesters[-1]["semester_code"] if out_semesters else None
    for s in mains:
        sc = s["semester_code"]
        if (sc != last and s["credits"] < rules["credits_min"] and sc not in skipped_set and sc not in frozen_set
                and sc not in targets):
            text = f"Kỳ {sc} chỉ {s['credits']} TC, dưới mức tối thiểu {rules['credits_min']} TC của kỳ chính."
            warnings.append(text)
            items.append({"kind": "low_credits", "semester": sc, "rule": "QĐ 285", "text": text,
                          "message": f"Kỳ này hơi nhẹ ({s['credits']} TC): chưa đủ môn mở khóa được để đạt "
                                     f"{rules['credits_min']} TC."})
    for s in out_semesters:
        mx = rules["summer_credits_max"] if _is_summer(s["semester_code"]) else rules["credits_max"]
        if s["credits"] > mx:
            text = f"Kỳ {s['semester_code']} có {s['credits']} TC (vượt {mx} TC) do các môn ghim."
            warnings.append(text)
            items.append({"kind": "limit", "semester": s["semester_code"], "rule": "QĐ 285", "text": text,
                          "message": f"Môn ghim làm kỳ này vượt {mx} TC."})
    # Môn ghim vào kỳ chưa từng mở: báo trên thẻ môn, kèm nút "Kỳ này có mở" để sinh viên xác nhận.
    for code, s in pin_at.items():
        if placed_at.get(code) != s or (code, s) in offered or code.startswith(FREE_PREFIX):
            continue
        terms = offering.get(code)
        note = None
        if _is_summer(s) and not (code in summer_history or code in summer_courses):
            note = "chưa từng mở hè"
        elif terms is not None and s[2] not in terms:
            note = f"chưa từng mở {TERM_LABEL[s[2]]}"
        if not note:
            continue
        text = f"{code} ghim vào kỳ {s} nhưng {note}."
        warnings.append(text)
        items.append({"kind": "offering", "course": code, "semester": s, "rule": None, "text": text,
                      "message": note, "confirm": "offered"})

    # ------------------------------ Yêu cầu của sinh viên ------------------------------
    end = last or current
    finished = not missing and not reserved

    def at(code: str) -> str | None:
        return placed_at.get(code)

    def load_of(s: str) -> int:
        return next((x["credits"] for x in out_semesters if x["semester_code"] == s), 0)

    requests: list[dict[str, str]] = []
    for code, s in pin_at.items():
        warned = any(w.get("course") == code and w.get("semester") == s for w in items)
        requests.append({"kind": "pin", "item": f"{code} → {s}", "detail": "đã xếp đúng kỳ",
                         "status": "warning" if warned else "met"} if at(code) == s
                        else {"kind": "pin", "item": f"{code} → {s}", "detail": "chưa xếp được", "status": "unmet"})
    for s, t in targets.items():
        hard = rules["summer_credits_max"] if _is_summer(s) else rules["credits_max"]
        off = s not in summer_on if _is_summer(s) else s in skipped_set
        ld = load_of(s)
        if off:
            requests.append({"kind": "target", "item": s, "detail": "kỳ này đang nghỉ / chưa bật học hè", "status": "unmet"})
        elif s > end:
            requests.append({"kind": "target", "item": s, "detail": "lộ trình xong trước kỳ này", "status": "warning"})
        else:
            detail = (f"{ld} TC (trần {hard} TC)" if t > hard
                      else f"{ld}/{t} TC{', không đủ môn cần học và mở khóa được' if ld < t else ''}")
            requests.append({"kind": "target", "item": s, "detail": detail,
                             "status": "met" if ld == t else "partial" if ld > 0 else "unmet"})
    for s in skipped:
        ld = load_of(s)
        requests.append({"kind": "skip", "item": s, "detail": f"vẫn có {ld} TC môn ghim / thử rớt" if ld else "không xếp môn",
                         "status": "warning" if ld else "met"})
    for s in frozen:
        requests.append({"kind": "frozen", "item": s, "detail": f"giữ {load_of(s)} TC đã ghim, không thêm môn", "status": "met"})
    for code in wanted:
        s = at(code)
        if code in passed:
            requests.append({"kind": "wanted", "item": code, "detail": "đã đạt", "status": "met"})
        elif s:
            requests.append({"kind": "wanted", "item": code, "detail": f"xếp ở {s}", "status": "met"})
        else:
            requests.append({"kind": "wanted", "item": code, "status": "unmet", "detail":
                             "khối của môn đã đủ hoặc môn chưa đủ điều kiện học" if code in units_of
                             else 'môn không thuộc khối nào của chương trình; thêm bằng "+ Thêm môn" ở một kỳ'})
    if graduate_by:
        ok = finished and end <= graduate_by
        requests.append({"kind": "graduate_by", "item": graduate_by, "status": "met" if ok else "unmet",
                         "detail": f"dự kiến xong {end}" if finished else "còn môn chưa xếp được"})
        if not ok:
            warnings.append(f"Chưa kịp xong trước kỳ {graduate_by} (dự kiến {end}), kể cả khi dồn tải tới trần. "
                            "Thử bật học hè hoặc nâng trần TC.")
    for x in items_of("not_offered"):
        s = at(x["course_code"])
        requests.append({"kind": "not_offered", "item": f"{x['course_code']} ở {x['semester_code']}",
                         "detail": "vẫn xếp vì môn ghim vào kỳ này" if s == x["semester_code"]
                         else f"xếp sang {s}" if s else "không xếp vào kỳ này",
                         "status": "warning" if s == x["semester_code"] else "met"})
    for code, s in fail_at.items():
        try_at = tried.get(code)
        again = at(code)
        requests.append({"kind": "assumed_fail", "item": f"{code} ở {s}",
                         "detail": "lộ trình chưa tới kỳ này" if not try_at
                         else f"học lại ở {again}" if again else "chưa xếp được lần học lại",
                         "status": "met" if try_at and again else "partial" if try_at else "unmet"})
    for x in items_of("offered"):
        requests.append({"kind": "offered", "item": f"{x['course_code']} ở {x['semester_code']}", "status": "met",
                         "detail": "đã xếp vào kỳ này" if at(x["course_code"]) == x["semester_code"]
                         else "cho phép xếp vào kỳ này"})

    # ------------------------------ Ưu tiên mềm ------------------------------
    preferences_report: list[dict[str, Any]] = []
    if pref_on("S1"):
        preferences_report.append({"id": "S1", "satisfied": finished,
                                   "detail": f"dự kiến xong {end}" if finished else "còn môn chưa xếp được"})
    if pref_on("S8"):
        lo, hi = rules["preferred_load"]
        outside_band = [s for s in mains if s["semester_code"] != last and s["semester_code"] not in targets
                        and s["semester_code"] not in skipped_set and s["semester_code"] not in frozen_set
                        and (s["credits"] < lo or s["credits"] > hi)]
        preferences_report.append({"id": "S8", "satisfied": not outside_band, "detail":
                                   f"{len(outside_band)} kỳ chính ngoài {lo}–{hi} TC: "
                                   + ", ".join(f"{s['semester_code']} ({s['credits']} TC)" for s in outside_band)
                                   if outside_band else f"các kỳ chính trong {lo}–{hi} TC"})
    if pref_on("S2"):
        preferences_report.append({"id": "S2", "satisfied": True, "detail": "chỉ xếp đủ TC các khối còn thiếu"})
    if wanted:
        got = [c for c in wanted if c in passed or at(c)]
        preferences_report.append({"id": "S4", "satisfied": len(got) == len(wanted),
                                   "detail": f"{len(got)}/{len(wanted)} môn đã xếp"})

    # ------------------------------ So với lộ trình trước ------------------------------
    diff: list[str] = []
    previous = data.get("previous_plan")
    if isinstance(previous, dict):
        now: dict[str, str] = {}
        for s in out_semesters:
            for c in s["courses"]:
                if not c.get("assumed_fail"):
                    now[c["code"]] = s["semester_code"]
        for code in sorted(now):
            before = previous.get(code)
            if not before:
                diff.append(f"Thêm {code} ({now[code]})")
            elif before != now[code]:
                diff.append(f"{code}: {before} → {now[code]}")
        for code in sorted(previous):
            if code not in now:
                diff.append(f"Bỏ {code} ({previous[code]})")

    return {
        "status": "SAT_NOT_PROVEN_OPTIMAL" if missing or reserved else "OPTIMAL",
        "solver": "greedy",
        "solve_ms": round((time.perf_counter() - started) * 1000),
        "semesters": out_semesters,
        "graduation_semester": end,
        "violations": [],
        "warnings": warnings,
        "warning_items": items,
        "assumptions": assumptions,
        "requests": requests,
        "preferences_report": preferences_report,
        "diff_vs_previous": diff,
        "course_facts": _course_facts(data, passed, conditions, [f["code"] for f in free_slots]),
        "credit_rules": {"main_max": rules["credits_max"], "summer_max": rules["summer_credits_max"]},
    }


def _course_facts(data: dict[str, Any], passed: set[str], conditions: set[str],
                  free_codes: list[str]) -> dict[str, dict[str, Any]]:
    """Dữ liệu để trang Lộ trình tự tô kỳ được / không được khi sinh viên kéo môn: môn chưa đạt của chương trình
    và ô tự chọn tự do."""
    internships = set(data["rules"].get("summer_courses") or [])
    excluded = set(data["summer_excluded"])
    history = set(data["summer_history"])
    offering = data["offering_history"]
    codes = sorted({c["course_code"] for c in data["curriculum_courses"]} | set(free_codes))
    out: dict[str, dict[str, Any]] = {}
    for code in codes:
        if code in conditions or code in passed:
            continue
        rels = [r for r in data["course_relations"] if r["course_code"] == code and r.get("related_course_code")
                and r["related_course_code"] not in passed and r["related_course_code"] not in conditions]

        def pick(kind: str) -> list[str]:
            return sorted({r["related_course_code"] for r in rels if r["type"] == kind})

        out[code] = {
            "prerequisites": pick("prerequisite"),
            "corequisites": pick("corequisite"),
            "recommended": pick("recommended"),
            "summer": "internship" if code in internships else "excluded" if code in excluded
            else "history" if code in history or code.startswith(FREE_PREFIX) else "no_history",
            "terms": sorted(offering[code]) if code in offering else None,
        }
    return out
