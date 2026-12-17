"""So đầu vào lõi do Pods ghép (Python) với hàm gốc của backend BK_uni (TypeScript), trên mọi CTĐT trong bản chụp.

Sinh viên giả lập (không có dữ liệu thật): đã đạt các môn khuyến nghị năm 1, đang học các môn năm 2 kỳ 1,
rớt một môn năm 1 kỳ 2, kèm vài trường kịch bản. Chạy từ thư mục Pods/backend:
    ..\\.venv\\Scripts\\python.exe ..\\tools\\so-khop-dau-vao-loi.py
"""
from __future__ import annotations

import json
import subprocess
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from pods import core_input as ci  # noqa: E402

RUNTIME = Path(__file__).resolve().parents[1] / ".runtime"
TODAY = date(2026, 12, 5)
DTO = {"in_progress_results": {}, "max_credits": 20, "summer_opt_in": ["263"], "graduate_by": None,
       "preferences": {"balanced_load": True}}


def fake_student(src: dict) -> list[dict]:
    out, failed = [], False
    for it in sorted(src["items"], key=lambda i: i["course"]["code"]):
        y, t = it["recommended_year"], it["recommended_term"]
        if y == 1 and t == 2 and not failed:
            out.append({"course": it["course"], "status": "failed"}); failed = True
        elif y == 1:
            out.append({"course": it["course"], "status": "completed", "score": "7.5", "letter_grade": "B"})
        elif y == 2 and t == 1:
            out.append({"course": it["course"], "status": "in-progress"})
    return out


def main() -> int:
    cases = []
    for cur in ci._tables()["curricula"]:
        src = ci.load_source(cur, [], {"admission_year": cur["cohort"], "current_semester": None})
        src["studentCourses"] = fake_student(src)
        cases.append({"code": cur["code"], "source": src, "dto": DTO, "today": TODAY.isoformat()})
    RUNTIME.mkdir(exist_ok=True)
    inp, outp = RUNTIME / "so-khop-vao.json", RUNTIME / "so-khop-ts.json"
    inp.write_text(json.dumps(cases, ensure_ascii=False), encoding="utf-8")
    subprocess.run(["node", str(Path(__file__).with_suffix(".cjs")), str(inp), str(outp)], check=True)
    ts = json.loads(outp.read_text(encoding="utf-8"))
    bad = 0
    for case, want in zip(cases, ts):
        got = json.loads(json.dumps(ci.build_planner_input(case["source"], case["dto"], TODAY)))
        if got != want:
            bad += 1
            diff = [k for k in set(got) | set(want) if got.get(k) != want.get(k)]
            print(f"LECH {case['code']}: {diff}")
    print(f"{len(cases) - bad}/{len(cases)} CTĐT khớp đúng từng trường")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
