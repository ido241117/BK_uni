"""One isolated solve per process. JSON on stdin and stdout."""
import json
import re
import sys


def solve(payload, solver, time_limit):
    if solver == "greedy":
        from greedy import solve_greedy
        return solve_greedy(payload)
    from planner.cli import DEFAULT_SNAPSHOT, load_snapshot, run
    from planner.model.facts import FixtureError
    snapshot = load_snapshot(DEFAULT_SNAPSHOT)
    for _ in range(20):
        try:
            return run(payload, solver, time_limit, snapshot)
        except FixtureError as exc:  # như cli.main: lỗi đầu vào thành INPUT_ERROR, không thành 500
            # Khóa kỳ (08/12) ghim cả ô ảo "Tự chọn tự do" (FREE_k_j). Sinh viên chọn thêm môn tự chọn ở kỳ khác
            # thì lõi sinh ít ô hơn, ô đã ghim có thể không còn: bỏ ghim ô đó rồi giải lại (ô thừa vốn không cần).
            gone = re.search(r"scenario\.locked: ma mon '(FREE_[0-9_]+)' khong ton tai", str(exc))
            scenario = payload.get("scenario") or {}
            if solver == "cpsat" and gone and scenario.get("locked"):
                scenario["locked"] = [x for x in scenario["locked"] if x.get("course_code") != gone.group(1)]
                continue
            return {"status": "INPUT_ERROR", "solver": solver, "error": str(exc), "semesters": [],
                    "graduation_semester": None, "violations": []}
    raise RuntimeError("Bỏ ghim ô tự chọn quá nhiều lần")


if __name__ == "__main__":
    request = json.load(sys.stdin.buffer)
    try:
        result = solve(request["input"], request["solver"], request["time_limit"])
    except (ValueError, TypeError, KeyError, IndexError, AttributeError):
        result = {"status": "INPUT_ERROR", "solver": request["solver"], "error": "Invalid planner input",
                  "semesters": [], "graduation_semester": None, "violations": []}
    print(json.dumps(result, allow_nan=False))
