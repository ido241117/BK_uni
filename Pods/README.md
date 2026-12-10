# Pods — bản local đầu tiên

Bàn giao và bước tiếp theo: [27/11/2026](docs/2026-11-27-ban-giao-tiep-tuc.md).

Pods hiện có một luồng local để kết nối myBK và xem dữ liệu học tập. Dashboard hiển thị hồ sơ, CTĐT được đối chiếu, tín chỉ/GPA theo thống kê myBK khi nguồn có sẵn, khối tiến độ, các mã trên lịch và các lần học trong bảng điểm. Nút Lộ trình chuyển sang một trang riêng. **Chưa có lộ trình tốt nghiệp thật, lưu dữ liệu cá nhân lâu dài hay tài khoản Pods.**

Trang lộ trình có bảng các khối myBK báo còn thiếu hoặc thiếu số liệu, hiển thị tín chỉ và số môn còn thiếu theo nguồn; bảng này chưa tính giả định môn đang học. Chứng chỉ GDTC, GDQP và điều kiện tốt nghiệp theo các loại nguồn đã biết được hiển thị riêng, kể cả khi không tính tín chỉ. Các bảng này không thay thế xét tốt nghiệp.

## Chạy trên máy hiện tại

Tại thư mục `BK_uni`, mở PowerShell và chạy:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\Pods\tools\start-local.ps1
```

Mở [http://127.0.0.1:8765](http://127.0.0.1:8765). Script bật PostgreSQL local của Pods nếu cần và chạy web. Để dừng web, nhấn `Ctrl+C` trong cửa sổ đang chạy. PostgreSQL dùng cho phát triển có thể dừng riêng bằng `powershell -NoProfile -ExecutionPolicy Bypass -File .\Pods\tools\postgres-local.ps1 stop`.

Nếu môi trường Python Pods chưa được tạo, từ `BK_uni`:

```powershell
python -m venv .\Pods\.venv
.\Pods\.venv\Scripts\python.exe -m pip install -r .\Pods\backend\requirements-dev.txt
```

Các lệnh trên cài môi trường Python; việc tạo lại cluster PostgreSQL và nhập dữ liệu CTĐT trên máy khác chưa được tự động hóa đầy đủ. Trên máy hiện tại cluster và 132 CTĐT đã được chuẩn bị trong `Pods/.runtime` và `pods_local`.

## Bộ gợi ý lộ trình

Mặc định dùng bộ tham lam `backend/pods/greedy.py`, chép từ BK_uni nhánh `prod` (`Backend/src/planner/greedy/`, 10/12/2026); 547 đầu vào thử (132 CTĐT, các what-if) ra đúng như bản TS. Lõi CP-SAT (`pipeline/planner`) còn lỗi, chỉ bật khi phát triển bằng `PODS_SOLVER=cpsat`.

## Kết nối myBK

Nhập tài khoản SSO và mật khẩu; Pods lấy học kỳ hiện hành từ trường `isCurrent` của API học kỳ myBK rồi dùng kỳ đó để đọc thời khóa biểu. Có thể mở “Muốn xem kỳ khác?” để chọn thủ công. Nếu myBK không trả đúng một kỳ hiện hành, Pods không đoán và sẽ hướng dẫn chọn kỳ. Mật khẩu được gửi từ trình duyệt tới backend local để kết nối SSO của trường; code hiện không lưu mật khẩu hay token. Dữ liệu xem được giữ trong bộ nhớ, phiên hết hạn sau 30 phút hoặc có thể ngắt bằng nút trên trang. Khởi động lại backend sẽ mất phiên. Nếu nguồn lỗi, Pods ghi nhận nguồn chưa lấy được thay vì coi là không có môn.

Đây là ứng dụng **chỉ cho localhost**, không được mở ra Internet như một bản production. Cookie HTTP hiện được thiết kế cho local; việc triển khai thật cần HTTPS, xác thực/phân quyền tài khoản, quản lý phiên và dữ liệu cá nhân, kiểm thử bảo mật và vận hành. Bản kết nối đã thử thật với một tài khoản; điều đó không bảo đảm mọi tài khoản hoặc trạng thái xác thực đều hoạt động.

## Kiểm thử

```powershell
cd .\Pods\backend
..\.venv\Scripts\python.exe -m unittest discover -s tests -q
```

Các kiểm thử web dùng nguồn giả; thử SSO thật trước đó chỉ in thống kê và không ghi điểm hay mật khẩu ra file. Xem [kết nối myBK ban đầu](docs/ket-noi-mybk-ban-dau.md) và [hợp đồng solver](docs/hop-dong-solver-ban-nhap.md).
