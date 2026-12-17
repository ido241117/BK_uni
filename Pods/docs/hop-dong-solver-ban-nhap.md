# Hợp đồng đầu vào solver — bản nháp 0.1

Ngày 25/11/2026. `backend/pods/solver_input.py` tạo một bản đầu vào để kiểm tra việc ghép nguồn, **chưa gọi solver**, chưa áp luật học vụ và luôn đặt `ready_to_solve=false`.

## Các phần

- `catalog`: một phiên bản CTĐT đã chọn, mã nguồn, nguồn nhập và trạng thái kiểm chứng; môn, khối và môn trong khối, chuyên ngành, phân loại, quy định văn bản và quan hệ môn. Các nhãn và phạm vi của nguồn được giữ nguyên, chưa coi là điều kiện cứng.
- `student`: các dòng khối/môn của tiến độ và trạng thái thô cần xét, tách khỏi từng lần học và môn có trên lịch. Nguồn điểm và nguồn lịch được ghi trạng thái riêng: một nguồn thiếu không bị biến thành danh sách rỗng đã đồng bộ. Điểm số, tên và MSSV không đưa xuống hợp đồng này. Các dòng thiếu ID khối vẫn được giữ để kiểm tra. Chưa có bước xác thực các response thuộc cùng sinh viên; hợp đồng báo rõ giới hạn này.
- `scenario`: danh sách kỳ, lựa chọn tín chỉ theo kỳ, kỳ tốt nghiệp mục tiêu, vị trí môn được dời và giả định đậu/rớt do sinh viên chọn cho môn đang học. Kỳ hè mặc định tắt nếu không được bật. Giả định lưu riêng, không ghi đè kết quả học tập. Bản nháp chưa áp các lựa chọn này vào solver; mỗi loại có cảnh báo tương ứng. Cấu trúc từ chối thuộc tính chưa hỗ trợ, tránh âm thầm bỏ yêu cầu.
- `issues`: những việc còn thiếu hoặc cần kiểm tra, gồm CTĐT/quan hệ chưa xác minh, ánh xạ khối sinh viên chưa xác minh, thiếu nguồn điểm/lịch và tình trạng lịch cần sinh viên xác nhận. Đây là báo cáo tình trạng dữ liệu, chưa phải lời giải thích của solver.

Script `tools/doc-danh-muc-solver.cjs` chỉ đọc một bản CTĐT trong PostgreSQL Pods, không đọc hồ sơ sinh viên. Phải có đúng một bản theo mã và ID bản nếu cần; có nhiều bản thì không tự chọn bản mới nhất. Builder yêu cầu mã CTĐT trong tiến độ khớp chính xác bản chọn.

## Kiểm tra trên dữ liệu hiện có

Đã thử trong bộ nhớ: CTĐT KHMT 2023 có 96 môn, 10 khối và 37 quan hệ trong danh mục BK_uni; mẫu tiến độ có 19 khối nguồn. Hai tập khối này đến từ hai hệ thống định danh khác nhau, **chưa có ánh xạ được xác minh**, không so sánh số lượng rồi tự kết luận một bên sai. Mẫu response điểm có 55 dòng, mẫu lịch có 11 dòng cho 10 mã ở kỳ 20261; 2 mã trong lịch cũng có lần học từng đạt, cần xác nhận lý do. Một kịch bản thử giả định rớt vẫn giữ nguyên lịch sử đạt. Đây là kiểm tra mẫu, chưa xác thực response thuộc cùng sinh viên và chưa áp giả định vào solver. Kết quả chưa sẵn sàng giải; không ghi thông tin sinh viên ra file.

`backend/pods/remaining.py` tính chênh lệch theo số myBK báo cho từng khối, không tự kết luận điều kiện tốt nghiệp. Thiếu, sai hoặc mâu thuẫn số của cùng khối được giữ là chưa rõ và báo để kiểm tra. Trong mẫu, khối tự chọn tự do báo yêu cầu 9, đạt 3, chênh lệch 6 TC. Với môn trên lịch, code giữ lịch sử điểm tách khỏi giả định của phương án; mặc định giả định đậu theo yêu cầu sản phẩm, nhưng lịch vẫn cần xác nhận và giả định chưa được trừ vào tiến độ hay đưa thành kết quả học thật. Danh sách lịch có thể bao gồm hoạt động không phải môn đăng ký.

`backend/pods/progress_preview.py` bổ sung phép tính **nếu đậu và tín chỉ được tính vào khối** với những dòng đủ thông tin, giữ các trường hợp mơ hồ riêng. Đây không cập nhật tiến độ hay áp vào solver. Xem [xem trước tiến độ có điều kiện](xem-truoc-tien-do-co-dieu-kien.md).

Đã bổ sung so khớp trường định danh giữa response thông tin sinh viên, điểm và lịch; tiến độ mẫu không có ID sinh viên trong từng dòng. Việc các trường trùng nhau chưa phải xác thực phiên. Nếu thấy ID nguồn điểm/lịch khác thông tin sinh viên, hợp đồng không tạo bản xem trước ghép tiến độ. Xem [kiểm tra nguồn myBK](kiem-tra-nguon-mybk.md).

## Việc còn lại trước khi giải

1. Kiểm chứng cách sử dụng trực tiếp khối nguồn myBK cùng đối chiếu mã môn với phiên bản CTĐT; giữ tình huống nhiều khối, môn ngoài CTĐT, tự chọn tự do và trường hợp không khớp. Ánh xạ khối chỉ là ứng viên, không tự động coi là chính thức.
2. Đồng bộ và xác thực các nguồn thuộc cùng sinh viên, điểm, lịch/kỳ hiện tại; xử lý học lại, cải thiện và giả định đậu/rớt theo từng phương án. Lịch có thể không đầy đủ; số dòng lịch không phải số môn đăng ký chắc chắn.
3. Thêm mô hình kỳ, tín chỉ, các môn sinh viên dời/khóa, khối tự chọn tự do dưới dạng số tín chỉ và các trường hợp chưa biết; phân biệt yêu cầu người dùng, dữ liệu nguồn và luật bắt buộc.
4. Xác minh quy định áp dụng và dữ liệu quan hệ, thiết kế adapter CP-SAT và bộ kiểm tra kết quả độc lập. Sau này Clingo dùng cùng hợp đồng khi đã làm rõ cách mỗi solver thực thi và kiểm tra tương đương.

Không sử dụng đầu vào nháp này để khẳng định sinh viên đủ điều kiện tốt nghiệp.

## Phương án chỉnh tay đang hỗ trợ

`backend/pods/scenario.py` giữ lựa chọn tín chỉ mong muốn/tối thiểu/tối đa theo kỳ, kỳ tốt nghiệp mục tiêu, môn dời và giả định đậu/rớt. Các giá trị tín chỉ của người dùng chưa được phân loại là cứng hay mềm, chưa áp thành luật, không tự thay quy định trường. Đã có bảng nền local cho phương án và revision, nhưng chưa có API lưu; so sánh các lựa chọn hiện chạy trong bộ nhớ. Xem [phương án và lần giải](phuong-an-va-lan-giai.md).

Một môn dời vào kỳ hè đang tắt vẫn được giữ lại cùng cảnh báo cụ thể; tương tự, kỳ mục tiêu không tồn tại hoặc khoảng tín chỉ mâu thuẫn được giữ lại để người dùng chỉnh. Đây mới là kiểm tra cấu trúc và vài xung đột trực tiếp, chưa kiểm tra tiên quyết, song hành, lịch mở môn hay tính khả thi. Cần chốt ý nghĩa khóa/dời môn khi giải lại trước khi chuyển chúng thành luật solver.
