# Adapter engine ASP (`adapter.py`)

Hướng dẫn dùng và sửa bộ giải `clingo` của planner. Lựa chọn `clingo` chạy **engine ASP**
(`planner/solvers/asp/asp_set/core/*.lp`) qua adapter `planner/solvers/asp/asp_set/adapter.py`. Mô tả đầy đủ
encoding (facts, luật, mục tiêu, đầu ra, chỗ khác với `docs/knowledge_representation.pdf`):
[README.md](README.md).

## 1. Vị trí trong luồng

```
Database ──► PlannerService.loadSource ──► buildPlannerInput ──► JSON (stdin)
 (Backend/src/planner/planner.service.ts)   (planner-input.ts)        │
                                                                      ▼
                         python -m planner.cli --solver clingo|cpsat  (planner/cli.py)
                                normalize ─► validate_input
                                     │
               ┌─────────────────────┴──────────────────────┐
         solve_cpsat (CP-SAT)                       solve_asp (adapter)
                                                     │  build_program: JSON ─► facts
                                                     │  policy.compile_policy: fixture["policy"] ─► facts
                                                     │  Clingo: core/*.lp + facts
                                                     │  _decode: plan(X,I) ─► semesters, engine_report
               └─────────────────────┬──────────────────────┘
                              result.make_result ─► evaluation/validate.py ─► JSON (stdout)
```

- **Một đầu vào:** adapter chỉ đọc JSON đầu vào chung của mọi bộ giải (docs/USER-INPUT.md,
  phần 2) và hai file dữ liệu ở mục 2. Quy định của trường (thang điểm, học phí, GPA tốt nghiệp,
  điều kiện ngoài môn) đến trong `fixture["policy"]`; tải tín chỉ, luật kỳ hè, ngưỡng môn tốt
  nghiệp và mục tiêu đến từ đầu vào và `planner.model.facts`, giống CP-SAT.
- **Engine không biết JSON, adapter không chứa luật.** Luật nằm trong `core/*.lp`; adapter chỉ
  dịch dữ liệu.
- Hai bộ giải nhận **cùng** đầu vào nên so sánh được; chỗ còn khác nhau ở
  docs/PLANNER-PARITY.md.

## 2. Các file

| File | Vai trò |
|---|---|
| `core/encoding.lp` | Lõi tập hợp chung (`in`, `map`, `sum`, `card`, `empty`, ...). Không biết môn học |
| `core/extension.lp` | Ngữ nghĩa quy chế: lịch, khối, lần học, lần học được tính, tiên quyết, mở lớp, mốc tín chỉ, tải từng kỳ, GPA, học phí, điều kiện ngoài môn (chỉ báo cáo) |
| `core/translate.lp` | Lịch sử học của sinh viên (lần học, điểm, kết quả) |
| `core/exogenous.lp` | Đầu vào từ phòng đào tạo: môn không mở / mở thêm ở một kỳ (`offer_x/3`) |
| `core/student.lp` | Mong muốn của sinh viên: kỳ hè đăng ký, nghỉ kỳ, giới hạn tải, khóa môn, chuyên ngành |
| `core/optimize.lp` | Mục tiêu (bật theo `goal/2`) và các atom hiển thị |
| `policy.py` | Dịch `fixture["policy"]` (grading, tuition, external) ra facts |
| `adapter.py` | `build_program` (JSON → facts, hàm thuần), `solve_asp` (gọi Clingo), `_decode` (kết quả), `CAPABILITIES` |
| `planner/model/result.py` | Kết quả chung cho mọi bộ giải (`make_result`, `plan_map`, `diff`) |
| `instances/hcmut/course-tags.json` | Tag của môn (mục tiêu TA). Sinh bởi `pipeline/tag_classifier` (`export.py`); không sửa tay |
| `instances/importers/hcmut/mybk-code-aliases.json` | Mã myBK → mã web cho điều kiện tốt nghiệp (`ENG_GC_600` → `ENG_GC`) |
| `planner/tests/test_solve_asp.py`, `test_parity.py` | Test của adapter và engine, đáp án tính tay; test so hai bộ giải |

## 3. Cách gọi

```bash
cd pipeline
.venv/Scripts/python -m planner.cli --solver clingo --time-limit 30 < input.json   # như backend
.venv/Scripts/python -m evaluation.run_scenarios --fixture <requests.json> --facts base   # xem facts của một request
.venv/Scripts/python -m evaluation.solver_comparison.compare --benchmark                              # so engine ASP với CP-SAT
```

```python
from planner.solvers.asp.asp_set.adapter import build_program, solve_asp
result = solve_asp(fixture, scenario, previous_plan=None, time_limit=30.0)
# chạy lặp lại được (pipeline synthetic): 1 luồng, dừng sau N conflict (clasp --solve-limit)
result = solve_asp(fixture, scenario, None, 120.0, threads=1, solve_limit=20000)
```

Từ web: `POST /api/plans/solve` với `"solver": "clingo"` (sinh viên dùng CP-SAT; lựa chọn ASP
đang ẩn trên trang).

## 4. Đầu ra

Giống CP-SAT (docs/USER-INPUT.md, phần 4), thêm `engine_report` (GPA của bảng điểm, chuyên
ngành theo tín chỉ, học phí từng kỳ, điều kiện ngoài môn, vi phạm mục tiêu mềm, tag): bảng đầy
đủ ở [README.md](README.md) mục 5. `infeasible_reason` khi UNSAT vẫn do CP-SAT tính.

## 5. Thời gian

- Giới hạn mềm `--time-limit` (backend gửi 30 giây): Clingo chỉ kiểm tra giữa các bước lan
  truyền; grounding không ngắt được, nên có thể vượt vài giây.
- Giới hạn cứng: `PLANNER_TIMEOUT_MS` của backend (mặc định 60 giây) dừng tiến trình và trả
  `TIMEOUT`.
- Mặc định `THREADS = 4` luồng (`adapter.py`): kết quả không tất định; giữa các lộ trình tốt
  ngang nhau, mỗi lần chạy có thể trả một lộ trình khác. `threads=1` cùng `solve_limit` cho kết
  quả lặp lại được.
- Trên dữ liệu cỡ thật (KHMT) engine thường **không chứng minh được tối ưu** trong 60–180 giây
  (docs/PLANNER-PARITY.md P1); số đo hiện tại ở PLANNER-PARITY mục 5.

## 6. Sửa, thêm, gỡ

- **Thêm một loại dữ liệu:** thêm trường vào đầu vào (backend `planner-input.ts` và
  `planner/model/input.py`) → `build_program` sinh fact → khai `#defined` và luật trong
  `core/*.lp` → hiển thị trong `optimize.lp` nếu adapter cần đọc → test trong
  `test_solve_asp.py`. Bộ giải có thêm trường hoặc mục tiêu thì cập nhật `CAPABILITIES` và
  PLANNER-PARITY mục 2.
- **Đổi quy định của trường:** sửa file trong `instances/<trường>/policy/` (grading, tuition,
  external, regulation; instances/SCHEMA.md), chạy `pytest planner instances`. Không có bản
  quy định viết tay riêng cho ASP.
- **Gỡ engine ASP:** xóa thư mục `planner/solvers/asp/asp_set/`, `tests/test_solve_asp.py`; trong
  `planner/cli.py` bỏ import và mục `"clingo"` của `SOLVERS`; trong `planner/solvers/registry.py`
  bỏ adapter; trong test bỏ tham số `clingo`.
