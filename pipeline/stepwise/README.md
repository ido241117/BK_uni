# stepwise: chạy ruột hộp đen từng bước

Đường web **không đổi**: `Backend → python -m planner.cli → cli.run → Backend`.
Thư mục này là đường thứ hai, nằm riêng. Nó gọi lại đúng các hàm mà `cli.run` dùng, theo đúng thứ tự,
và lưu kết quả của từng bước ra file. Nó không sửa `planner/`.

```
stepwise/data/<ca>/input.json        (đúng dạng backend gửi)
  │ 1  hợp đồng     stepwise/contract.py         đủ trường? đúng kiểu? trường lạ?
  │ 2  chuẩn bị     tách kịch bản, thêm quan hệ từ bản chụp, môn đang học giả định đậu
  │ 3  chuẩn hóa    planner.model.normalize + facts.validate_input  (sai → INPUT_ERROR)
  │ 4  giải         planner.solvers.cpsat.solve_cpsat → lời giải thô
  │ 5  đóng gói     planner.cli.run → đúng JSON web nhận
  ▼
pipeline/.run/stepwise/<ca>/1-hop-dong.json … 5-dau-ra.json   (git bỏ qua)
```

## Chạy (PowerShell, từ thư mục `pipeline`)

```powershell
.venv\Scripts\python.exe -m stepwise.run toy-base 1      # một bước
.venv\Scripts\python.exe -m stepwise.run toy-base 1-5    # cả năm bước
.venv\Scripts\python.exe -m pytest stepwise -q           # test từng bước
```

## Các ca

| Ca | Ý nghĩa | Kết quả |
|---|---|---|
| `toy-base` | chương trình đồ chơi 14 môn, đậu hết môn đang học | OPTIMAL, ra trường 271 |
| `toy-rot-cs201` | what-if: rớt CS201 | OPTIMAL, ra trường 272 |
| `toy-ghim-sai` | ghim môn không tồn tại | bước 3 từ chối, web nhận INPUT_ERROR |
| `khmt-base` | KHMT 2023 (96 môn, 128 TC) | OPTIMAL, ra trường 271 |

Sinh lại dữ liệu mẫu: `.venv\Scripts\python.exe -m stepwise.build_data`.

**Thêm một ca đúng 100% dạng web:** bật backend với `PLANNER_DUMP_DIR=<thư mục>`, bấm Giải bằng tài khoản
thử, rồi chép file JSON vào `stepwise/data/<tên-ca>/input.json`. Không chép dữ liệu sinh viên thật vào repo.

## Test bảo vệ gì

- Bước 1: mẫu nào cũng đúng hợp đồng; thiếu trường thì báo lỗi; trường lạ thì chỉ nhắc, không chặn.
- Bước 2, 3: đánh dấu đúng môn giả định đậu; không sửa đầu vào; đếm đúng tổng tín chỉ; mã môn sai thì từ chối.
- Bước 4 và 5: **lộ trình của đường từng bước phải bằng lộ trình của đường web.** Nếu ai đó sửa
  `cli.run` mà quên sửa ở đây, test này sẽ báo.
