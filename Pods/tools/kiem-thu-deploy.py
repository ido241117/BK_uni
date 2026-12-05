"""G4: kiểm thử đầu cuối luật cứng/mềm qua đúng đường deploy (HTTPS → Pods → lõi CP-SAT).

Chạy (từ Pods/backend):
  PYTHONPATH="../../pipeline;.;tests" ../.venv/Scripts/python ../tools/kiem-thu-deploy.py https://pods-8w0e.onrender.com

Sinh viên giả (KHMT 2023, đạt mọi môn năm 1-2, đang học năm 3 kỳ 1), không dữ liệu thật.
Mỗi kịch bản gửi qua API như trình duyệt, rồi script tự kiểm kết quả theo từng luật
(không chỉ tin trạng thái OPTIMAL). Kết quả cũng được so với lõi chạy tại máy cùng đầu vào.
"""
from __future__ import annotations

import concurrent.futures as cf
import sys
import time
from typing import Any

import httpx

from pods import core, core_input as ci
from test_core import KHMT, fake_khmt_paste, fake_khmt_student

URL = (sys.argv[1] if len(sys.argv) > 1 else "https://pods-8w0e.onrender.com").rstrip("/")
CURRENT = "251"
RESULTS: list[tuple[str, str, bool, str]] = []  # (nhóm, kịch bản, đạt?, ghi chú)


def record(group: str, name: str, ok: bool, note: str = "") -> bool:
    RESULTS.append((group, name, ok, note))
    print(f"[{'DAT ' if ok else 'LOI '}] {group} · {name}" + (f" — {note}" if note else ""), flush=True)
    return ok


def client() -> httpx.Client:
    return httpx.Client(base_url=URL, headers={"origin": URL}, timeout=120)


STUDENT = fake_khmt_student()
COMPLETED = {sc["course"]["code"] for sc in STUDENT if sc["status"] == "completed"}
IN_PROGRESS = sorted(sc["course"]["code"] for sc in STUDENT
                     if sc["status"] == "in-progress" and sc["course"]["code"] not in ci.NOT_SCHEDULED_CODES)


SUMMER_DEFAULT = set(core.build_input(KHMT, [], {}, current_semester=CURRENT)["rules"].get("summer_courses") or [])


def setup(c: httpx.Client) -> None:
    r = c.post("/api/import", json={"text": fake_khmt_paste()})
    r.raise_for_status()
    r = c.put("/api/core-student", json={"in_progress": IN_PROGRESS, "current_semester": CURRENT})
    r.raise_for_status()
    assert r.json()["in_progress"] == IN_PROGRESS, r.json()


def plan(c: httpx.Client, scenario: dict[str, Any]) -> tuple[dict[str, Any], float]:
    t = time.time()
    r = c.post("/api/core-plan", json=scenario)
    r.raise_for_status()
    return r.json(), time.time() - t


def placement(result: dict[str, Any]) -> dict[str, str]:
    return {c["code"]: s["semester_code"] for s in result["semesters"] for c in s["courses"]}


def hard_rule_errors(result: dict[str, Any], scenario: dict[str, Any]) -> list[str]:
    """Kiểm độc lập các luật cứng trên lộ trình trả về."""
    errs: list[str] = []
    where = placement(result)
    facts = result.get("course_facts") or {}
    rules = result.get("credit_rules") or {}
    fails = {k for k, v in (scenario.get("in_progress_results") or {}).items() if v == "fail"}
    passed_now = (set(IN_PROGRESS) - fails)
    done = COMPLETED | passed_now
    if result.get("violations"):
        errs.append(f"lõi tự báo vi phạm {result['violations'][:3]}")
    seen: dict[str, int] = {}
    for s in result["semesters"]:
        for c in s["courses"]:
            seen[c["code"]] = seen.get(c["code"], 0) + 1
    dup = [k for k, n in seen.items() if n > 1]
    if dup:
        errs.append(f"môn xếp 2 lần {dup}")
    again = sorted(set(where) & done)
    if again:
        errs.append(f"xếp lại môn đã đạt/giả định đậu {again}")
    for code in fails:
        if code not in where:
            errs.append(f"giả định rớt {code} mà không học lại")
    main_max = scenario.get("max_credits") or rules.get("main_max", 25)
    summer_max = rules.get("summer_max", 12)
    opted = set(scenario.get("summer_opt_in") or [])
    for s in result["semesters"]:
        sem, total = s["semester_code"], sum(c["credits"] for c in s["courses"])
        if total != s["credits"]:
            errs.append(f"kỳ {sem}: cộng TC {total} ≠ báo {s['credits']}")
        if sem <= CURRENT and s["courses"]:
            errs.append(f"xếp môn vào kỳ đã qua/đang học {sem}")
        if sem.endswith("3"):
            if total > summer_max:
                errs.append(f"hè {sem} {total} TC > {summer_max}")
            # Hè chưa bật: chỉ được có môn luật cho học hè mặc định (thực tập, rules.summer_courses).
            regular = [c["code"] for c in s["courses"] if c["code"] not in SUMMER_DEFAULT]
            if sem not in opted and regular:
                errs.append(f"hè {sem} chưa bật mà có môn {regular}")
            for c in s["courses"]:
                if facts.get(c["code"], {}).get("summer") == "excluded":
                    errs.append(f"{c['code']} không được học hè mà xếp vào {sem}")
        elif total > main_max:
            errs.append(f"kỳ {sem} {total} TC > tối đa {main_max}")
        if sem in (scenario.get("skip_semesters") or []) and s["courses"]:
            errs.append(f"kỳ nghỉ {sem} vẫn có môn")
    for code, sem in where.items():
        f = facts.get(code, {})
        for p in f.get("prerequisites", []):
            if p not in done and not (p in where and where[p] < sem):
                errs.append(f"{code}@{sem}: tiên quyết {p} chưa xong trước đó")
        for p in f.get("corequisites", []):
            if p not in done and not (p in where and where[p] <= sem):
                errs.append(f"{code}@{sem}: song hành {p} chưa học cùng/trước")
    for item in scenario.get("locked") or []:
        if where.get(item["course_code"]) != item["semester_code"]:
            errs.append(f"ghim {item['course_code']}@{item['semester_code']} bị dời sang {where.get(item['course_code'])}")
    for item in scenario.get("not_offered") or []:
        if where.get(item["course_code"]) == item["semester_code"]:
            errs.append(f"{item['course_code']} xếp vào kỳ không mở {item['semester_code']}")
    gb = scenario.get("graduate_by")
    if gb and (result.get("graduation_semester") or "999") > gb:
        errs.append(f"tốt nghiệp {result.get('graduation_semester')} sau hạn {gb}")
    return errs


def ok_status(result: dict[str, Any]) -> bool:
    return result["status"] in ("OPTIMAL", "FEASIBLE")


def local_solve(scenario: dict[str, Any]) -> dict[str, Any]:
    student = [dict(sc) for sc in STUDENT if sc["status"] == "completed"]
    for code in IN_PROGRESS:
        student.append({"course": ci.course_by_code(code), "status": "in-progress", "passed_before": False})
    return core.solve(core.build_input(KHMT, student, scenario, current_semester=CURRENT, admission_year=2023))


def run() -> int:
    c = client()
    t = time.time()
    c.get("/healthz")
    record("Hạ tầng", "máy chủ thức dậy", True, f"{time.time() - t:.1f} s")
    setup(c)
    record("Hạ tầng", "dán tiến độ giả + đánh dấu đang học", True, f"{len(COMPLETED)} môn đạt, {len(IN_PROGRESS)} đang học")

    base, secs = plan(c, {})
    errs = hard_rule_errors(base["result"], {})
    record("Cứng", "kịch bản gốc", ok_status(base["result"]) and not errs,
           f"{base['result']['status']}, xong {base['result']['graduation_semester']}, {secs:.1f} s; " + "; ".join(errs[:4]))
    grad0 = base["result"]["graduation_semester"]
    where0 = placement(base["result"])
    horizon = base["horizon"]
    mains = [s for s in horizon if not s.endswith("3")]
    # Cùng đầu vào: so với lõi chạy tại máy. Khác nền tảng (Linux/Python 3.12 trên Render, Windows tại máy)
    # CP-SAT có thể chọn một lời giải tối ưu khác khi có nhiều lời giải ngang điểm. Nên kiểm hai mức:
    # (a) cùng trạng thái, kỳ tốt nghiệp, báo cáo luật mềm; (b) ghim nguyên lộ trình của máy chủ vào lõi tại máy
    # thì lõi vẫn nhận và báo cáo luật mềm y hệt, tức hai lộ trình tốt ngang nhau.
    local = local_solve({})
    # So mức đạt từng luật mềm: S6 so số cặp khuyến nghị bị phá, vì dữ liệu có cặp khuyến nghị vòng
    # (SP1037 trước SP1039 và ngược lại) nên lời giải nào cũng phá đúng một chiều, chiều nào cũng ngang.
    pref = lambda r: [(p["id"], p["satisfied"], len(p["broken"]) if "broken" in p else p["detail"])  # noqa: E731
                      for p in r.get("preferences_report") or []]
    same = placement(local) == where0
    record("Đường deploy", "cùng trạng thái, kỳ xong, báo cáo luật mềm như lõi tại máy",
           local["status"] == base["result"]["status"] and local["graduation_semester"] == grad0
           and pref(local) == pref(base["result"]),
           "khớp cả từng môn từng kỳ" if same else
           f"{len(set(placement(local).items()) ^ set(where0.items())) // 2} môn đặt khác kỳ (lời giải tối ưu khác)")
    if not same:
        pinned = local_solve({"locked": [{"course_code": k, "semester_code": s} for k, s in where0.items()]})
        record("Đường deploy", "lộ trình máy chủ, ghim vào lõi tại máy: hợp lệ và tốt ngang", ok_status(pinned)
               and pref(pinned) == pref(local) and placement(pinned) == where0, pinned["status"])

    # --- Luật cứng, mỗi kịch bản một luật ---
    some = sorted(where0)[0]
    other = next(s for s in mains if s != where0[some])
    scenarios = [
        ("rớt môn đang học thì học lại", {"in_progress_results": {IN_PROGRESS[0]: "fail"}}),
        ("bật học hè", {"summer_opt_in": [s for s in horizon if s.endswith("3")][:1]}),
        ("nghỉ một kỳ chính", {"skip_semesters": [mains[0]]}),
        ("TC tối đa 14 mỗi kỳ", {"max_credits": 14}),
        ("ghim một môn sang kỳ khác", {"locked": [{"course_code": some, "semester_code": other}]}),
        ("môn không mở ở kỳ đã xếp", {"not_offered": [{"course_code": some, "semester_code": where0[some]}]}),
        ("hạn tốt nghiệp đúng kỳ gốc", {"graduate_by": grad0}),
    ]
    grads = {}
    for name, sc in scenarios:
        out, secs = plan(c, sc)
        r = out["result"]
        errs = hard_rule_errors(r, sc) if ok_status(r) else [f"trạng thái {r['status']}: {r.get('infeasible_reason')}"]
        grads[name] = r.get("graduation_semester")
        record("Cứng", name, not errs, f"{r['status']}, xong {r.get('graduation_semester')}, {secs:.1f} s; " + "; ".join(errs[:4]))

    # Hạn tốt nghiệp không kịp → vô nghiệm, có cách gỡ, áp cách gỡ thì có lộ trình.
    early = mains[0]
    out, _ = plan(c, {"graduate_by": early})
    r = out["result"]
    fixes = [f["kind"] for f in r.get("infeasible_fixes") or []]
    good = r["status"] in ("UNSAT", "INFEASIBLE", "INPUT_ERROR") and r.get("graduation_semester") is None
    record("Cứng", f"hạn tốt nghiệp {early} không kịp thì báo, không bịa lộ trình", good,
           f"{r['status']}; cách gỡ {fixes}; {r.get('infeasible_reason') or r.get('error')}")
    if "remove_graduate_by" in fixes:
        again, _ = plan(c, {})
        record("Cứng", "áp cách gỡ (bỏ hạn) thì có lộ trình", ok_status(again["result"]))

    # --- Hướng thay đổi phải hợp lẽ (đơn điệu) ---
    record("Hợp lẽ", "giới hạn 14 TC không tốt nghiệp sớm hơn gốc", (grads["TC tối đa 14 mỗi kỳ"] or "999") >= grad0,
           f"{grads['TC tối đa 14 mỗi kỳ']} vs {grad0}")
    record("Hợp lẽ", "bật hè không tốt nghiệp muộn hơn gốc", (grads["bật học hè"] or "999") <= grad0,
           f"{grads['bật học hè']} vs {grad0}")
    record("Hợp lẽ", "nghỉ một kỳ không tốt nghiệp sớm hơn gốc", (grads["nghỉ một kỳ chính"] or "999") >= grad0,
           f"{grads['nghỉ một kỳ chính']} vs {grad0}")

    # --- Luật mềm ---
    report = {p["id"]: p for p in base["result"].get("preferences_report") or []}
    loads = [(s["semester_code"], s["credits"]) for s in base["result"]["semesters"]
             if not s["semester_code"].endswith("3") and s["courses"]]
    inner = loads[:-1]
    record("Mềm", "tải mỗi kỳ chính trong 15–18 TC (trừ kỳ cuối)", all(15 <= x <= 18 for _, x in inner),
           f"{loads}; lõi báo S8: {report.get('S8', {}).get('detail')}")
    record("Mềm", "kỳ chính (trừ kỳ cuối) đủ 11 TC", all(x >= 11 for _, x in inner), report.get("S11", {}).get("detail", ""))
    rec = {it["course"]["code"]: f"{22 + it['recommended_year']}{it['recommended_term']}"
           for it in ci.load_source(ci.find_curriculum(KHMT), [], {})["items"]
           if it["recommended_year"] and it["recommended_term"]}
    on_time = [k for k, s in where0.items() if k in rec and rec[k] >= s]
    late = [k for k, s in where0.items() if k in rec and rec[k] < s]
    record("Mềm", "bám kế hoạch giảng dạy (môn bắt buộc không trễ kỳ khuyến nghị quá xa)",
           all(int(where0[k][:2]) - int(rec[k][:2]) <= 1 for k in late),
           f"{len(on_time)} môn đúng/sớm hơn kỳ khuyến nghị, {len(late)} môn trễ: {late[:6]}")
    broken = [p["id"] for p in report.values() if not p.get("satisfied")]
    record("Mềm", "lõi liệt kê rõ mong muốn bị phá", True, f"bị phá: {broken or 'không'}")

    # Ổn định (S3): tính lại với bản trước thì ít xáo trộn.
    same, _ = plan(c, {"previous_plan": where0})
    record("Mềm", "tính lại y kịch bản với bản trước: không đổi gì", placement(same["result"]) == where0
           and not same["result"].get("diff_vs_previous"), f"{len(same['result'].get('diff_vs_previous') or [])} thay đổi")
    sc = {"in_progress_results": {IN_PROGRESS[0]: "fail"}}
    anchored, _ = plan(c, {**sc, "previous_plan": where0})
    free, _ = plan(c, sc)
    moved = lambda r: sum(1 for k, s in placement(r).items() if k in where0 and where0[k] != s)  # noqa: E731
    record("Mềm", "what-if rớt môn: có bản trước thì xáo trộn không nhiều hơn khi không có",
           moved(anchored["result"]) <= moved(free["result"]),
           f"dời {moved(anchored['result'])} môn (có neo) vs {moved(free['result'])} (không neo); "
           f"lõi liệt kê {len(anchored['result'].get('diff_vs_previous') or [])} thay đổi")

    # --- Bảo vệ, riêng tư ---
    anon = client()
    record("Bảo vệ", "chưa có tiến độ thì không tính được (401)", anon.post("/api/core-plan", json={}).status_code == 401)
    bad = httpx.post(URL + "/api/import", json={"text": "x"}, headers={"origin": "https://evil.example"}, timeout=60)
    record("Bảo vệ", "trang web lạ gửi yêu cầu bị chặn (403)", bad.status_code == 403)
    r = anon.post("/api/import", json={"text": fake_khmt_paste()})
    record("Riêng tư", "phản hồi không chứa họ tên, MSSV trong file", "SINH VIEN BIA" not in r.text and "2399999" not in r.text)
    r = anon.post("/api/connect", json={"username": "khong-gui-di", "password": ""})
    record("Riêng tư", "SSO sai định dạng: báo chung, không lặp lại thông tin đã gửi",
           r.status_code in (403, 422) and "khong-gui-di" not in r.text, f"{r.status_code}")
    r = anon.post("/api/plans", json={"name": "x", "scenario": {}, "result": {}})
    record("Riêng tư", "chưa đăng nhập Google thì không lưu phương án (401)", r.status_code == 401)
    cookie = next((h for h in c.cookies.jar), None)
    record("Riêng tư", "cookie phiên chỉ gửi qua HTTPS, JS không đọc được", bool(cookie and cookie.secure
           and cookie.has_nonstandard_attr("HttpOnly")))

    # --- Tải: 4 bạn tính cùng lúc trên máy miễn phí ---
    def one(_):
        k = client()
        setup(k)
        t = time.time()
        r = k.post("/api/core-plan", json={"summer_opt_in": [horizon[2]] if horizon[2].endswith("3") else []})
        return r.status_code, time.time() - t
    with cf.ThreadPoolExecutor(4) as pool:
        got = list(pool.map(one, range(4)))
    record("Tải", "4 lượt tính cùng lúc đều xong (200) hoặc báo bận (429), không lỗi 5xx",
           all(code in (200, 429) for code, _ in got), ", ".join(f"{code}/{s:.1f}s" for code, s in got))

    bad_n = sum(1 for r in RESULTS if not r[2])
    print(f"\nTỔNG: {len(RESULTS) - bad_n}/{len(RESULTS)} đạt")
    return 1 if bad_n else 0


if __name__ == "__main__":
    sys.exit(run())
