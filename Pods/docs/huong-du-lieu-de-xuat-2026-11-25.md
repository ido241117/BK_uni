# Pods — một hướng dữ liệu đề xuất sau khảo sát

Ngày 25/11/2026 · Đề xuất thiết kế để bạn xem. Đây chưa phải hệ thống đã triển khai hoặc xác nhận hoàn chỉnh.

## Quyết định đề xuất

**Chọn hướng kết hợp có lưu dữ liệu cần thiết:** lấy tiến độ thật của sinh viên từ myBK khi sinh viên kết nối/đồng bộ; Pods lưu bản học tập đã chuẩn hóa cần cho tài khoản và phương án, cùng nguồn/phiên bản quan hệ môn từ đề cương đã kiểm tra. Khi giải, ghép dữ liệu đã đồng bộ, quan hệ phù hợp và giả định của sinh viên. Dữ liệu không rõ được đánh dấu và giải thích.

Không chọn mặc định sao chép toàn bộ CTĐT chung vào mô hình sản phẩm. 1.481 bản đã tải chỉ là kho nguồn để kiểm chứng; giữ hay xóa kho thô sau khảo sát sẽ quyết sau. Cũng không dựa vào việc đăng ký thử ở trang trường để tính quan hệ.

**Lý do:** một hồ sơ thực cho thấy tiến độ cá nhân đã có đủ khối/môn để đối chiếu với CTĐT tương ứng (18/18 ID khối, 95/95 cặp khối–môn); đề cương công khai có quan hệ `TQ`, `SHT`, `HT`, `KN` ở các ví dụ đã kiểm tra. Nhưng danh mục đề cương còn thiếu, nhiều phiên bản và myBK có thể không truy cập được. Giữ dữ liệu đã chuẩn hóa và nguồn phiên bản giúp sinh viên quay lại phương án đã lưu, xem khi nào đồng bộ, và giúp kiểm tra kết quả. Đây là đề xuất kỹ thuật, không chứng minh myBK luôn cập nhật hay khẳng định bản lưu luôn đúng.

## Nguồn và luồng

1. **Kết nối:** sinh viên xác thực vào myBK bằng phương án được thiết kế sau. Pods hiển thị thông tin sẽ dùng. Không mặc định lưu mật khẩu SSO; không đưa token vào log, solver hoặc bản chụp lộ trình.
2. **Đồng bộ cá nhân:** lấy mã/ID CTĐT, tiến độ khối–môn, bảng điểm và lịch theo kỳ đã xác định. Chuyển thành hồ sơ tối thiểu và từng lần học; tách dữ liệu nguồn, xác nhận của sinh viên và giả định. Lưu thời điểm/nguồn đồng bộ; UI phân biệt dữ liệu đã cũ, thiếu hoặc cần xác nhận.
3. **Đối chiếu CTĐT:** dùng mã/ID trường trả làm điểm xuất phát. Ghép ID khối và mã/ID môn khi nguồn tương ứng; chỉ xem sự khớp đã quan sát là bằng chứng cho một trường hợp. Môn ngoài chương trình, tương đương, chuyển đổi mã, ngành–chuyên ngành và dữ liệu thiếu được giữ riêng để kiểm tra. Nếu cần biết đầy đủ lựa chọn tự chọn mà tiến độ chưa cung cấp, tải bản CTĐT liên quan và ghi nguồn; chưa giả định tiến độ luôn đầy đủ.
4. **Quan hệ:** tra cứu danh mục đề cương theo môn; giữ ID, version, kỳ áp dụng, nội dung quan hệ gốc, thời gian và mức xác minh. Chọn bản phù hợp theo quy tắc có chứng cứ; khi chưa thể chọn hoặc nguồn thiếu/mâu thuẫn thì báo chưa xác minh. Không xem `null`, rỗng, lỗi hoặc không có đề cương tự động là “môn không có tiên quyết”.
5. **Giải:** tạo đầu vào gồm trạng thái sinh viên đã chuẩn hóa, khối/yêu cầu, quan hệ có căn cứ, kỳ và giả định; dùng CP-SAT. Độc lập kiểm tra kết quả. Đầu vào/result gắn ID phiên đồng bộ, nguồn quan hệ và phiên bản luật/solver để có thể giải thích.
6. **So sánh:** lưu phương án/giả định và thông tin cần cho việc đối chiếu, theo cách trải nghiệm sẽ thống nhất. Nếu dữ liệu nguồn thay đổi, cho thấy kết quả cũ dùng dữ liệu nào và cho sinh viên chọn cập nhật lại. Cách và thời gian lưu cụ thể chưa chốt.

Không gửi email, họ tên, MSSV, token hoặc mật khẩu xuống solver khi không cần. API học tập cần dữ liệu nhận diện để gọi myBK; dữ liệu giải có thể dùng mã nội bộ và mã môn.

## Bảng dữ liệu đề xuất

Đây là mô hình nghiệp vụ cần cụ thể hóa, chưa phải schema SQL đã triển khai:

| Nhóm | Nội dung tối thiểu | Vai trò |
| --- | --- | --- |
| Tài khoản/định danh | ID Pods, định danh đăng nhập theo phương thức sẽ chọn | Sở hữu và phân quyền dữ liệu; Google và SSO trường có thể tách riêng. |
| Kết nối và đợt đồng bộ | Chủ sở hữu, nguồn, thời điểm, tình trạng, mã CTĐT, phiên bản và lỗi đã làm sạch | Biết dữ liệu lấy từ đâu, không lưu bí mật trong log. |
| Tiến độ và lần học | ID khối nguồn, mã môn, ngưỡng và trạng thái xét theo tiến độ; từng lần học theo kỳ/kết quả; xác nhận của sinh viên | Phân biệt chưa học, rớt, đã đạt, đang học và cải thiện. Không ép mọi trường hợp về một trạng thái duy nhất. |
| Quan hệ/đề cương | Mã môn, môn liên quan, mã quan hệ gốc, ID phiên bản đề cương, kỳ nguồn, thời điểm, trạng thái xác minh | Dùng bổ sung tiên quyết/song hành; giữ nguồn và sự không chắc chắn. |
| Kịch bản và lần giải | Lựa chọn kỳ hè, đậu/rớt môn đang học, thay đổi môn, giả định khác, ID nguồn/luật/solver, trạng thái và kết quả | Giải lại và so sánh. Chưa chốt cách hiển thị/lưu nhiều phương án. |
| Điều kiện và nguồn bổ sung | Điều kiện tốt nghiệp, chuyên ngành, môn ngoài CTĐT, môn tương đương, dữ liệu CTĐT cần dùng | Chỉ đưa vào khi đã xác định ý nghĩa và nguồn; hỗ trợ trạng thái không biết. |

Khi myBK chưa truy cập được, đề xuất cho sinh viên **xem bản đã đồng bộ/lộ trình đã lưu nếu có**, kèm thời gian và trạng thái dữ liệu; không nói đó là kết quả mới. Điều kiện cho phép giải lại bằng dữ liệu cũ cần đánh giá cùng độ đầy đủ nguồn và trải nghiệm, chưa tự chốt.

## Kiểm tra trang đăng ký học phần

Đã đọc trang `GET /dkmh/dangKyMonHocForm.action` bằng phiên do bạn cung cấp. Mã trang có AJAX `POST dangKy.action` để đăng ký nhóm lớp và nhận response; có các action dạng `get...` cho danh sách, nhóm lớp, tiến độ hoặc kết quả. Không thấy bảng quan hệ môn trong HTML/JavaScript được đọc. **Chưa kiểm tra được xử lý máy chủ và chưa chứng minh trường lưu quan hệ theo CTĐT hay có endpoint đọc riêng.** Việc trường cảnh báo khi đăng ký cho thấy hệ thống có thể kiểm tra điều kiện, nhưng không tự chứng minh có API cho Pods lấy đủ quan hệ.

Không gửi `POST dangKy.action` hoặc action xác nhận/xóa/hiệu chỉnh trong khảo sát. Các URL có chữ `get` vẫn dùng POST trong mã trang; chưa khẳng định an toàn hoặc chức năng trả về nếu chưa kiểm chứng.

## Kiểm kê thực tế

Chi tiết trong [thống kê nguồn Pods](thong-ke-nguon-pods.md):

- Schema nguồn local: 6 bảng, gồm bảng marker; 1.481 bản danh mục và 1.481 bản chi tiết; 16.294 khối, 73.910 dòng môn–khối, 15.694 dòng kế hoạch.
- 35 bản không có khối, 41 bản không có môn trong khối, 1.123 bản không có kế hoạch riêng. Trong 1.123 bản không có kế hoạch riêng có 325 bản có CTĐT cha và 798 bản không có cha. Con số không đủ kết luận sai, kế thừa hợp lệ hay thiếu kế hoạch.
- 3.045 mã môn phân biệt từ các nhóm/kế hoạch; 1.828 mã có ít nhất một bản đề cương trong danh mục, 1.217 mã chưa thấy. Không quy đổi thành số môn có/không có tiên quyết.
- Quét tên trường đệ quy trong toàn bộ 1.481 response CTĐT không thấy các tên chứa `prereq`, `coreq`, `tienquyet`, `songhanh` hoặc `monhocdieukien`. Đây chỉ là phép kiểm tra các tên trường đó, không chứng minh myBK không có dữ liệu quan hệ ở nguồn khác hoặc dưới cách mã hóa khác.
- Trường hợp CTĐT của bạn: 89/95 mã môn trong khối có ít nhất một bản trong danh mục đề cương; 88 trong số 89 mã có hơn một phiên bản. Đây là đối chiếu **danh mục**, không chứng minh mỗi bản hợp lệ hay đủ quan hệ.
- `trainingLevel=DH` và `trainingType=CQ` là bộ lọc của 1.481 bản; `program` là trường khác, có 724 bản mã CQ cùng các loại khác. Chưa coi tất cả là đối tượng cuối của Pods.

## Trước khi triển khai

1. Kiểm tra ý nghĩa `TQ`, `SHT`, `HT`, `KN`, các mối quan hệ theo từng phiên bản và trường hợp nhiều bản/nguồn mâu thuẫn; đo độ phủ với đúng các CTĐT mục tiêu.
2. Kiểm tra các môn không có đề cương, điều kiện tốt nghiệp, khối tự chọn tự do, môn tương đương, ngành–chuyên ngành và chương trình K25 dùng K24 theo căn cứ trường.
3. Xác nhận trải nghiệm với dữ liệu chưa đầy đủ và cách lưu phương án, thời gian lưu, quyền riêng tư; quyết định frontend/backend/db cụ thể sau khi hợp đồng dữ liệu được duyệt.
4. Chỉ khi có ca kiểm thử đáp án rõ và nguồn quan hệ đủ căn cứ mới đưa chúng vào solver. Đánh giá tốc độ, giới hạn truy cập và phương án xử lý khi myBK lỗi; không hứa dữ liệu toàn diện ngay.
