# Kết nối myBK và dữ liệu sinh viên — nền tảng ban đầu

Ngày 25/11/2026. Người dùng xác nhận có thể nhập username/password tại Pods để kết nối SSO trường. Đây là kết nối lấy dữ liệu myBK; việc đăng nhập tài khoản Pods, endpoint và giao diện vẫn chưa triển khai.

## Luồng đã viết

1. `backend/pods/mybk_sso.py` lấy form CAS trường, gửi username/password đến SSO, theo các redirect được giới hạn về đúng hostname HTTPS và đường dẫn myBK, nhận token myBK trong bộ nhớ. Mỗi lần kết nối dùng cookie jar riêng. Không có code ghi mật khẩu, cookie, ticket hoặc token ra file/database/log.
2. `backend/pods/mybk_client.py` dùng token để đọc thông tin sinh viên, thống kê tích lũy, điểm, tiến độ và lịch; không gọi API đăng ký môn hay ghi dữ liệu lên trường. Thống kê tích lũy chỉ được dùng khi mã sinh viên và CTĐT trong response khớp hồ sơ; nếu không có thì dashboard để trống và báo chưa lấy được. Khi không chọn kỳ, client dùng `v1/semester-year/short` và tìm bản ghi `isCurrent=true`; nếu thiếu, không hợp lệ hoặc có nhiều mã hiện hành, không tự đoán. Mã sinh viên và ID lấy từ response thông tin sinh viên, không cho bên gọi chỉ định người khác. Không chuyển tiếp token theo redirect; nguồn lỗi được giữ trạng thái failed chứ không trở thành danh sách rỗng.
3. Mã `sub` của token được đọc để đối chiếu mã sinh viên do API hồ sơ trả trước khi đọc các nguồn còn lại. Đây không phải xác minh chữ ký JWT và không phải phiên đăng nhập Pods. Sau đó so khớp các trường định danh có trong điểm/lịch; response tiến độ mẫu không có ID sinh viên trong từng dòng.
4. `backend/pods/student_snapshot.py` chuẩn bị bản học vụ tối thiểu trong bộ nhớ: khối và cờ nguồn, các lần học, môn ứng viên từ lịch và vấn đề cần kiểm tra. Không đưa tên sinh viên, MSSV, token, cookie hay toàn bộ response vào bản này. Nó vẫn chứa điểm/tiến độ cá nhân và cần bảo vệ; nếu định danh nguồn rõ ràng mâu thuẫn thì từ chối chuẩn bị snapshot.

Code chưa lưu mật khẩu để đăng nhập lại tự động. Chưa có chính sách duy trì kết nối hay làm mới phiên; khi cần đồng bộ lại sau hết phiên, luồng xác thực phải được thiết kế tiếp.

## Database local

`backend/sql/003_student_snapshots.sql` và `004_student_row_source_fields.sql` tạo `pods_student.sync_batch`, `progress_group`, `progress_row`, `course_attempt`, `schedule_course_candidate`, `sync_issue` trong `pods_local`. Nguồn điểm/lịch/tiến độ có trạng thái riêng, giữ ID khối myBK, giá trị gốc cần thiết và nhiều lần học; dòng thiếu ID/mã, môn ngoài CTĐT và dòng tự chọn tự do không bị ép thành môn trong CTĐT.

Snapshot được tạo, nạp và chốt trong một giao dịch; sau khi chốt, bảng và các dòng được bảo vệ khỏi cập nhật/thêm dòng. Phương án chỉ nối được snapshot đã chốt của cùng chủ sở hữu và đúng phiên bản CTĐT; trường hợp nguồn có định danh mâu thuẫn không được nối. Các ràng buộc này **không phải phân quyền người dùng**. `owner_id` hiện là UUID chỗ giữ, chưa nối với tài khoản thực; chưa bật API hay nhập dữ liệu cá nhân vào database. Xóa snapshot còn tham chiếu bởi phương án bị khóa ngoại ngăn, cần quy định trải nghiệm và thời hạn lưu sau.

## Đã kiểm tra và giới hạn

- Kiểm tra trực tiếp, không gửi thông tin đăng nhập: form SSO công khai hiện trả HTTP 200, có action cùng trường `lt`, `execution` và service myBK như code mong đợi. Điều đó không chứng minh toàn bộ luồng đăng nhập hoạt động.
- Kiểm thử luồng SSO và bốn API bằng dữ liệu/tài khoản giả: form/redirect khác host bị chặn; ticket không bị gửi qua HTTP; tài khoản guest và mã sinh viên không khớp bị từ chối; lỗi không trả nội dung có thể chứa mật khẩu/token; nguồn thất bại được giữ riêng.
- Kiểm thử database bằng transaction với dữ liệu giả, sau đó rollback: nhiều lần học, môn ngoài CTĐT, snapshot chưa chốt/đã chốt, hai chủ sở hữu và hai CTĐT, lỗi nguồn, cũng như xóa bản thử.
- Đã thử trực tiếp với tài khoản sinh viên do chủ tài khoản cung cấp, kỳ `20261`: đăng nhập SSO, đọc hồ sơ, 55 dòng điểm, 99 dòng tiến độ và 11 dòng lịch thành công. Trường ID của điểm và lịch khớp hồ sơ; các dòng tiến độ không mang ID sinh viên. Đã chuẩn bị bản dữ liệu tối thiểu trong bộ nhớ: 19 khối, 55 lần học và 10 mã trên lịch. Không lưu mật khẩu, cookie, token hay dữ liệu cá nhân xuống file/database trong lần thử. Đây là một tài khoản tại một thời điểm, chưa chứng minh mọi tài khoản/điều kiện xác thực đều hoạt động; CAS có thể có thay đổi hoặc xác thực bổ sung.
- Đã có web local và API kết nối để xem dữ liệu, phiên chỉ giữ trong bộ nhớ; đã thử qua API web với cùng tài khoản chủ sở hữu và không nhập kỳ: myBK xác định `20261`, đọc được thống kê tích lũy, 19 khối, 55 lần học, 10 mã trên lịch và CTĐT khớp, sau đó ngắt kết nối. Dashboard và trang lộ trình riêng được kiểm thử bằng trình duyệt với dữ liệu giả ở desktop/mobile, sáng/tối. Chưa có lộ trình thật hoặc lưu snapshot cá nhân. Xem [hướng dẫn chạy local](../README.md).
- Trước khi mở cho sinh viên: cần xác thực và phân quyền Pods, HTTPS, bảo vệ đăng nhập và log, lưu snapshot có chọn lọc, chính sách phiên/xóa dữ liệu, kiểm tra end-to-end với thêm tài khoản và các trường hợp lỗi. Các quy tắc học vụ/solver vẫn chưa hoàn tất.
