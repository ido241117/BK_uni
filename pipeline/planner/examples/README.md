# Ca mẫu của hộp đen (CP-SAT)

Mỗi thư mục là một ca: `input.json` (đúng dạng backend gửi) và `expected.json` (đáp án kiểm chứng
bằng tay, kèm `_why` giải thích).

| Ca | Thay đổi so với ca gốc | Kết quả mong đợi |
|---|---|---|
| `toy-base` | — | `OPTIMAL`, ra trường 271 |
| `toy-not-offered` | CS301 không mở kỳ 262 | `OPTIMAL`, ra trường **272** (lùi một kỳ) |
| `toy-pin-conflict` | Ghim CS401 vào 262 | `UNSAT`: luật mâu thuẫn |

## Chạy một ca bằng tay (PowerShell, từ thư mục `pipeline`)

```powershell
cmd /c ".venv\Scripts\python.exe -m planner.cli --solver cpsat < planner\examples\toy-base\input.json"
```

## Kiểm cả bộ

```powershell
.venv\Scripts\python.exe -m pytest planner/tests/test_examples.py -q
```

## Thêm ca mới

1. Thêm kịch bản vào `CASES` trong `build.py`, chạy `.venv\Scripts\python.exe -m planner.examples.build`.
2. Đoán kết quả bằng tay **trước**, viết `expected.json` (`status`, `graduation_semester`,
   `must` / `must_not` là các cặp [môn, kỳ]).
3. Chạy test. Lệch thì tìm nguyên nhân (dữ liệu, luật hay mục tiêu), không sửa expected cho khớp.
