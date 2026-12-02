"""Demo what-if từng bước: "nếu em rớt CS201 thì lộ trình đổi thế nào?"

Chạy từng bước (từ thư mục pipeline):

    .venv\\Scripts\\python.exe -m planner.examples.demo_whatif 1

Bước 1 → 5 nối nhau qua các file JSON trong pipeline/.run/demo/ nên chạy theo thứ tự.
Mỗi bước gọi đúng cổng hộp đen mà backend gọi (planner.cli.run), không gọi vào ruột solver.
Dữ liệu: chương trình đồ chơi TOY (14 môn), sinh viên giả lập, không có dữ liệu thật.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from planner.cli import run
from planner.model.input import TOY, load_fixture

OUT = Path(__file__).resolve().parents[2] / ".run" / "demo"
STATUS_VI = {"completed": "đã đạt", "failed": "đã rớt", "in-progress": "đang học"}


def save(name: str, data: dict) -> Path:
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / name
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    return path


def load(name: str) -> dict:
    path = OUT / name
    if not path.exists():
        sys.exit(f"Chưa có {path.name}: chạy bước trước đó trước.")
    return json.loads(path.read_text(encoding="utf-8"))


def show_plan(out: dict) -> None:
    print(f"  Trạng thái: {out['status']}   Ra trường: kỳ {out['graduation_semester']}")
    for s in out["semesters"]:
        courses = ", ".join(f"{c['code']}({c['reason']})" for c in s["courses"])
        print(f"  Kỳ {s['semester_code']} [{s['credits']:>2} TC]: {courses}")


def step1() -> None:
    """Đầu vào: tiến độ sinh viên + chương trình, gói thành một cục JSON."""
    fixture = load_fixture(TOY)
    fixture.pop("scenarios")
    path = save("1-dau-vao-goc.json", fixture)
    print("BƯỚC 1 — Đầu vào (giống thứ backend gom từ Postgres + file myBK)\n")
    print(f"  Chương trình: {fixture['curriculum']['code']}, {len(fixture['courses'])} môn, "
          f"tối đa {fixture['curriculum']['max_semester_credits']} TC/kỳ")
    print(f"  Kỳ hiện tại: {fixture['student']['current_semester']}")
    for sc in fixture["student"]["student_courses"]:
        print(f"    {sc['course_code']:6} {STATUS_VI.get(sc['status'], sc['status'])}")
    print("\n  Quan hệ tiên quyết liên quan tới CS201:")
    for r in fixture["course_relations"]:
        if "CS201" in (r["course_code"], r["related_course_code"]) or r["course_code"] == "CS401":
            print(f"    {r['course_code']} cần {r['related_course_code']} ({r['type']})")
    print(f"\n  Đã ghi: {path}")
    print("  Nhìn vào: CS201 đang học. Kết quả của nó chưa biết, đó là chỗ what-if sẽ đổi.")


def step2() -> None:
    """Lộ trình mốc: giả định đậu mọi môn đang học."""
    fixture = load("1-dau-vao-goc.json")
    scenario = {"in_progress_results": {"CS201": "pass", "CS202": "pass"}}
    save("2-yeu-cau-moc.json", {**fixture, "scenario": scenario})
    out = run({**fixture, "scenario": scenario}, "cpsat", 30)
    save("2-ket-qua-moc.json", out)
    print("BƯỚC 2 — Lộ trình mốc: giả định CS201, CS202 đều đậu\n")
    print(f"  Kịch bản gửi kèm: {json.dumps(scenario)}\n")
    show_plan(out)
    print("\n  Nhìn vào: CS301, CS302 xếp ngay kỳ 262 vì CS201 coi như đã đậu ở kỳ 261.")
    print("  CS401 ở 271 vì cần CS301 và CS302 đậu trước.")


def step3() -> None:
    """Đổi đúng một giả định."""
    base = load("2-yeu-cau-moc.json")
    old = base["scenario"]
    new = {"in_progress_results": {"CS201": "fail", "CS202": "pass"}}
    print("BƯỚC 3 — Đổi một giả định\n")
    print(f"  Trước: {json.dumps(old)}")
    print(f"  Sau:   {json.dumps(new)}")
    print("\n  Chỉ đổi đúng một chữ: pass → fail. Chương trình, tiến độ, luật giữ nguyên.")
    print("  Gửi kèm previous_plan (lộ trình mốc) để hộp đen nói được cái gì đã đổi.")
    prev = {c["code"]: s["semester_code"] for s in load("2-ket-qua-moc.json")["semesters"]
            for c in s["courses"]}
    path = save("3-yeu-cau-whatif.json", {**{k: v for k, v in base.items() if k != "scenario"},
                                          "scenario": new, "previous_plan": prev})
    print(f"\n  Đã ghi: {path}")


def step4() -> None:
    """Giải lại với giả định mới."""
    payload = load("3-yeu-cau-whatif.json")
    out = run(payload, "cpsat", 30)
    save("4-ket-qua-whatif.json", out)
    print("BƯỚC 4 — Giải lại: nếu rớt CS201\n")
    show_plan(out)
    print("\n  Giả định hộp đen ghi lại:")
    for a in out["assumptions"][:2]:
        print(f"    - {a}")


def dependents(fixture: dict, root: str) -> list[str]:
    """Các môn cần `root` (trực tiếp hoặc qua chuỗi tiên quyết/song hành)."""
    need = {}
    for r in fixture["course_relations"]:
        if r["type"] in ("prerequisite", "corequisite"):
            need.setdefault(r["related_course_code"], []).append(r["course_code"])
    seen, stack = [], [root]
    while stack:
        for c in need.get(stack.pop(), []):
            if c not in seen:
                seen.append(c)
                stack.append(c)
    return seen


def step5() -> None:
    """So sánh và giải thích."""
    fixture = load("1-dau-vao-goc.json")
    base, what = load("2-ket-qua-moc.json"), load("4-ket-qua-whatif.json")
    print("BƯỚC 5 — So sánh và giải thích\n")
    print(f"  Ra trường: {base['graduation_semester']} → {what['graduation_semester']}\n")
    print("  Hộp đen tự liệt kê thay đổi (diff_vs_previous):")
    for d in what["diff_vs_previous"]:
        print(f"    {d}")
    print("\n  Chuỗi kéo theo, tính từ quan hệ tiên quyết/song hành:")
    print(f"    CS201 rớt → các môn phụ thuộc: {', '.join(dependents(fixture, 'CS201'))}")
    print("    CS201 phải học lại ở 262 → CS301, CS302 (cần CS201 đậu TRƯỚC) lùi sang 271")
    print("    → CS401 (cần CS301, CS302) lùi sang 272 → ra trường trễ một kỳ.")
    print("\n  Mong muốn của sinh viên sau khi giải lại (preferences_report):")
    for p in what["preferences_report"]:
        print(f"    {p['id']}: {p['detail']} — {'đạt' if p['satisfied'] else 'không đạt'}")
    print(f"\n  Vi phạm luật (validator độc lập kiểm lại): {what['violations'] or 'không có'}")


STEPS = {"1": step1, "2": step2, "3": step3, "4": step4, "5": step5}

if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] not in STEPS:
        sys.exit("Cách chạy: python -m planner.examples.demo_whatif <1|2|3|4|5>")
    STEPS[sys.argv[1]]()
