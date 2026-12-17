# Pods — nguồn CTĐT myBK và PostgreSQL local

Ngày 25/11/2026. Nguồn nhập chính theo yêu cầu: myBK của trường; không dùng snapshot BK_uni làm dữ liệu nhập cho Pods.

## Những gì đã lấy trực tiếp

- API danh mục công khai `https://mybk.hcmut.edu.vn/api/v2/curriculums` (phiên khách): 1.814 bản ghi ở nhiều bậc/hình thức/năm. Bản tải nằm trong `Pods/data/mybk-curricula-catalog.json`, có ngày tải.
- Lọc `trainingLevel.code = DH` và `trainingType.code = CQ`: 1.481 bản ghi trong `Pods/data/mybk-daihoc-chinhquy.json`. Đây là lọc theo **hình thức đào tạo**; còn có nhiều giá trị `program.code` khác nhau. 724 bản ghi có `program.code = CQ`. Không đồng nhất hai trường; cần xác minh ý nghĩa trước khi loại các chương trình khác.
- Các bản ghi chứa mã, ID nguồn, năm áp dụng, ngành, khoa, bậc, loại chương trình, bản cha, phiên bản, tổng tín chỉ và giới thiệu khi nguồn có. Có bản ghi năm ngoài phạm vi thông thường; chưa tự coi chúng là chương trình cần hiển thị cho sinh viên.
- API `v2/curriculums/{id}` trả thông tin mô tả cùng kiểu với danh mục. Nhờ đường dẫn khối bạn cung cấp, đã xác định `v1/curriculum/{id}` trả `subjectGroups` với `details` (môn trong khối) và `teachingPlans`. Bắt đầu tải tuần tự danh mục đã lọc bằng `tools/tai-chi-tiet-ctdt.cjs`; các file và manifest được lưu tại `data/mybk-chi-tiet/`.
- MyBK cũng có `v1/subject-group?curriculumId=...` và `v1/subject-group-details?subjectGroupId=...`; mẫu gọi trực tiếp thành công. Phải kiểm tra các bản chi tiết rỗng, dữ liệu thiếu và quan hệ môn trước khi xem chương trình là đủ để giải. Không coi chỉ có bản ghi danh mục hoặc chỉ gọi API thành công là đủ dữ liệu.

## PostgreSQL riêng của Pods

- Một cụm PostgreSQL local nằm tại `Pods/.runtime/pgdata`, database `pods_local`, schema nhập dữ liệu nguồn `pods_source`.
- Cụm chạy trên `127.0.0.1:25432`, mật khẩu tạo riêng được lưu cục bộ dưới `Pods/.runtime/password`; `.runtime/` được Git bỏ qua. Đây là cấu hình phát triển trên máy, không phải triển khai production.
- Bảng `pods_source.curriculum_catalog` chứa 1.481 bản ghi danh mục đã lọc, kèm ID, mã, năm, loại, nguồn và JSON gốc. Bảng `pods_source.curriculum_detail` lưu các bản chi tiết đã tải; `subject_group`, `group_subject`, `teaching_plan` tách thông tin khối, môn trong khối và kế hoạch để đối chiếu và truy vấn. Chúng được nạp bằng `tools/nap-chi-tiet-ctdt.cjs` trong một giao dịch. Đây là **vùng dữ liệu nguồn**, không phải thiết kế đầy đủ cuối cùng của database sản phẩm; chưa suy diễn ý nghĩa mã loại khối hoặc coi danh sách rỗng là yêu cầu rỗng.
- Số liệu trên do `nap-danh-muc-vao-postgres.cjs` đưa vào từ JSON myBK; không nạp snapshot BK_uni.
- Bật/tắt/kiểm tra: trong PowerShell tại `Pods`, chạy `./tools/postgres-local.ps1 start`, `./tools/postgres-local.ps1 stop` hoặc `./tools/postgres-local.ps1 status`. PostgreSQL 18 cần có tại đường dẫn ghi trong script. Script dùng junction tạm để xử lý đường dẫn workspace có dấu; dữ liệu vật lý vẫn ở Pods.

## Luồng dữ liệu sản phẩm dự kiến

1. Dữ liệu chung của trường: danh mục → bản chương trình theo ID và phiên bản → môn, khối, yêu cầu và kế hoạch giảng dạy khi tìm được nguồn chi tiết → đối chiếu và đánh dấu mức độ đầy đủ.
2. Dữ liệu sinh viên: xác thực/kết nối → thông tin sinh viên và mã CTĐT myBK → tiến độ khối/môn, bảng điểm và kỳ học; thời khóa biểu là nguồn bổ sung cần xác nhận.
3. Nhận diện chương trình: ưu tiên mã/ID chương trình trường trả cho sinh viên; đối chiếu chính xác với dữ liệu trường và phiên bản. Nếu chưa khớp hoặc nguồn mâu thuẫn, đánh dấu cần xác minh thay vì tự chọn bản gần nhất.
4. Hồ sơ đã chuẩn hóa + dữ liệu chương trình + giả định → bộ giải → lộ trình và giải thích. Bảo toàn các lần học và không nhầm học cải thiện với chưa đạt.

## Khóa 2025 và chương trình áp dụng

Khóa sinh viên và năm áp dụng của một phiên bản chương trình là **hai trường khác nhau**. Cùng một ngành, một số khóa có thể sử dụng chung bản chương trình, số khác có bản riêng. Đề xuất tạo quan hệ áp dụng có nguồn/bằng chứng: chương trình + ngành + loại hình + khóa hoặc khoảng khóa → phiên bản chính thức; ưu tiên mã chương trình cụ thể từ hồ sơ sinh viên.

Không tự áp dụng luật “K25 dùng K24” cho tất cả ngành. Năm gần nhất chỉ có thể là gợi ý chưa xác minh, không phải quyết định âm thầm. Cần soát tài liệu/trường hợp cụ thể để xác lập quan hệ áp dụng.

Đã tạo [danh sách ứng viên đối chiếu 2024–2025](doi-chieu-khoa-2025.md) từ chính danh mục myBK. Phép ghép tạm theo khoa, loại chương trình, mã ngành, bậc và hình thức cho thấy 26/80 bản ngành CQ năm 2024 có ứng viên năm 2025, 51 chưa tìm thấy theo khóa ghép, 3 thiếu trường để ghép. Đây không phải số ngành thật áp dụng K24/K25: một ngành có thể có nhiều bản, và kết quả phụ thuộc cách mã hóa của nguồn. Mã chính thức trong hồ sơ sinh viên hoặc bằng chứng áp dụng của trường vẫn là căn cứ.

## Việc còn lại

- Hoàn tất tải và nạp `v1/curriculum/{id}`, kiểm tra bản rỗng, lỗi và độ đầy đủ các khối, môn, kế hoạch học. Tìm và xác minh nguồn quan hệ tiên quyết/song hành nếu dữ liệu chi tiết không có.
- Xác minh ranh giới `trainingType` và `program` với phạm vi “đại học chính quy” bạn muốn phục vụ; giữ dữ liệu nguồn để không loại nhầm.
- Thiết kế và tạo các bảng chuẩn hóa: phiên bản chương trình, môn, khối, điều kiện, quan hệ, học kỳ, người dùng/đồng bộ và phương án. Cần nhập và kiểm tra dữ liệu chi tiết trước khi chốt các ràng buộc.
- Kết nối SSO và dữ liệu cá nhân trong thiết kế riêng, xử lý phân quyền, lưu giữ và bảo vệ thông tin. Chưa có dữ liệu sinh viên trong PostgreSQL Pods.

## Đính chính về tiên quyết và song hành

Trước khi tải toàn bộ CTĐT, mình đã không nói rõ với bạn rằng response CTĐT chưa có quan hệ tiên quyết/song hành; không được coi dữ liệu đó là đủ để giải lộ trình. Bạn đã chỉ ra rằng mục tiêu là bổ sung những quan hệ mà tiến độ cá nhân chưa có.

Đã kiểm chứng trực tiếp API đề cương công khai `v1/subject-outlines/{id}/full`: trường `monhocdieukien` có dữ liệu JSON chứa loại quan hệ và mã môn liên quan. Trong 18 đề cương kiểm tra, có ví dụ `TQ` (tiên quyết: đề cương 60011, CI4427–CI3425) và `SHT` (song hành trước: đề cương 59651, CI2139–CI2135), ngoài `HT` và `KN`. Đề cương có phiên bản/học kỳ áp dụng, và một số trả trường này rỗng hoặc null; không suy ra không có quan hệ từ việc thiếu dữ liệu.

Danh mục `v1/subject-outlines` đã tải về local: 6.813 bản đề cương. Đối chiếu với các môn xuất hiện trong các nhóm/kế hoạch CTĐT đã tải, 1.828/3.045 mã môn có ít nhất một bản trong danh mục. Đây là độ phủ danh mục, chưa phải số môn đã có quan hệ hay số quan hệ đã nhập database Pods. Có 5.159 bản đề cương khớp những mã này; cần thiết kế lựa chọn phiên bản phù hợp và kiểm thử trước khi nạp, tránh lấy nhầm luật hoặc mặc định các môn còn lại không có tiên quyết.

## Thử tham số trên tiến độ chính chủ

Theo yêu cầu của chủ tài khoản, dùng phiên của chính bạn để gọi `danh-sach-mon-hoc-ctdt/v2` với bốn nội dung body: MSSV chủ phiên, mã CTĐT của bạn, mã CTĐT khác, và object gồm MSSV chủ phiên + mã CTĐT khác. Cả bốn trả HTTP/code 200, 99 dòng và `data` giống hệt nhau. Đây là kết quả của các dạng thử cụ thể: có vẻ API chọn tiến độ theo phiên, nhưng không chứng minh không tồn tại tham số hoặc endpoint khác hỗ trợ đổi CTĐT. Không gọi tiến độ sinh viên khác.

Đối chiếu trực tiếp tiến độ chính chủ với bảng nguồn PostgreSQL Pods theo mã CTĐT myBK: 18/18 ID khối trùng; 95/95 cặp (ID khối, mã môn) trong chương trình trùng, không có cặp lệch. Các môn ngoài CTĐT được tách riêng khi đối chiếu. Đây là một trường hợp, không chứng minh mọi sinh viên hoặc mọi chương trình đều khớp; cần xử lý phiên bản/đổi mã và các trường hợp không khớp thay vì tự gộp. Không lưu token hay response cá nhân trong báo cáo.
