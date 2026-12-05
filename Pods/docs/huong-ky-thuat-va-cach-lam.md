# Pods — hướng kỹ thuật và cách làm

Ngày 25/11/2026. Trạng thái: đề xuất ban đầu, cần điều chỉnh theo trải nghiệm và kết quả kiểm chứng; chưa phải lựa chọn kỹ thuật bất biến.

## Mục tiêu

Phát triển một sản phẩm hỗ trợ sinh viên xem, điều chỉnh và so sánh lộ trình tốt nghiệp. Dễ tìm và sửa lỗi; có thể chạy local khi phát triển và triển khai lên môi trường production khi sẵn sàng. Không giả định sẽ giữ nguyên kiến trúc hoặc luật của BK_uni.

## Hướng đề xuất

- **Giao diện:** React + TypeScript. Chưa chốt Vite hay React framework, và chưa chốt cơ chế đăng nhập.
- **Backend:** Python + FastAPI, có ranh giới rõ giữa API, dữ liệu, quy tắc và tính lộ trình.
- **Bộ giải:** tiếp tục nghiên cứu sử dụng CP-SAT từ BK_uni; kiểm tra quy tắc, dữ liệu, ca thử và khả năng giải thích trước khi đưa vào Pods.
- **Thêm Clingo sau:** định nghĩa dữ liệu đầu vào, kết quả và trạng thái chung cho ứng dụng; từng bộ giải có lớp chuyển đổi riêng. Đây là hướng thiết kế, chưa hứa có thể hoán đổi chính xác mọi trường hợp nếu hai bộ giải chưa thực hiện cùng quy tắc và ưu tiên. So sánh bằng các ca kiểm thử chung khi triển khai.
- **Database:** PostgreSQL riêng cho Pods. Lúc phát triển có thể chạy local; production sử dụng dịch vụ phù hợp. Cách chuyển dữ liệu từ BK_uni và lựa chọn nhà cung cấp để sau khi khảo sát.
- **Tính toán:** kiểm soát thời gian, tài nguyên và trạng thái tính; kiểm tra tải thực tế trước khi quyết định có cần tiến trình riêng hoặc hàng đợi. Không xem timeout là chắc chắn không có lời giải.

Khảo sát sơ bộ: `pipeline/planner` của BK_uni đã có cả CP-SAT, adapter cho engine ASP/Clingo và một bộ kiểm tra kết quả. Đây là điểm khởi đầu để tìm hiểu chứ chưa xác nhận hai bộ giải tương đương hay sẵn sàng production; tài liệu cũ có những đoạn ghi trạng thái khác thời điểm, cần đối chiếu với code và kiểm thử thực tế.

Đây là một hệ thống ứng dụng có các phần được tách rõ, không mặc định tách thành nhiều dịch vụ triển khai độc lập từ đầu.

## Dễ tìm lỗi và đáng tin

- Tách dữ liệu myBK, dữ liệu chương trình, luật, bộ giải và kết quả; ghi rõ nguồn và các giả định quan trọng.
- Có các ca xếp môn nhỏ với kết quả biết trước, trường hợp không giải được và kiểm tra kết quả độc lập, bao gồm tình huống dữ liệu thiếu hoặc không chắc.
- Phân biệt lời giải tìm được, tối ưu đã chứng minh, không khả thi, hết thời gian và lỗi; chỉ giải thích nguyên nhân khi có cơ sở.
- Ghi log có ngữ cảnh để lần lỗi, tránh ghi mật khẩu, token hoặc dữ liệu cá nhân không cần thiết.
- Xem lại ranh giới tài khoản, quyền truy cập, bảo vệ dữ liệu và SSO trước khi có người dùng thật.

## Cách làm để không mất ngữ cảnh

1. `ban-mo-ta-san-pham.md`: điều đã chốt về sản phẩm, đề xuất và vấn đề còn mở.
2. `dinh-huong-trai-nghiem-va-giao-dien.md`: hành trình và định hướng giao diện; nguyên mẫu trong `prototype/` chỉ để trao đổi.
3. File này: hướng kỹ thuật, các giả định và quyết định còn mở.
4. Khi bắt đầu một phần, ghi mục tiêu, điều đã kiểm tra, kết quả, việc còn lại và quyết định quan trọng vào tài liệu phù hợp; không dựa riêng vào trí nhớ hội thoại. Thông tin cá nhân và bí mật không ghi vào tài liệu công khai.
5. Tự quyết các chi tiết dễ điều chỉnh trong phạm vi đã thống nhất, đánh dấu là đề xuất. Hỏi bạn khi quyết định ảnh hưởng đáng kể tới trải nghiệm, dữ liệu, bảo mật hoặc hướng sản phẩm, hay khi chưa có đủ căn cứ.

## Trình tự đề xuất

1. Rà code và kiểm thử CP-SAT cũ, xác định phần có thể dùng lại và chỗ chưa đáng tin; song song làm rõ định dạng dữ liệu lộ trình tối thiểu.
2. Dựng nền Pods riêng và một lát cắt chạy được bằng dữ liệu mẫu: xem lộ trình, thử một giả định đơn giản và nhận kết quả có kiểm chứng. Xác định rõ điều gì chỉ là dữ liệu mẫu.
3. Phát triển dần các thao tác, dữ liệu chương trình, kết nối myBK, tài khoản và lưu phương án theo thứ tự phù hợp; kiểm tra bằng dữ liệu thật khi có cách truy cập an toàn.
4. Hoàn thiện các yêu cầu vận hành production và kiểm thử trước khi triển khai. Mỗi lát cắt đều chạy, kiểm tra và báo trạng thái thật.

## Chưa chốt

Phương thức xác thực và mức hỗ trợ SSO trường; chính sách dùng/lưu dữ liệu; giao diện cuối; framework và cấu trúc cụ thể của frontend; database hosting; phạm vi luật/ưu tiên và sự khác nhau giữa các bộ giải; cách lưu và so sánh phương án; hạ tầng và chi phí. Không đợi chốt tất cả mới khảo sát và triển khai phần độc lập.
