# Thiết kế dữ liệu Pods: CTĐT, tiến độ và lộ trình

Ngày 25/11/2026. Đây là thiết kế để tiếp tục xây dựng, không phải khẳng định toàn bộ các bảng dưới đây đã được tạo. Các bảng CTĐT ứng dụng đã được tạo tại `pods_catalog` và nhập từ ảnh chụp 132 CTĐT; phần sinh viên và lộ trình chưa được tạo. Dữ liệu và quy tắc vẫn phải được đối chiếu trước khi coi là đáng tin cho một sinh viên cụ thể.

Response tiến độ cá nhân hiện mới có mẫu thật của một sinh viên KHMT. Dùng mẫu này để phát triển bước đầu, giữ ID và giá trị nguồn, xử lý dữ liệu thiếu hoặc định dạng chưa biết và báo trường hợp không hiểu. Không mặc định đã kiểm chứng mọi ngành; khi có mẫu khác thì bổ sung kiểm thử trước khi khẳng định hỗ trợ ngành đó.

## 1. Bức tranh chung

1. **Chương trình chung:** mỗi CTĐT có mã nguồn, các bản dữ liệu theo thời điểm, danh sách môn, khối, chuyên ngành, điều kiện và quan hệ giữa các môn. Hai CTĐT có thể dùng cùng mã môn nhưng có quan hệ hoặc yêu cầu khác nhau.
2. **Tiến độ cá nhân:** mỗi lần kết nối myBK tạo một lần đồng bộ. Kết quả bao gồm mã CTĐT, khối, môn và tình trạng xét trong từng khối; kết quả học tập và môn đang học được ghi nhận riêng. Phần này thuộc về sinh viên, không sửa CTĐT chung.
3. **Lộ trình:** từ một bản CTĐT, một lần đồng bộ và những lựa chọn của sinh viên, Pods tạo phương án và gọi bộ giải. Một người có thể có nhiều phương án để so sánh; thay giả định không làm đổi dữ liệu thực hay phương án khác.

## 2. Các bảng ứng dụng dự kiến

Tên dưới đây thể hiện vai trò; không lấy các bảng nguồn `pods_source` hoặc `pods_academic_source` làm schema ứng dụng hoàn chỉnh.

| Nhóm | Thực thể | Nội dung chính |
| --- | --- | --- |
| Chương trình | `curriculum` | ID riêng của Pods, mã CTĐT myBK, tên, khoa/ngành và thông tin định danh nguồn. Mã myBK được tra chính xác, không suy ra từ năm tuyển sinh. |
| Chương trình | `curriculum_version` | Một bản nội dung CTĐT, gắn nguồn, thời điểm, trạng thái kiểm chứng và số tín chỉ khi biết. Cập nhật nguồn tạo bản mới; không âm thầm thay đổi bản đã dùng giải. |
| Chương trình | `course`, `curriculum_course` | Danh mục mã môn và liên kết môn thuộc từng bản CTĐT; tên, tín chỉ hoặc kỳ gợi ý theo chương trình nếu nguồn có. Không đoán môn bắt buộc chỉ vì không thuộc một khối tự chọn. |
| Chương trình | `specialization`, `requirement_group`, `group_course` | Chuyên ngành; khối cha/con, loại, ngưỡng tín chỉ/số môn, phạm vi lựa chọn; các môn thuộc từng khối. Cho phép môn xuất hiện ở nhiều khối và giữ ID nguồn để đối chiếu. |
| Chương trình | `course_relation` | CTĐT phiên bản nào, môn nào, môn liên quan nào, loại điều kiện, nguồn, trạng thái kiểm chứng. Giữ riêng tiên quyết, song hành, học trước, khuyến nghị; chưa suy diễn cách xử lý các loại ngoài những luật đã xác nhận. |
| Chương trình | `curriculum_requirement`, `source_evidence` | Điều kiện tốt nghiệp/phân loại khác và căn cứ dữ liệu; lưu tham chiếu nguồn, phiên bản, thời điểm và trạng thái đã kiểm tra. Không tự chuyển văn bản thành luật solver. |
| Sinh viên | `account`, `student_profile` | Chủ sở hữu và thông tin tối thiểu của sinh viên; liên kết đăng nhập Pods và kết nối myBK là hai việc riêng. Cách đăng nhập chưa chốt. |
| Sinh viên | `student_sync` | Một lần nhận dữ liệu myBK, thời gian, tình trạng từng nguồn và mã CTĐT thực tế. Chỉ công bố bản đồng bộ khi biết nguồn nào thành công hay thiếu; không xem thiếu dữ liệu là rỗng. |
| Sinh viên | `student_group_progress`, `student_group_course` | ID, tên, loại và ngưỡng khối từ myBK; môn, trạng thái xét và dữ liệu liên quan theo khối trong lần đồng bộ. Một môn có thể có nhiều dòng trong các khối khác nhau. |
| Sinh viên | `course_attempt`, `current_enrollment` | Các lần học/kết quả và thông tin đang học theo kỳ/nguồn. Không gộp mất lịch sử học lại hoặc cải thiện; một môn trên lịch có nhiều dòng hoạt động không tự trở thành nhiều môn. |
| Lộ trình | `plan_scenario`, `scenario_term`, `scenario_course_choice` | Phương án gắn với chủ sở hữu, bản CTĐT và lần đồng bộ; các kỳ được học, bật từng kỳ hè, tín chỉ mong muốn/giới hạn, môn được chọn hoặc dời, giả định đậu/rớt. |
| Lộ trình | `plan_run`, `plan_item`, `plan_issue` | Mỗi lần giải giữ phiên bản đầu vào, solver, kết quả, kỳ/môn và giải thích. Ghi nhận chưa giải được, dữ liệu thiếu và xung đột; không biến hết thời gian chạy thành kết luận vô nghiệm. |

Các bảng và ràng buộc chi tiết cần được kiểm thử trên dữ liệu thực trước khi xem là hoàn thiện; chưa tạo tài khoản, lưu điểm hoặc kết nối SSO trong bước thiết kế này.

## 3. Nguyên tắc liên kết và xử lý

### CTĐT và khóa

- Tìm theo mã CTĐT myBK trả cho sinh viên. Nếu tìm thấy bản phù hợp, ghi rõ bản được dùng; nếu không hoặc có nhiều khả năng, thông báo chưa xác định. Không tự thay mã K25 bằng K24 chỉ theo năm: sử dụng mã thực tế hoặc một ánh xạ có căn cứ và lưu nguồn.
- Một danh mục chung của Pods có thể dùng lại mã môn; điều kiện môn và việc thuộc CTĐT luôn gắn với phiên bản CTĐT. Không lấy điều kiện của chương trình này tự áp cho chương trình khác.
- Quan hệ nhiều điều kiện, lựa chọn A **hoặc** B, môn tương đương và các luật đặc biệt phải được biểu diễn theo cấu trúc khi có căn cứ. Một danh sách cặp môn không mặc định giải thích được logic AND/OR hay mọi ngoại lệ.

### Khối cá nhân và khối chương trình

- Giữ cả hai bản: khối trong CTĐT chung và khối/tình trạng xét myBK trả cho sinh viên. Ưu tiên đối chiếu bằng ID nguồn, mã chương trình và các thông tin khác có thể kiểm chứng; không ghép chỉ vì hai khối trùng tên.
- Nếu khác môn, ngưỡng hoặc trạng thái, lưu khác biệt và chỉ ra dữ liệu nào đang được dùng. Bản của sinh viên phản ánh tiến độ xét của myBK; không tự suy ra đã giải quyết mọi quy tắc phân bổ hay điều kiện tốt nghiệp.
- Nếu thiếu ID khối hoặc không ghép chắc chắn, giữ dòng gốc và báo chưa đối chiếu được; không tự xóa dữ liệu hay khẳng định lỗi ở trường.

### Điểm và đang học

- Giữ các lần học và nguồn kết quả. Một môn từng đậu rồi xuất hiện trên lịch kỳ mới có thể là học cải thiện; không xóa kết quả cũ hoặc tự kết luận lý do.
- Sinh viên có thể thử giả định đậu/rớt cho môn đang học trong một phương án. Đây là giả định để tính, không thay thế kết quả thật. Lịch học là một nguồn xác định môn đang học, nhưng chưa được coi chắc chắn là danh sách đăng ký đầy đủ.

### Lộ trình và giải lại

- Mặc định không học hè; sinh viên chủ động bật từng kỳ hè. Sinh viên có thể đặt mục tiêu tốt nghiệp, mức tín chỉ theo kỳ và thay đổi các lựa chọn được hỗ trợ.
- Có thể dời môn kể cả khi vị trí mới vi phạm; Pods giải thích điều kiện liên quan. Việc dời không tự giải lại: người dùng bấm nút giải lại sau khi chỉnh.
- Bộ giải dùng bản đầu vào đã đóng băng của lần chạy; kết quả cũ không âm thầm thay đổi khi đồng bộ dữ liệu hoặc sửa phương án. Muốn so sánh, giữ các phương án/lần giải cùng giả định và chỉ ra khác biệt.
- Thiết kế một hợp đồng đầu vào/kết quả độc lập với CP-SAT; nếu sau này thêm Clingo thì viết adapter riêng và kiểm tra từng luật, không coi hai solver đương nhiên tương đương.

## 4. Quy tắc đưa dữ liệu xuống solver

Đầu vào gồm: bản CTĐT và môn/khối/điều kiện đã được chọn; tình trạng học tập và khối cá nhân từ một lần đồng bộ; các kỳ có thể học và lựa chọn của phương án; quan hệ và luật có căn cứ cùng mức xác minh. Gắn ID/phiên bản và nguồn cho từng nhóm dữ liệu để giải thích kết quả.

Chỉ xác nhận lộ trình đạt các điều kiện **đã được mô hình hóa và đủ dữ liệu**. Nếu điều kiện, quan hệ hoặc ánh xạ CTĐT thiếu/chưa được kiểm chứng thì ghi rõ phạm vi kết quả; quyết định chặn hoặc cho phép giải sơ bộ cần dựa trên mức độ thiếu và không được khẳng định sinh viên chắc chắn đủ điều kiện tốt nghiệp.

## 5. Thứ tự triển khai

1. Tạo schema ứng dụng và bước chuyển dữ liệu từ ảnh chụp 132 CTĐT; giữ nguồn, phiên bản, kiểm tra liên kết và không phá dữ liệu gốc.
2. Dùng vài chương trình cấu trúc khác nhau để đối chiếu khối, chuyên ngành, quan hệ và nguồn; đặc biệt kiểm tra một trường hợp K25 và CTĐT KHMT 2023.
3. Tạo mô hình đồng bộ cá nhân và đối chiếu khối bằng dữ liệu thử đã ẩn danh; chưa cần chốt Google hay đăng nhập SSO của Pods.
4. Tạo phương án và hợp đồng solver; thử giả định đậu/rớt, kỳ hè, dời môn và giải thích khác biệt.

Hiện `pods_academic_source` chứa dữ liệu nguồn từ ảnh chụp; `pods_catalog` là danh mục ứng dụng tách riêng đã nhập 132 chương trình, 584 khối và 5.474 quan hệ. Quan hệ đang có trạng thái `unverified`. Các bảng sinh viên và phương án vẫn chưa triển khai.
