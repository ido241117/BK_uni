# Pods — bàn giao khảo sát dữ liệu trước khi thiết kế

Ngày 25/11/2026 · Dừng tại bước khảo sát và thiết kế; chưa chốt kiến trúc nguồn dữ liệu cuối cùng.

## Điều bạn muốn

Pods giúp sinh viên lập, chỉnh và so sánh lộ trình đến tốt nghiệp. Trước khi code tiếp, cần khảo sát đầy đủ và thiết kế rõ **dữ liệu nào lấy từ myBK, dữ liệu nào thực sự cần database Pods, hai nguồn đối chiếu thế nào và đưa gì xuống solver**.

Tiên quyết/song hành là phần thiết yếu để xếp lộ trình. Bạn cân nhắc database vì chưa tìm thấy chúng trong tiến độ myBK. Nếu có cách lấy đáng tin trực tiếp từ myBK, bạn sẵn sàng bỏ phần database đang lưu dữ liệu CTĐT trùng lặp. Không mặc định giữ nó chỉ vì đã tải; cũng không mặc định bỏ toàn bộ database của sản phẩm khi chức năng lưu phương án và tài khoản chưa được thiết kế.

Mình đã gây hiểu nhầm khi tải hàng loạt CTĐT mà không nói rõ dữ liệu đó chưa gồm tiên quyết/song hành. Đây là dữ liệu thô để khảo sát, **chưa phải thiết kế đã chốt hoặc đầu vào đủ tin cậy cho solver**.

## Đã kiểm chứng

1. **Tiến độ riêng của sinh viên:** với phiên myBK của bạn, đã gọi được thông tin cá nhân/chương trình, bảng điểm, lịch học và tiến độ CTĐT. Response tiến độ có khối, mã môn, ngưỡng và trạng thái xét; trong các response đã kiểm tra chưa thấy quan hệ tiên quyết/song hành. SSO là bước xác thực; các thông tin do API myBK trả sau đó.
2. **Đối chiếu một hồ sơ:** mã chương trình trong hồ sơ khớp CTĐT nguồn; 18/18 ID khối và 95/95 cặp ID khối–mã môn trong chương trình khớp giữa tiến độ trực tiếp và database nguồn local. Môn ngoài CTĐT tách riêng. Đây là một hồ sơ, không chứng minh mọi trường hợp đều khớp.
3. **Thử đổi CTĐT của chính chủ:** bốn body đã thử với API tiến độ, gồm mã CTĐT khác, trả `data` giống hệt tiến độ chính bạn. Chưa tìm thấy cách đổi CTĐT qua API đó; không chứng minh API khác không hỗ trợ. Không thử xem dữ liệu sinh viên khác.
4. **CTĐT công khai:** API `v1/curriculum/{id}` trả thông tin ngành/chuyên ngành, `subjectGroups[].details` và `teachingPlans`. Đã lưu 1.481 bản chi tiết sau khi lọc bậc đại học và hình thức chính quy vào PostgreSQL local `pods_local`, schema `pods_source`. Nó có khối/môn/kế hoạch học nhưng **trong mẫu đã kiểm tra không thấy tiên quyết/song hành**. Bậc/hình thức và loại chương trình là các trường khác nhau; phạm vi cuối chưa chốt.
5. **Nguồn bổ sung quan hệ:** đã gọi trực tiếp API đề cương công khai `v1/subject-outlines/{id}/full`. Trường `monhocdieukien` của một số đề cương chứa mã loại quan hệ và mã môn liên quan. Trong 18 bản thử có cả `TQ` (tiên quyết) và `SHT` (song hành trước), cùng `HT` và `KN`. Không suy diễn luật từ nhãn khi chưa xác minh phiên bản áp dụng và ý nghĩa đầy đủ.
6. **Độ phủ:** danh mục có 6.813 bản đề cương; 1.828/3.045 mã môn xuất hiện trong CTĐT đã tải có ít nhất một bản trong danh mục. Đây là độ phủ danh mục, không phải số quan hệ đã kiểm chứng; chưa tải/nạp đầy đủ quan hệ. Thiếu đề cương không đồng nghĩa môn không có tiên quyết.
7. **Năm áp dụng:** khóa sinh viên và năm CTĐT khác nhau. Có ngành K25 dùng CTĐT K24, ngành khác có CTĐT K25 riêng theo bạn cho biết. Ưu tiên mã CTĐT thực tế của sinh viên và chứng cứ áp dụng; không tự suy theo năm gần nhất.
8. **Trạng thái sản phẩm:** chưa có luồng sản phẩm nối SSO → dữ liệu chuẩn → solver; chưa nạp các quan hệ đề cương vào database Pods. Có code thử phân biệt lịch sử đậu/rớt và môn xuất hiện trên lịch, chưa phải quy tắc cuối.

## Việc tiếp theo: khảo sát rồi thiết kế

1. Kiểm tra API tiến độ, bảng điểm, thời khóa biểu và đề cương cung cấp trường gì, mức độ đầy đủ, phiên bản và cách chọn bản áp dụng; không thử dữ liệu người khác.
2. Phân tích sự khác nhau giữa: gọi myBK khi cần; lưu bản sao dữ liệu nguồn; và phương án kết hợp. Với mỗi cách, giải thích giá trị, độ tin cậy, chi phí/độ phức tạp và khả năng truy xuất; không định trước phải giữ toàn bộ CTĐT local.
3. Thiết kế hợp đồng solver gồm dữ liệu tiến độ thực, quan hệ đã xác minh, phiên bản/nguồn, các giả định của sinh viên và trạng thái chưa biết; phân biệt dữ liệu trực tiếp với suy luận.
4. Đề xuất kiến trúc database tối thiểu và tùy chọn: phần dữ liệu người dùng/phương án, nguồn quan hệ, cache/bản chụp CTĐT nếu có lý do. Nêu khóa nối, trường dữ liệu trùng, cách xử lý không khớp, đổi chương trình và K25–K24.
5. Trình bày rõ cái đã biết, chỗ chưa kiểm chứng và các quyết định cần bạn chọn. Sau khi thống nhất thiết kế mới tiếp tục phát triển sản phẩm.

Các nguồn để đọc: `du-lieu-truong-va-postgres-local.md`, `thiet-ke-du-lieu-pods.md`, `bao-cao-chi-tiet-mybk.md` và code khảo sát trong `tools/`. Những tài liệu thiết kế hiện hữu là bản nháp, cần cập nhật theo hướng trên, không phải quyết định cuối.
