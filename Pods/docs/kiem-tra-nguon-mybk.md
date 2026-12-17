# Kiểm tra nguồn myBK của một sinh viên — khảo sát ban đầu

Ngày 25/11/2026. Kiểm tra trên mẫu do người dùng cung cấp trong workspace, chỉ in thống kê, không tạo bản sao dữ liệu cá nhân. Đây là một mẫu, không đủ xác định đặc tả mọi ngành và phiên bản API.

## Tính nhất quán định danh

`backend/pods/source_identity.py` đối chiếu trường trong response thông tin sinh viên với từng dòng bảng điểm (`sinhVienId`) và từng dòng lịch (`mssv`). Dòng thiếu định danh, nguồn rỗng, nguồn lỗi và giá trị không khớp được phân biệt; output không chứa ID, MSSV, tên hay cookie.

Trong mẫu, cả 55 dòng điểm có ID khớp thông tin sinh viên, cả 11 dòng lịch có mã sinh viên khớp. Response tiến độ có 99 dòng nhưng không thấy trường ID sinh viên trong từng dòng. Sự nhất quán trường chỉ là một bằng chứng kiểm tra dữ liệu; **không phải xác thực người dùng hay chứng minh tiến độ thuộc tài khoản hiện tại**. Sau này adapter phía máy chủ cần gắn response tiến độ với phiên đã xác thực và kiểm tra nguồn, không tin ID hoặc báo cáo do trình duyệt tự gửi.

Hợp đồng solver nháp có thể nhận trạng thái kiểm tra này. Nếu trường định danh điểm/lịch rõ ràng không khớp, bản xem trước ghép tiến độ với học tập bị tắt. Kể cả khi các trường khớp, hợp đồng vẫn báo chưa xác thực danh tính vì chưa có luồng đăng nhập và gắn phiên đáng tin.

## Cờ đạt trong tiến độ và bảng điểm

`backend/pods/flag_audit.py` chỉ lập bảng đếm theo **dòng**; một môn có thể xuất hiện ở nhiều khối. Trong mẫu có 98 dòng có mã môn và một dòng khối tự chọn tự do không có mã môn:

| Cờ `diemdat` trong tiến độ | Lịch sử bảng điểm theo mã | Số dòng |
| --- | --- | ---: |
| `0` | Chưa có lần học trong bảng điểm mẫu | 55 |
| `1` | Có ít nhất một lần bảng điểm báo đạt | 42 |
| `1` | Có lần học nhưng trạng thái đạt chưa xác định bằng bộ đọc hiện tại | 1 |

Dòng cuối là mục `CCGDTC`: tiến độ báo `1`, còn bảng điểm có cờ `diemDat=-1` và kỳ chuyển/miễn `BL`; code hiện giữ trạng thái bảng điểm là chưa rõ. Không nên tự kết luận trường sai hoặc `-1` luôn mang nghĩa đạt/rớt. Hai nguồn có thể khác thời điểm, kỳ và quy tắc xét; cần kiểm chứng thêm nguồn chính thức hoặc nhiều mẫu trước khi định nghĩa cờ. Số liệu ở đây không suy ra mọi dòng `0` chắc chắn chưa học hay mọi dòng `1` đều đã đủ điều kiện tốt nghiệp.

## Còn cần triển khai

Adapter kết nối myBK thực tế và gắn response vào phiên tin cậy; kiểm tra các cờ khác như `hieuluc`, `tamdat`, `xetchontctd`; xử lý nguồn rỗng hoặc cập nhật lệch thời gian; xác minh ý nghĩa miễn/chuyển điểm, GDTC và phân bổ khối. Chưa lưu dữ liệu cá nhân hay áp các kết luận khảo sát vào solver.
