# Pods — thiết kế dữ liệu và đầu vào bộ giải

Ngày 25/11/2026 · Bản thiết kế đề xuất để kiểm chứng, **chưa tạo database hay migration**.

## 1. Mục tiêu và phạm vi

Pods cần dữ liệu chương trình đáng tin để tính lộ trình, đồng thời lưu tiến độ của từng sinh viên và những phương án các bạn thử. PostgreSQL của Pods sẽ độc lập với database BK_uni đang dùng chung; dữ liệu chương trình cũ là một nguồn nhập để kiểm tra, không mặc định là đáp án cuối cùng.

Điểm xuất phát: [kiểm kê schema BK_uni](kiem-ke-database-bkuni.md), [rà soát 132 chương trình](soat-chuong-trinh-bkuni.md), dữ liệu myBK bạn cung cấp và code planner cũ. Việc rà soát đã kiểm tra một số liên kết và độ bao phủ; **chưa xác minh từng luật hoặc tính đầy đủ của mọi chương trình**.

## 2. Các nguyên tắc thiết kế đề xuất

1. Phân biệt dữ liệu chương trình được nhập, tình hình học tập thực tế, thay đổi do sinh viên tự khai và giả định khi lập lộ trình. Một giả định rớt không được ghi đè kết quả thực.
2. Giữ nguồn, thời điểm và phiên bản/đợt nhập của dữ liệu quan trọng. Lộ trình cần cho biết nó được tính từ dữ liệu và quy tắc nào.
3. Giữ các loại quan hệ môn của nguồn, kể cả loại chưa quyết định áp dụng vào bộ giải. Lịch sử từng mở môn không tự biến thành khẳng định sẽ mở trong tương lai.
4. Lưu được các lần học, học lại/cải thiện, miễn/chuyển điểm; không rút lịch sử về một trạng thái đơn giản duy nhất rồi mất thông tin.
5. Thiết kế tài khoản Pods độc lập với kết nối myBK; chưa mặc định cách xác thực hoặc cách duy trì phiên trường. Không đưa mật khẩu hay token vào dữ liệu solver và không mặc định lưu mật khẩu SSO.
6. CP-SAT và Clingo dùng một mô hình đầu vào/kết quả chung ở mức ứng dụng; bộ chuyển đổi cho mỗi solver xử lý sự khác biệt. Không mặc định cả hai có cùng luật.

## 3. Bản đồ dữ liệu

```mermaid
erDiagram
    CURRICULUM ||--o{ CURRICULUM_VERSION : co
    CURRICULUM_VERSION ||--o{ CURRICULUM_COURSE : gom
    COURSE ||--o{ CURRICULUM_COURSE : thuoc
    CURRICULUM_VERSION ||--o{ REQUIREMENT_GROUP : quy_dinh
    REQUIREMENT_GROUP ||--o{ GROUP_COURSE : gom
    COURSE ||--o{ GROUP_COURSE : thanh_vien
    CURRICULUM_VERSION ||--o{ COURSE_RELATION : quy_dinh
    CURRICULUM_VERSION ||--o{ SPECIALIZATION : co
    CURRICULUM_VERSION ||--o{ REQUIREMENT : co
    COURSE ||--o{ OFFERING_HISTORY : lich_su
    ACCOUNT ||--o| STUDENT_PROFILE : so_huu
    ACCOUNT ||--o{ COURSE_ATTEMPT : co
    ACCOUNT ||--o{ STUDENT_REQUIREMENT : co
    ACCOUNT ||--o{ SYNC_RUN : dong_bo
    ACCOUNT ||--o{ PLAN_SCENARIO : thu_nghiem
    PLAN_SCENARIO ||--o{ PLAN_RESULT : giai
```

Sơ đồ diễn tả ý nghĩa và các liên kết chính; chi tiết khóa, phiên bản và các trường sẽ được chốt qua kiểm thử trước khi viết schema.

## 4. Dữ liệu chương trình

| Thực thể đề xuất | Lưu gì | Nguồn/thận trọng |
| --- | --- | --- |
| `course` | Mã, tên, tín chỉ và định danh môn | BK_uni `courses`; cần kiểm tra môn đổi mã, tương đương và tín chỉ thay đổi theo phiên bản. Không khẳng định mã luôn bất biến. |
| `curriculum` | Định danh chương trình, mã nguồn myBK, tên, ngành, khóa | `curricula.source_code` là đầu mối đối chiếu myBK. 132/132 bản ghi hiện có mã nguồn và không trùng theo phép soát đã chạy. |
| `curriculum_version` | Phiên bản/bản chụp của chương trình: nguồn, thời điểm, tổng tín chỉ và trạng thái kiểm chứng | Dùng để không âm thầm làm đổi lộ trình cũ khi dữ liệu cập nhật; mô hình phiên bản chi tiết còn phải thử. |
| `curriculum_course` | Môn thuộc bản chương trình, tín chỉ theo chương trình nếu cần, năm/kỳ khuyến nghị nếu có | `curriculum_courses`; thiếu kỳ khuyến nghị là giá trị chưa biết, không tự suy ra. |
| `requirement_group` | Khối bắt buộc/tự chọn, phạm vi chọn, ngưỡng tín chỉ/số môn, khối cha, chuyên ngành | BK_uni có 584 khối, gồm chọn trong danh sách và tự chọn tự do. Cần bảo toàn cấu trúc lồng nhau. |
| `group_course` | Liên kết các môn với từng khối | `course_group_members`. Không giả định một môn chỉ xuất hiện trong một khối trước khi kiểm tra quy tắc phân bổ. |
| `specialization` | Chuyên ngành, chương trình, yêu cầu cần chọn hay không | `curriculum_specializations` và `specialization_required`. |
| `course_relation` | Môn liên quan, loại quan hệ, chương trình/phiên bản, nguồn | BK_uni có tiên quyết, song hành, học trước và khuyến nghị. Ý nghĩa và cách áp dụng từng loại cho Pods phải rà nguồn. |
| `requirement` / nhóm phân loại | Điều kiện tốt nghiệp và phân loại học phần | `curriculum_regulations`, `course_categories`; phân biệt điều kiện ngoài môn học với môn cần xếp kỳ. Không đoán chỉ dựa vào tên. |
| `offering_history` | Môn đã từng được ghi nhận mở ở học kỳ nào, nguồn và thời điểm | `course_opened_semesters` là lịch sử, không phải lịch mở tương lai. |

**Lưu ý từ code cũ:** bộ chuyển đổi từng suy ra môn bắt buộc từ việc không thuộc khối tự chọn gốc và phân loại một số môn theo tên. Đây là quy tắc cũ cần đối chiếu thực tế, không được coi là luật chung của Pods. Bạn lưu ý rằng **nguồn dữ liệu sinh viên cũng đã thay đổi**: Pods dự kiến có thêm thông tin từ SSO, bảng điểm và thời khóa biểu thay vì chỉ dựa vào PDF + hiệu chỉnh. Vì vậy phải xem các trường mới làm thay đổi cách xác định trạng thái, phân bổ môn vào khối và tính phần còn thiếu như thế nào; không chỉ kiểm tra lại cấu trúc chương trình.

**Kiểm chứng myBK trực tiếp:** API `danh-sach-mon-hoc-ctdt/v2` trong phiên của một sinh viên trả các dòng chứa ID khối, tên khối, loại khối bắt buộc/tự chọn, ngưỡng tín chỉ, mã môn và tình trạng xét. Đây là nguồn trực tiếp rất quan trọng để đối chiếu, không phải chỉ suy luận từ bảng điểm. Một tên khối có thể ứng với nhiều ID và yêu cầu khác nhau, nên không định danh khối chỉ bằng tên. Chưa khẳng định API cá nhân bao phủ toàn bộ môn có thể lựa chọn, các quan hệ tiên quyết hay mọi chương trình; cần đối chiếu với dữ liệu chương trình và nguồn khác.

**Nguồn chương trình công khai:** `v1/curriculum/{id}` trả `subjectGroups[].details[].subject` và `teachingPlans`; đã kiểm chứng qua phiên khách. Vùng nguồn trong PostgreSQL local tách `curriculum_catalog`, `curriculum_detail`, `subject_group`, `group_subject`, `teaching_plan` và giữ JSON gốc để đối chiếu. Một chương trình không có dữ liệu trong một mảng phải được ghi nhận là chưa có dữ liệu nguồn, không đồng nghĩa chương trình chắc chắn không có yêu cầu. Mã `requiredType` của nguồn cần xác minh ý nghĩa trước khi chuyển thành luật cứng/mềm của Pods.

## 5. Tài khoản và dữ liệu sinh viên

| Thực thể đề xuất | Vai trò |
| --- | --- |
| `account` | Chủ sở hữu dữ liệu Pods; thiết kế cụ thể phụ thuộc phương thức đăng nhập chưa chốt. |
| `student_profile` | Liên kết tài khoản với chương trình/bản chương trình, khóa và chuyên ngành nếu biết; dữ liệu tối thiểu cần cho sản phẩm. |
| `sync_run` | Một lần đồng bộ/nhập: nguồn, thời gian, trạng thái và thông tin cần đối chiếu; không mặc định giữ nguyên toàn bộ response nhạy cảm. |
| `course_attempt` | Một lần học hoặc ghi nhận miễn/chuyển điểm, môn, kỳ nếu biết, kết quả/trạng thái, nguồn và thời điểm; cần phân biệt chưa có điểm, rớt, đậu và học cải thiện. |
| `student_requirement` | Tình trạng điều kiện ngoài môn học và nguồn xác nhận; hỗ trợ trạng thái chưa biết. |
| Điều chỉnh của sinh viên | Ghi nhận các xác nhận/chỉnh sửa và nguồn, tách khỏi dữ liệu đồng bộ gốc; hình thức bảng cụ thể chốt sau khi kiểm tra nghiệp vụ. |

Response myBK thông tin sinh viên có mã chương trình; response lịch có môn theo kỳ nhưng là các dòng lịch và có thể trùng môn. Cần gộp đúng, xem xét lịch hoạt động và cho sinh viên kiểm tra; chưa chứng minh lịch bao gồm mọi môn đăng ký. Việc xác định kỳ hiện tại còn cần nguồn hoặc xác nhận phù hợp.

**Quan sát trên dữ liệu mẫu đã được bạn cung cấp:** response lịch gồm 11 dòng cho 10 mã môn/hoạt động khác nhau, trong đó có 4 mã 0 tín chỉ. Mã `CO1007` xuất hiện hai dòng trong lịch và cũng có kết quả đạt ở một kỳ trước. Đây là tình huống cần xử lý như khả năng học lại/cải thiện, nhưng chưa thể khẳng định lý do đăng ký chỉ từ các response đó. Không được xóa kết quả đạt trước đó hoặc tự tính hai dòng lịch thành hai môn.

**Bước thử nghiệp vụ 25/11:** `backend/pods/academic.py` chuẩn hóa các dòng điểm và lịch theo kỳ được truyền vào, giữ từng lần có điểm, phân biệt môn trên lịch đã từng đạt với môn đã từng không đạt, và gộp các dòng lịch cùng mã. Chạy 6 ca kiểm thử thành công; chạy trực tiếp trên các đoạn dữ liệu đã cung cấp đọc được 55 dòng điểm, 11 dòng lịch và nhận diện 2 mã trên lịch có kết quả đạt trước đó. Chưa ghi dữ liệu riêng tư ra file. Cách diễn giải cờ điểm và kỳ hiện tại cần kiểm chứng tiếp; code chưa kết nối database hay solver, chưa khẳng định lịch là danh sách đăng ký đầy đủ.

## 6. Phương án và kết quả

| Thực thể đề xuất | Vai trò |
| --- | --- |
| `plan_scenario` | Một tập lựa chọn/giả định: kỳ hè được phép, đậu/rớt môn đang học, thay đổi môn và các ưu tiên; cách lưu nhiều phương án còn mở với bạn. |
| `plan_result` | Kết quả của một lần giải, gắn phiên bản đầu vào, quy tắc và solver; trạng thái, kỳ dự kiến hoàn thành, cảnh báo và giải thích có căn cứ. |
| `plan_term` / `plan_item` | Các kỳ và môn/ô tự chọn trong kết quả; hỗ trợ so sánh môn thay đổi kỳ. Tên bảng và cách lưu cụ thể còn kiểm chứng. |
| Bản chụp đầu vào | Chỉ lưu dữ liệu tối thiểu cần tái hiện và đối chiếu; cân nhắc quyền riêng tư, dung lượng và thời gian giữ trước khi quyết định cách lưu. |

Một lần hết thời gian không đồng nghĩa không có lời giải. Giải thích không khả thi phải ghi đúng phạm vi chứng minh, tránh khẳng định sai nguyên nhân.

## 7. Dữ liệu cần chuyển xuống solver

Đây là **hợp đồng nghiệp vụ dự kiến**, không phải schema JSON cuối cùng:

1. **Bản chương trình:** mã và phiên bản, tổng tín chỉ và các yêu cầu áp dụng.
2. **Môn và khối:** mã môn, tín chỉ, môn thuộc chương trình/khối, cấu trúc khối, ngưỡng, chuyên ngành; lựa chọn môn hoặc ô tự chọn nếu thích hợp.
3. **Quan hệ và thông tin kỳ:** các quan hệ có nguồn, kỳ khuyến nghị nếu biết, lịch sử/khả năng mở môn với trạng thái chắc chắn phù hợp.
4. **Tình trạng sinh viên:** kỳ hiện tại, kết quả và các môn đang học, môn ngoài chương trình được công nhận nếu có, điều kiện tốt nghiệp liên quan và chuyên ngành mục tiêu; giữ riêng lịch sử thực với trạng thái đã chuẩn hóa.
5. **Kịch bản:** mặc định đậu môn đang học, kỳ hè nào được phép, các thay đổi của sinh viên, giới hạn và ưu tiên đã chọn; phân biệt điều bắt buộc và mong muốn.
6. **Quy tắc và bối cảnh:** phiên bản luật, giới hạn thời gian giải và bộ giải. Trường nào chưa biết phải được ghi rõ; không tự giả định đạt điều kiện tốt nghiệp.

Không cần đưa họ tên, email, số giấy tờ, token hay mật khẩu xuống solver. Điểm chỉ đưa khi một tính năng hay quy tắc thực sự cần.

**Đối chiếu với code cũ:** `planner-input.ts` đã ghép môn, khối, chuyên ngành, quan hệ và tiến độ; `normalize.py` biến đổi tự chọn và tình trạng môn. Có cả các quy tắc suy luận cũ, nên phải kiểm thử từng bước trước khi dùng lại. Adapter mới cần kiểm tra đầu vào, chuẩn hóa và báo thiếu dữ liệu; không để frontend ghép luật trực tiếp.

## 8. Cách kiểm chứng trước khi tạo schema

1. Soát cả 132 chương trình theo cấu trúc và các trường hợp khác nhau: khối lồng nhau, tự chọn tự do, yêu cầu chuyên ngành, điều kiện tốt nghiệp, quan hệ và môn thiếu kỳ khuyến nghị.
2. Đối chiếu một số chương trình có cấu trúc khác nhau với nguồn đào tạo; không lấy riêng KHMT làm đại diện cho tất cả.
3. Thử chuyển dữ liệu chương trình thật và hồ sơ đã loại thông tin nhận dạng vào hợp đồng solver; đối chiếu tổng tín chỉ, nhóm, môn, quan hệ và các điểm dữ liệu thiếu trước/sau chuyển.
4. Viết ca nhỏ có đáp án kiểm tra đậu/rớt, cải thiện, khối và các tình huống không giải được; xác minh kết quả trên dữ liệu thật với người có hiểu biết nghiệp vụ.
5. Dựa vào kết quả để chốt bảng, ràng buộc, chỉ mục, phiên bản và cơ chế nhập vào database local của Pods. Chưa ghi lên database cũ.

Khi đối chiếu dữ liệu sinh viên, phân biệt cụ thể dữ liệu bảng điểm (từng lần/kết quả), thời khóa biểu (các dòng lịch của kỳ được chọn), thông tin chương trình/tiến độ myBK và chỉnh sửa của sinh viên. Kiểm thử trường hợp trùng môn giữa các nguồn, đang học cải thiện, miễn/chuyển điểm và môn có mặt ở lịch nhưng không có điểm. Thiếu hoặc lệch dữ liệu phải được báo rõ, không tự ghi đè kết quả học tập hoặc gán môn vào khối chỉ vì tên giống.

**Kết quả soát bổ sung:** trong ảnh chụp 132 chương trình có 116 khối con ở 31 chương trình; không có môn nằm trong nhiều khối gốc phạm vi `listed`, không có tên khối trùng sau chuẩn hóa trong một chương trình và không có cùng cặp môn mang nhiều loại quan hệ. Các con số này chỉ mô tả dữ liệu hiện tại, không chứng minh quy luật cho mọi nguồn hoặc chương trình tương lai. Vì vậy phải giữ khối cha/con và nhận diện bằng ID ổn định; không loại bỏ hỗ trợ các trường hợp khác chỉ vì ảnh chụp chưa có. Chi tiết: [báo cáo rà soát](soat-chuong-trinh-bkuni.md).

**Đối chiếu môn với khối và phân loại:** cả 132 chương trình có ít nhất một môn không nằm trong khối gốc phạm vi danh sách; tổng cộng 6.060 liên kết môn–chương trình như vậy. 8.484/8.766 liên kết môn–chương trình có ít nhất một phân loại `course_categories`. Phép đếm này chỉ cho biết cách lưu, không đủ để kết luận môn ngoài khối gốc là bắt buộc. Code cũ cụ thể có xét thêm khối tự chọn và nhóm điều kiện; cần kiểm tra các loại phân loại và nguồn từng chương trình trước khi xây quy tắc Pods.

**Chênh lệch đầu vào solver cũ:** `facts.py` không chấp nhận hai trạng thái cho cùng mã môn. Vì vậy mô hình dữ liệu Pods cần giữ nhiều lần học, nhưng adapter phải tạo một biểu diễn mà solver chấp nhận, đồng thời giữ được việc một môn đã đạt có thể đang học lại. Chưa coi một trạng thái đơn là đủ để mô tả tình huống đó; cần kiểm thử riêng cả nhánh đậu/rớt khi học cải thiện. Code cũ có xử lý riêng trường hợp này trong `planner-input.ts`, cần chạy và đối chiếu trước khi chọn tái sử dụng.

## 9. Quyết định còn mở

- Đăng nhập Google/SSO và cách bảo vệ dữ liệu, đồng bộ, xóa và lưu giữ.
- Định nghĩa chính xác các quan hệ học trước/song hành, điều kiện tốt nghiệp, ngưỡng tín chỉ và ưu tiên mềm trong Pods.
- Cách quản lý phiên bản chương trình, môn tương đương, điểm miễn và chuyển đổi khi nguồn thay đổi.
- Quy trình xác nhận trạng thái môn đang học, dữ liệu không khớp hoặc thiếu; cách sinh viên điều chỉnh.
- Số lượng, vòng đời và cách lưu phương án; định dạng bản chụp đầu vào và thời gian lưu.
- Chọn công nghệ và phương thức triển khai database, quản lý schema theo phiên bản, backup và khôi phục khi có thiết kế cụ thể.
