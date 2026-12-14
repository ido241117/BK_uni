# Pods Solver

Service FastAPI độc lập, không cần database, thư mục pipeline hay session Pods. Mã CP-SAT, ASP, validator và snapshot quan hệ được trích từ commit 18dbfab của deploy-pods. Greedy chuyển từ Pods/backend. Khi cập nhật từ pipeline, chạy lại test đối chiếu trước khi phát hành.

## Chạy local từ thư mục gốc

Cài môi trường và khởi động cả web lẫn solver với dữ liệu học vụ đóng gói sẵn.

```powershell
python -m venv .venv
.venv/Scripts/python -m pip install -r Pods/backend/requirements-dev.txt
.venv/Scripts/python Pods/tools/run_local.py
```

Web ở http://127.0.0.1:8765 và Swagger ở http://127.0.0.1:8766/docs. Khi chạy chung, khóa ngẫu nhiên chỉ tồn tại trong các tiến trình local. Chức năng dùng PostgreSQL cần cấu hình riêng.

Để chạy riêng solver và gọi từ ứng dụng khác, cấp cùng một SOLVER_API_KEY cho hai backend và solver qua biến môi trường. Giữ khóa ngoài frontend và Git. Đặt SOLVER_API_URL trên backend trỏ đến URL gốc của solver. Dùng HTTPS khi kết nối qua mạng.

```powershell
.venv/Scripts/python -m pip install -r Pods/solver/requirements.txt
.venv/Scripts/python -m uvicorn main:app --app-dir Pods/solver --port 8766
```

## Hợp đồng HTTP

- GET /api/v1/health kiểm tra tiến trình web, không yêu cầu khóa.
- GET /api/v1/solvers và POST /api/v1/solve/{solver} yêu cầu header X-API-Key.
- Gửi JSON với input là toàn bộ object do buildPlannerInput tạo ra. Các trường student, courses, curriculum_courses, semesters, scenario ở ngay trong input. Không bọc thêm fixture. Giữ các trường còn lại của chương trình học.
- time_limit tùy chọn, tính bằng giây, lớn hơn 0 và tối đa 30. Service giới hạn Greedy 5 giây, CP-SAT 20 giây, Clingo 30 giây. Tiến trình con bị dừng sau giới hạn cộng 5 giây cho khởi động và xử lý kết quả.

```typescript
const response = await fetch(`${solverUrl}/api/v1/solve/cpsat`, {
  method: "POST",
  headers: { "Content-Type": "application/json", "X-API-Key": apiKey },
  body: JSON.stringify({ input: buildPlannerInput(source, dto), time_limit: 20 }),
  signal: AbortSignal.timeout(60000),
})
if (!response.ok) throw new Error(`Solver HTTP ${response.status}`)
const plan = await response.json()
```

HTTP 200 trả trực tiếp kết quả. Kiểm tra status, semesters, graduation_semester và warnings. Giữ trạng thái gốc của bộ giải, riêng Greedy đổi OPTIMAL thành FEASIBLE vì không chứng minh tối ưu. TIMEOUT và INPUT_ERROR cũng là kết quả nghiệp vụ. Tên solver trong kết quả khớp với đường dẫn.

HTTP 401 khi sai khóa, 413 khi dữ liệu sau tuần tự hóa vượt 8 MB, 422 khi sai schema, 429 khi bận, 503 khi thiếu cấu hình khóa. Mỗi worker xử lý một bài toán tại một thời điểm. Chạy một worker mỗi container.

## Kiểm thử và đóng gói

```powershell
.venv/Scripts/python -m pytest Pods/backend/tests -q
docker build -t pods-solver Pods/solver
docker build -t pods .
```

Trước khi cập nhật web đang chạy, triển khai solver và cấu hình SOLVER_API_URL cùng SOLVER_API_KEY trên web. Workflow web kiểm tra sự hiện diện của hai biến đó. Khi push lên deploy-pods, solver-deploy.yml kiểm thử và triển khai thay đổi trong Pods/solver. Workflow pods-deploy.yml quản lý web riêng. Cả hai dùng commit SHA để đặt tag image.

## Web local gọi solver trên Cloud Run

Từ thư mục gốc, dùng tài khoản gcloud có quyền đọc secret pods-solver-key.

```powershell
.\Pods\tools\start-cloud-solver.ps1 -Solver greedy
```

Mở http://127.0.0.1:8765. Đổi greedy thành cpsat hoặc clingo để thử thuật toán khác. Dữ liệu đầu vào lập kế hoạch được gửi đến Cloud Run tại Singapore. Script lấy khóa từ Secret Manager cho phiên chạy và khôi phục môi trường khi dừng. Để chạy hoàn toàn local, dùng run_local.py khi chưa đặt SOLVER_API_URL.
