"""Kịch bản thử trang Lộ trình bằng dữ liệu JSON bịa, chạy qua đúng hàm mà POST /api/core-plan gọi
(core.build_input → core.solve → core.block_summary). Mỗi kịch bản = một (vài) nút bấm trên trang, in ĐẠT / SAI kèm lý do.

Chạy (trong thư mục Pods):  .venv/Scripts/python tools/kich-ban-lo-trinh.py          (khoảng 1–2 phút)
                            .venv/Scripts/python tools/kich-ban-lo-trinh.py K3 K4    (chỉ chạy vài kịch bản)
Không có dữ liệu thật: sinh viên giả lập theo kế hoạch khuyến nghị của CTĐT KHMT 2023.
"""
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "backend" / "tests"))
from pods import core, core_input as ci  # noqa: E402
from test_core import KHMT, fake_khmt_student  # noqa: E402

FREE = "Tự chọn tự do"
results = []


def course(code):
    c = ci.course_by_code(code)
    return {k: c[k] for k in ("id", "code", "name", "credits")}


def plan(student, dto, current="251"):
    built = core.build_input(KHMT, student, dto, current_semester=current, admission_year=2023)
    t = time.time()
    out = core.solve(built)
    return built, out, core.block_summary(built, dto), time.time() - t


def placed(out):
    return {c["code"]: s["semester_code"] for s in out["semesters"] for c in s["courses"] if not c.get("assumed_fail")}


def free_credits(out):
    return sum(c["credits"] for s in out["semesters"] for c in s["courses"]
               if c["code"].startswith("FREE_") or c.get("block") == FREE)


def check(key, name, buttons, ok, detail):
    results.append((key, name, buttons, ok, detail))
    print(f"[{'ĐẠT' if ok else 'SAI'}] {key} {name}\n      nút: {buttons}\n      {detail}")


def k1():
    """Đúng ca người dùng báo 08/12: rớt môn tự chọn tự do (IM3047, ngoài CTĐT) + rớt môn nhóm C khi nhóm C đang dư."""
    src = ci.load_source(ci.find_curriculum(KHMT), [], {})
    in_groups = {i for g in src["groups"] for i in g["member_course_ids"]}
    st = [{"course": it["course"], "status": "completed"} for it in src["items"]
          if it["recommended_year"] in (1, 2, 3) and it["course"]["id"] not in in_groups]
    for code in ("CO3011", "CO3013", "CO3015", "CO3023", "CO3027", "CO3029",  # nhóm C 18/15 TC → dư 3
                 "CH4079"):                                                  # ngoài CTĐT 3 TC
        st.append({"course": course(code), "status": "completed"})
    for g in src["groups"]:  # nhóm A, B, D: đủ bằng thành viên đầu
        if g["name"].startswith(("Chuyên ngành - nhóm A", "Chuyên ngành - nhóm B", "Quản lý - nhóm D")):
            by = {it["course"]["id"]: it["course"] for it in src["items"]}
            st.append({"course": by[g["member_course_ids"][0]], "status": "completed"})
    st += [{"course": course("IM3047"), "status": "in-progress"}, {"course": course("CO3017"), "status": "in-progress"}]
    _, out_pass, bs_pass, _ = plan(st, {}, "261")
    _, out, bs, sec = plan(st, {"in_progress_results": {"IM3047": "fail", "CO3017": "fail"}}, "261")
    need = bs[FREE]["required_credits"] - bs[FREE]["done_credits"]
    got = free_credits(out)
    check("K1", "Rớt môn tự chọn tự do + môn tự chọn nhóm C", "Môn đang học → Rớt (IM3047, CO3017) → Lưu và giải lại",
          got == need,
          f"Đậu cả hai: TCTD {bs_pass[FREE]['done_credits']}/9, lõi xếp thêm {free_credits(out_pass)} TC. "
          f"Rớt cả hai: TCTD {bs[FREE]['done_credits']}/9 → cần xếp thêm {need} TC; lõi xếp {got} TC ({sec:.0f}s). "
          + ("" if got == need else "LỖI LÕI: cpsat.py H13 cộng phần dư nhóm tự chọn lần 2 (normalize đã trừ)."))


def k2():
    """Rớt môn bắt buộc đang học: học lại ở kỳ sau, môn cần nó làm tiên quyết dời theo."""
    st = fake_khmt_student()
    code = next(sc["course"]["code"] for sc in st if sc["status"] == "in-progress" and sc["course"]["code"] == "CO3001") \
        if any(sc["course"]["code"] == "CO3001" for sc in st) else None
    if code is None:
        st.append({"course": course("CO3001"), "status": "in-progress"})
        code = "CO3001"
    built, out, _, sec = plan(st, {"in_progress_results": {code: "fail"}})
    p = placed(out)
    needs_it = [r["course_code"] for r in built["course_relations"]
                if r["related_course_code"] == code and r["type"] == "prerequisite" and r["course_code"] in p]
    after = all(p[c] > p.get(code, "999") for c in needs_it)
    check("K2", "Rớt môn bắt buộc đang học", f"Môn đang học → Rớt ({code}) → Lưu và giải lại",
          code in p and after,
          f"{code} học lại ở {p.get(code)}; môn cần {code} (tiên quyết): "
          + (", ".join(f"{c}@{p[c]}" for c in needs_it) or "không có trong lộ trình") + f" ({sec:.0f}s)")


def k3():
    """Không mở kỳ này: môn bắt buộc → dời sang kỳ khác (vẫn học), không bỏ."""
    st = fake_khmt_student()
    _, base, _, _ = plan(st, {})
    p0 = placed(base)
    req = next(c["code"] for s in base["semesters"] for c in s["courses"] if c.get("reason") == "required")
    sem = p0[req]
    _, out, _, sec = plan(st, {"not_offered": [{"course_code": req, "semester_code": sem}]})
    p = placed(out)
    check("K3", "Không mở kỳ này: môn bắt buộc", f"Bấm chấm {req} → 'Kỳ này không mở môn này' → Giải lại",
          out["status"] == "OPTIMAL" and req in p and p[req] != sem,
          f"{req}: {sem} → {p.get(req)} ({out['status']}, {sec:.0f}s)")


def k4():
    """Không mở kỳ này: môn tự chọn của một khối → khối vẫn đủ TC (lõi đổi kỳ hoặc đổi sang môn khác trong khối)."""
    st = fake_khmt_student()
    built, base, bs0, _ = plan(st, {})
    blocks = {n for n, b in bs0.items() if not b["any_course"]}
    pick = next((c, s["semester_code"]) for s in base["semesters"] for c in s["courses"]
                if c.get("block") in blocks and not c["code"].startswith("FREE_"))
    c, sem = pick
    _, out, bs, sec = plan(st, {"not_offered": [{"course_code": c["code"], "semester_code": sem}]})
    p = placed(out)
    blk = c["block"]
    planned = sum(x["credits"] for s in out["semesters"] for x in s["courses"] if x.get("block") == blk)
    ok = out["status"] == "OPTIMAL" and p.get(c["code"]) != sem and bs[blk]["done_credits"] + planned >= (bs[blk]["required_credits"] or 0)
    how = "đổi sang kỳ " + p[c["code"]] if c["code"] in p else "bỏ môn này, khối lấy môn khác"
    check("K4", "Không mở kỳ này: môn tự chọn", f"Bấm ô {c['code']} ({blk}) ở {sem} → 'Kỳ này không mở' → Giải lại",
          ok, f"Lõi {how}; khối {blk}: đã đạt {bs[blk]['done_credits']} + xếp {planned} ≥ {bs[blk]['required_credits']} TC ({sec:.0f}s)")


def k5():
    """Khóa kỳ + TC muốn riêng kỳ + học hè + hạn tốt nghiệp: kỳ khóa giữ nguyên, hè có môn, ra trường trước hạn."""
    st = fake_khmt_student()
    _, base, _, _ = plan(st, {})
    first = base["semesters"][0]["semester_code"]
    kept = sorted(c["code"] for c in base["semesters"][0]["courses"])
    summer = next(s for s in core.build_input(KHMT, st, {}, "251", 2023)["semesters"] if s.endswith("3") and s > first)
    dto = {"frozen_semesters": [first], "locked": [{"course_code": c, "semester_code": first} for c in kept],
           "summer_opt_in": [summer], "semester_targets": {summer: 6}, "graduate_by": base["graduation_semester"]}
    _, out, _, sec = plan(st, dto)
    p = placed(out)
    now = sorted(c for c, s in p.items() if s == first)
    in_summer = sum(c["credits"] for s in out["semesters"] if s["semester_code"] == summer for c in s["courses"])
    ok = out["status"] == "OPTIMAL" and now == kept and in_summer > 0 and out["graduation_semester"] <= base["graduation_semester"]
    check("K5", "Khóa kỳ + học hè (muốn 6 TC) + hạn tốt nghiệp",
          f"Cài kỳ {first} → Khóa; Cài kỳ {summer} → học hè, 6 TC; Mục tiêu → hạn {base['graduation_semester']} → Giải lại",
          ok, f"Kỳ khóa {'giữ nguyên' if now == kept else 'BỊ ĐỔI'} ({len(kept)} môn); hè {summer}: {in_summer} TC; "
              f"ra trường {out['graduation_semester']} ({out['status']}, {sec:.0f}s)")


def k6():
    """Thử nếu rớt kỳ này (môn tương lai): lõi xếp học lại ở kỳ sau đó."""
    st = fake_khmt_student()
    _, base, _, _ = plan(st, {})
    c = next(c["code"] for s in base["semesters"][:2] for c in s["courses"] if c.get("reason") == "required")
    sem = placed(base)[c]
    _, out, _, sec = plan(st, {"assumed_fail": [{"course_code": c, "semester_code": sem}]})
    again = [s["semester_code"] for s in out["semesters"] for x in s["courses"] if x["code"] == c and not x.get("assumed_fail")]
    check("K6", "Thử nếu rớt kỳ này (môn tương lai)", f"Bấm chấm {c} ở {sem} → 'Thử nếu rớt kỳ này' → Giải lại",
          bool(again) and again[0] > sem, f"{c} rớt (thử) ở {sem}, học lại ở {again[0] if again else 'KHÔNG XẾP'} ({sec:.0f}s)")


ALL = {"K1": k1, "K2": k2, "K3": k3, "K4": k4, "K5": k5, "K6": k6}

if __name__ == "__main__":
    for key in (sys.argv[1:] or ALL):
        try:
            ALL[key]()
        except Exception as exc:  # một kịch bản hỏng không chặn các kịch bản khác
            check(key, ALL[key].__doc__.split(":")[0], "-", False, f"LỖI CHẠY: {type(exc).__name__}: {exc}")
    print(f"\nTổng: {sum(r[3] for r in results)}/{len(results)} đạt")
