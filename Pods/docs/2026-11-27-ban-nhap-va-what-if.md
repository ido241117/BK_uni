# Bản nháp học tập và what-if

## Ý định sản phẩm

Sinh viên có một bản nháp về các kỳ từ hiện tại đến khi dự kiến hoàn thành: xem kỳ tới nên học gì và các kỳ sau thay đổi thế nào. Khi đăng ký môn, có điểm hoặc biết môn không mở lớp, sinh viên cập nhật giả định rồi tính lại. Bản nháp thể hiện điều sinh viên muốn thử, tách biệt với dữ liệu thực tế đồng bộ từ myBK.

Người dùng muốn thoải mái thử phương án: dời môn và xem lý do nếu không hợp lệ, chỉnh giả định đạt/rớt, kỳ học, tín chỉ và sau này so sánh phương án. Không ngầm thay đổi dữ liệu thật của trường. Kết quả là dự kiến, không tự khẳng định đủ điều kiện tốt nghiệp hay chắc chắn có lớp mở.

## Điều chỉnh khối

Sinh viên muốn thử đổi khối cho các môn, bao gồm môn đã học và môn trên thời khóa biểu. Đề xuất tương tác: từ dòng môn ở tổng quan hoặc bản nháp, mở hộp chọn khối; thao tác này chỉnh phân bổ trong bản nháp và cần được chuyển xuống bước tính lại, đồng thời vẫn cho xem phân loại myBK. Có thể thêm kéo thả sau, kèm cách chọn bằng bàn phím. Cần tiếp tục xử lý môn xuất hiện ở nhiều khối, môn ngoài CTĐT/tín chỉ tự do, môn đang học và kết quả không hợp lệ. Không khẳng định thay đổi ở Pods đã được trường công nhận.

Bước thử đầu tiên: các môn hiện trên lịch, dự kiến đạt, có một khối tự chọn dạng danh sách khớp nguồn và đủ tín chỉ có thể được chọn tính vào tự chọn tự do khi giải. Pods bỏ đóng góp giả định tại khối cũ, tính lại số thiếu khối cũ và trừ phần được tính khỏi tín chỉ tự do còn thiếu; số dư được báo riêng. Lựa chọn không lưu qua phiên, chưa hỗ trợ môn đã hoàn thành, môn ngoài tiến độ, rớt hoặc kéo thả; không xác nhận quy tắc trường hay công nhận chính thức.

## GPA là một phần của bản nháp

Hai nhu cầu đã nêu:

1. Nhập điểm dự kiến cho môn đang học hoặc được xếp trong kế hoạch và xem GPA tích lũy có thể thay đổi thế nào qua các kỳ.
2. Chọn một mức GPA mục tiêu ở cuối một kỳ, rồi tìm phương án điểm dự kiến cho các môn để đạt mục tiêu, hoặc giải thích khi chưa đủ dữ liệu/không khả thi.

Đây là yêu cầu sản phẩm, **chưa được triển khai**. Trước khi tính cần xác minh quy tắc GPA, thang điểm, môn được tính, học lại/cải thiện và dữ liệu tích lũy thực tế; không tự giả sử GPA chỉ là trung bình cộng hoặc mọi môn đều tính. Mục tiêu GPA có thể có nhiều tổ hợp điểm, nên không tự khẳng định tồn tại một mức tối thiểu độc lập cho từng môn nếu chưa xác định cách diễn đạt và ràng buộc. Giữ điểm giả định tách khỏi điểm myBK và không ghi đè kết quả thực.

## Hướng trải nghiệm

Ưu tiên vùng làm việc lộ trình chiếm phần lớn màn hình, các kỳ nằm dọc với môn bên phải; các thông tin chi tiết và thao tác phụ mở theo nhu cầu. Tận dụng màn hình nhưng vẫn thích ứng điện thoại. Ít chữ phụ, tương phản rõ ở cả sáng và tối, màu có sức sống nhưng không neon; giữ nét mềm và vui đã thống nhất.

## Trạng thái 27/11/2026

Trang đã đưa bản thử lên trước và thu bảng khối/điều kiện vào mục mở rộng, có đường dẫn đến bảng điểm. Kết quả được sắp thành hàng theo kỳ. Hiện mới tạo phương án thử; chưa có giao diện dời môn, sửa trực tiếp bản nháp, lưu, so sánh hoặc tính GPA. Cần tiếp tục kiểm thử luồng thật và hoàn thiện solver, dữ liệu, UX theo từng bước; không gọi bản hiện tại là sản phẩm hoàn chỉnh.
