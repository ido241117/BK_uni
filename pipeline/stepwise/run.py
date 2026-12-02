r"""Chạy ruột hộp đen từng bước, ghi kết quả mỗi bước ra file để mở xem.

    cd pipeline
    .venv\\Scripts\\python.exe -m stepwise.run toy-base 1      # chỉ bước 1
    .venv\\Scripts\\python.exe -m stepwise.run toy-base 1-5    # bước 1 đến 5

Đầu vào: stepwise/data/<ca>/input.json (đúng dạng backend gửi vào ``planner.cli``).
Đầu ra:  pipeline/.run/stepwise/<ca>/<bước>.json (git bỏ qua).

Không sửa gì của đường web: bước 2-4 gọi lại đúng các hàm ``planner.cli.run`` dùng, theo đúng
thứ tự; bước 5 gọi chính ``planner.cli.run``. Test ``stepwise/tests`` kiểm hai đường cho cùng kết quả.
"""

from __future__ import annotations

import copy
import json
import sys
import time
from pathlib import Path
from typing import Any

from instances.importers.hcmut.relations import enrich
from instances.importers.hcmut.relations import load as load_snapshot
from planner.cli import DEFAULT_SNAPSHOT, input_error, run as cli_run
from planner.model.facts import FixtureError, validate_input
from planner.model.normalize import normalize
from planner.solvers.cpsat import solve_cpsat
from stepwise.contract import check

HERE = Path(__file__).resolve().parent
DATA = HERE / "data"
OUT = HERE.parent / ".run" / "stepwise"
TIME_LIMIT = 30.0


def snapshot() -> dict[str, Any] | None:
    """Bản chụp quan hệ môn mà ``python -m planner.cli`` tự nạp (như web chạy)."""
    return load_snapshot(DEFAULT_SNAPSHOT) if DEFAULT_SNAPSHOT.exists() else None


def step1_contract(payload: dict[str, Any]) -> dict[str, Any]:
    """Kiểm hợp đồng: đủ trường, đúng kiểu, trường lạ."""
    return check(payload)


def step2_prepare(payload: dict[str, Any], snap: dict[str, Any] | None) -> dict[str, Any]:
    """Giống đoạn đầu ``cli.run``: tách kịch bản, thêm quan hệ từ bản chụp, đánh dấu môn giả định đậu."""
    raw = {k: v for k, v in copy.deepcopy(payload).items() if k not in ("scenario", "previous_plan")}
    scenario = dict(payload.get("scenario") or {})
    scenario.setdefault("id", "request")
    use_inferred = scenario.pop("use_inferred_relations", False)
    relations_before = len(raw["course_relations"])
    if snap is not None:
        raw = enrich(raw, snap)
        if not use_inferred:
            raw["course_relations"] = [r for r in raw["course_relations"] if r.get("source") != "inferred"]
    results = scenario.get("in_progress_results") or {}
    raw["student"] = {**raw["student"], "_assumed_pass": sorted(
        sc["course_code"] for sc in raw["student"]["student_courses"]
        if sc["status"] == "in-progress" and results.get(sc["course_code"]) == "pass")}
    return {
        "raw": raw,
        "scenario": scenario,
        "previous_plan": payload.get("previous_plan"),
        "_tom_tat": {
            "quan_he_truoc_bo_sung": relations_before,
            "quan_he_sau_bo_sung": len(raw["course_relations"]),
            "mon_gia_dinh_dau": raw["student"]["_assumed_pass"],
            "dung_quan_he_suy_ra": use_inferred,
            "co_ban_chup": snap is not None,
        },
    }


def step3_normalize(prepared: dict[str, Any]) -> dict[str, Any]:
    """Chuẩn hóa dữ liệu rồi kiểm luật đầu vào (cùng hàm solver gọi đầu tiên)."""
    fixture = normalize(prepared["raw"])
    validate_input(fixture, prepared["scenario"])
    return {
        "fixture": fixture,
        "_tom_tat": {
            "tong_tin_chi_chuong_trinh": fixture.get("_total_credits"),
            "tin_chi_tu_chon_tu_do_ngoai_ctdt": fixture.get("_free_outside_credits", 0),
            "khoi": [{"ten": g["name"], "loai": g["kind"], "so_mon": len(g["members"]),
                      "can_tc": g.get("required_credits"), "can_so_mon": g.get("required_count")}
                     for g in fixture["course_groups"]],
        },
    }


def step4_solve(fixture: dict[str, Any], prepared: dict[str, Any]) -> dict[str, Any]:
    """Gọi thẳng bộ giải CP-SAT, chưa đóng gói."""
    start = time.perf_counter()
    result = solve_cpsat(fixture, prepared["scenario"], prepared["previous_plan"], TIME_LIMIT)
    result["_solve_ms"] = round((time.perf_counter() - start) * 1000)
    return result


def step5_package(payload: dict[str, Any], snap: dict[str, Any] | None) -> dict[str, Any]:
    """Đúng đường web: ``planner.cli.run`` (giải lại từ đầu rồi đóng gói đầu ra).

    Lỗi dữ liệu thành INPUT_ERROR giống ``planner.cli.main``."""
    try:
        return cli_run(payload, "cpsat", TIME_LIMIT, snap)
    except FixtureError as exc:
        return input_error(str(exc), "cpsat")
    except (KeyError, TypeError, ValueError, IndexError) as exc:
        return input_error(f"thieu hoac sai truong du lieu: {type(exc).__name__}: {exc}", "cpsat")


def save(case: str, name: str, data: Any) -> Path:
    folder = OUT / case
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / name
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    return path


def load_saved(case: str, name: str) -> Any:
    path = OUT / case / name
    if not path.exists():
        sys.exit(f"Chưa có {path}: chạy bước trước đó trước.")
    return json.loads(path.read_text(encoding="utf-8"))


def load_input(case: str) -> dict[str, Any]:
    path = DATA / case / "input.json"
    if not path.exists():
        sys.exit(f"Không có ca '{case}'. Các ca: {', '.join(sorted(p.name for p in DATA.iterdir() if p.is_dir()))}")
    return json.loads(path.read_text(encoding="utf-8"))


def show_plan(semesters: list[dict[str, Any]]) -> None:
    for s in semesters:
        courses = s["courses"]
        names = ", ".join(c if isinstance(c, str) else c["code"] for c in courses)
        print(f"    Kỳ {s['semester_code']} [{s['credits']:>2} TC]: {names}")


def do_step(case: str, n: int) -> None:
    payload = load_input(case)
    if n == 1:
        out = step1_contract(payload)
        path = save(case, "1-hop-dong.json", out)
        print("BƯỚC 1 — Kiểm hợp đồng đầu vào")
        print(f"  Lỗi: {len(out['loi'])}   Chú ý: {len(out['chu_y'])}")
        for line in out["loi"] + out["chu_y"]:
            print(f"    - {line}")
        for k, v in out["thong_tin"].items():
            print(f"  {k}: {v}")
    elif n == 2:
        out = step2_prepare(payload, snapshot())
        path = save(case, "2-chuan-bi.json", out)
        print("BƯỚC 2 — Chuẩn bị (tách kịch bản, bổ sung quan hệ, môn giả định đậu)")
        for k, v in out["_tom_tat"].items():
            print(f"  {k}: {v}")
        print(f"  Kịch bản: {json.dumps(out['scenario'], ensure_ascii=False)}")
    elif n == 3:
        prepared = load_saved(case, "2-chuan-bi.json")
        try:
            out = step3_normalize(prepared)
        except FixtureError as exc:
            path = save(case, "3-chuan-hoa.json", {"loi": str(exc)})
            print(f"BƯỚC 3 — Dữ liệu bị từ chối: {exc}\n  (web sẽ nhận INPUT_ERROR)\n  Đã ghi: {path}")
            return
        path = save(case, "3-chuan-hoa.json", out)
        print("BƯỚC 3 — Chuẩn hóa + kiểm luật đầu vào: qua")
        for k, v in out["_tom_tat"].items():
            if k != "khoi":
                print(f"  {k}: {v}")
        for g in out["_tom_tat"]["khoi"]:
            print(f"    khối {g['ten']} ({g['loai']}): {g['so_mon']} môn, cần {g['can_tc'] or g['can_so_mon'] or 'đủ'}")
    elif n == 4:
        prepared = load_saved(case, "2-chuan-bi.json")
        normalized = load_saved(case, "3-chuan-hoa.json")
        if "loi" in normalized:
            print("BƯỚC 4 — Bỏ qua: bước 3 đã từ chối dữ liệu, không có gì để giải.\n")
            return
        out = step4_solve(normalized["fixture"], prepared)
        path = save(case, "4-loi-giai-tho.json", out)
        print("BƯỚC 4 — Giải bằng CP-SAT (kết quả thô, chưa đóng gói)")
        print(f"  Trạng thái: {out['status']}   Ra trường: {out['graduation_semester']}   {out['_solve_ms']} ms")
        show_plan(out["semesters"])
    elif n == 5:
        out = step5_package(payload, snapshot())
        path = save(case, "5-dau-ra.json", out)
        print("BƯỚC 5 — Đóng gói qua planner.cli.run (đúng thứ web nhận)")
        print(f"  Trạng thái: {out['status']}   Ra trường: {out['graduation_semester']}")
        if out.get("error"):
            print(f"  Lỗi trả về web: {out['error']}")
        show_plan(out["semesters"])
        print(f"  Vi phạm (validator độc lập): {out['violations'] or 'không có'}")
        print(f"  Các trường đầu ra: {', '.join(out)}")
        raw = OUT / case / "4-loi-giai-tho.json"
        if raw.exists() and out["status"] != "INPUT_ERROR":
            r4 = json.loads(raw.read_text(encoding="utf-8"))
            same = (r4["status"] == out["status"] and r4["graduation_semester"] == out["graduation_semester"])
            print(f"  So với bước 4: {'KHỚP' if same else 'LỆCH — xem lại'}")
    else:
        sys.exit("Bước phải từ 1 đến 5.")
    print(f"  Đã ghi: {path}\n")


def main(argv: list[str]) -> None:
    if len(argv) != 2:
        sys.exit(__doc__)
    case, steps = argv
    lo, _, hi = steps.partition("-")
    for n in range(int(lo), int(hi or lo) + 1):
        do_step(case, n)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main(sys.argv[1:])
