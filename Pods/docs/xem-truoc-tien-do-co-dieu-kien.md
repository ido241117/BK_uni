# Xem trước tiến độ khi giả định đậu hoặc rớt

Ngày 25/11/2026. `backend/pods/progress_preview.py` tạo bản xem trước **có điều kiện**, không cập nhật myBK hoặc database, không thay bảng điểm và chưa cung cấp kết quả chính thức cho solver.

## Cách làm

1. Giữ nguyên số tín chỉ còn thiếu theo myBK đã báo ở từng khối.
2. Với môn trên lịch, giữ giả định đậu/rớt riêng. Lịch cần sinh viên xác nhận và có thể chứa hoạt động không phải môn đăng ký.
3. Chỉ xem xét khả năng cộng tín chỉ khi có bảng điểm, môn không có lần đã đạt hoặc lần trước chưa rõ, mã xuất hiện đúng một dòng có ID khối trong tiến độ, không thuộc `NGOAICTDT`, cờ đạt nguồn là `0`, tín chỉ môn và mức thiếu của khối có dữ liệu.
4. Nếu giả định đậu, cho thấy chênh lệch **nếu môn thực sự đủ điều kiện được tính vào khối**. Nếu giả định rớt, không thêm tín chỉ. Đây là phép tính kịch bản có điều kiện; cờ `0` và việc môn nằm trong khối chưa chứng minh quy tắc xét được đáp ứng.
5. Môn đã có lần đạt, lịch sử điểm thiếu/chưa rõ, môn nằm ở nhiều dòng/khối, ngoài CTĐT hoặc thiếu thông tin được báo riêng; không tự phân bổ hay cộng thêm. Môn ngoài CTĐT không tự gán vào tự chọn tự do. Không dùng cách này để tính số môn còn thiếu hay điều kiện tốt nghiệp.

Trong dữ liệu mẫu, 10 mã trên lịch được xem xét: 5 mã đủ dữ liệu để tính chênh lệch giả định có điều kiện, 2 mã có kết quả đạt được ghi nhận nên cần xem lại, 3 mã không thấy trong các dòng tiến độ. Đây không chứng minh 10 mã đều là môn đăng ký hay 5 mã chắc chắn được tính vào khối. Các response chưa được xác thực thuộc cùng một sinh viên trong code hiện tại.

## Cần làm trước khi sử dụng thực tế

- Xác thực cùng sinh viên và nguồn dữ liệu; xác nhận danh sách môn đang học và kỳ hiện tại.
- Kiểm chứng ý nghĩa các cờ và quy tắc phân bổ: môn thuộc nhiều khối, môn ngoài CTĐT, môn đã đạt rồi học cải thiện, điều kiện chuyên ngành, môn miễn/chuyển điểm.
- Chỉ chuyển dữ liệu vào solver sau khi quyết định cách ứng dụng và kiểm chứng các quy tắc; bản xem trước vẫn mang nhãn `conditional_preview_not_official_not_applied` và `ready_to_solve` vẫn là false.

Kiểm thử gồm giả định đậu/rớt, giữ nguyên lần đã đạt, không cộng hai lần khi nhiều khối, không tự gán môn ngoài CTĐT, và dữ liệu điểm thiếu/chưa rõ. Không ghi dữ liệu sinh viên thật ra file.
