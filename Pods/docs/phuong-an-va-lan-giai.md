# Phương án và lần giải trong Pods

Ngày 25/11/2026. Đã tạo các bảng nền trong PostgreSQL local, chưa có API lưu phương án và chưa đưa tính năng này vào giao diện.

## Cấu trúc

- `pods_planning.scenario`: danh tính phương án, chủ sở hữu dạng UUID, tên và thời gian tạo. Đây không phải tài khoản đăng nhập; cách xác thực Pods vẫn chưa chốt.
- `pods_planning.scenario_revision`: từng lần lưu lựa chọn của phương án. Mỗi bản gắn phiên bản CTĐT, hợp đồng dữ liệu và nội dung lựa chọn; không cập nhật đè, thay vào đó thêm bản mới. Ràng buộc duy nhất theo số revision giúp phát hiện hai lần ghi cùng số; ứng dụng sau này phải xử lý xung đột khi nhiều thiết bị lưu đồng thời.
- `pods_planning.solve_run`: một kết quả giải đã hoàn tất gắn với đúng revision và chủ sở hữu, lưu tên/phiên bản solver và trạng thái. `timeout`, `infeasible`, `feasible`, `optimal`, `error` và `unknown` được giữ riêng; hết thời gian không đồng nghĩa không có nghiệm. Đang chạy chưa có mô hình job và không được giả làm kết quả hoàn tất.
- Revision và kết quả giải không cho sửa bằng `UPDATE`; có thể xóa theo phương án trong thiết kế hiện tại. Việc xóa dữ liệu và thời hạn lưu cần được quy định trong sản phẩm trước production.

`student_sync_id` có thể rỗng; nếu được cung cấp thì đã có khóa ngoại và kiểm tra snapshot đã chốt của cùng chủ sở hữu, đúng phiên bản CTĐT. **Chưa thể bảo đảm tái tạo kết quả** chỉ bằng cấu trúc hiện tại: còn cần adapter lưu đồng bộ, phiên bản luật, đầu vào đủ và chính sách lưu dữ liệu. Không ghi token, mật khẩu SSO hay response cá nhân đầy đủ vào JSON phương án/kết quả. `result_data` là dữ liệu nhạy cảm tiềm ẩn, cần thiết kế nội dung tối thiểu và phân quyền trước khi lưu kết quả thật. Xem [kết nối myBK ban đầu](ket-noi-mybk-ban-dau.md).

## Ranh giới truy cập

Ràng buộc khóa ngoại ngăn nối revision hoặc lần giải với chủ sở hữu khác ở mức dữ liệu. Chúng **không tự xác thực người gọi và không ngăn một kết nối database có toàn quyền đọc bản ghi của người khác**. Trước production cần tài khoản/phiên xác thực, kiểm tra chủ sở hữu trên mọi thao tác, phân quyền database và kiểm thử rò rỉ dữ liệu giữa người dùng. Chưa công bố endpoint hay ghi dữ liệu sinh viên thật.

## So sánh

`backend/pods/scenario_compare.py` so sánh lựa chọn của hai bản trong bộ nhớ: kỳ, tín chỉ mong muốn, giả định đậu/rớt, môn dời và kỳ mục tiêu. Nó trả cả các xung đột trực tiếp của từng phương án. Đây là so sánh đầu vào, **chưa so sánh kỳ tốt nghiệp hay môn đổi kỳ từ kết quả solver** vì hợp đồng kết quả và solver chưa được hoàn thiện.

## Kiểm thử local

`tools/kiem-tra-bang-phuong-an.cjs` tạo dữ liệu giả trong một transaction rồi rollback; kiểm tra hai revision/lần giải, trạng thái timeout và vô nghiệm, chống nối chéo chủ sở hữu, ngăn sửa revision và phát hiện số revision trùng. Không lưu bản ghi sinh viên thật. Script tạo bảng là `tools/tao-bang-phuong-an.cjs`.
