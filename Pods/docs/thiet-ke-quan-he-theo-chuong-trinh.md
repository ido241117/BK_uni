# Pods — lưu chương trình và quan hệ môn để lập lộ trình

Ngày 25/11/2026 · Bản đề xuất thiết kế, chưa phải schema hay dữ liệu quan hệ đã được triển khai.

## Mục tiêu

Cho một sinh viên đã kết nối myBK, Pods nhận đúng mã chương trình và tình trạng học tập, xác định các môn cần xét, rồi đưa các quan hệ môn có căn cứ và kịch bản của sinh viên vào bộ giải. Cần biết **quan hệ nào đang được áp dụng cho chương trình nào**, và truy ngược được quan hệ đó lấy từ đâu.

Theo cách bạn mô tả: tiên quyết của B là A phải học trước B; song hành của B là A học trước hoặc cùng kỳ với B. Điều kiện cụ thể về kết quả A cần được đối chiếu quy định và dữ liệu nguồn; không tự coi mọi loại quan hệ đều giống nhau.

## Phân biệt bằng chứng và quy tắc áp dụng

- API tiến độ sinh viên cho thấy chương trình, khối, môn và tiến độ; response đã kiểm tra không thấy tiên quyết/song hành.
- API CTĐT chung cho thấy bản chương trình, khối và môn trong khối; các mẫu kiểm tra chưa cho thấy quan hệ môn.
- API đề cương trường có quan hệ theo môn, mã nguồn (`TQ`, `SHT`, `HT`, `KN`), ID và phiên bản đề cương. **Một quan hệ xuất hiện trong đề cương môn chưa tự chứng minh nó áp dụng cho mọi CTĐT và mọi khóa.**
- Trang đăng ký có thể kiểm tra điều kiện trên máy chủ, nhưng khảo sát HTML/JS không xác định được API đọc danh sách điều kiện theo CTĐT. Bạn cho phép thử đăng ký, tuy nhiên chưa cần thay đổi đăng ký thật để xây dựng đề xuất này.

Pods cần lưu riêng **quan hệ được nguồn ghi nhận** và **quyết định áp dụng quan hệ cho một bản chương trình**. Nếu chưa có bằng chứng đủ để xác định áp dụng, giữ là chưa xác minh; không ghi nhận thành quan hệ chính thức của CTĐT và không coi thiếu dữ liệu là không có ràng buộc.

## Mô hình dữ liệu đề xuất

| Nhóm dữ liệu | Các trường chính dự kiến | Ý nghĩa |
| --- | --- | --- |
| Bản chương trình | ID nội bộ, ID/mã/phiên bản myBK, ngành/chuyên ngành, năm áp dụng, ID bản cha, nguồn | Phân biệt các bản chương trình, bao gồm ngành cha và chuyên ngành; không dùng tên làm khóa. |
| Môn của bản chương trình | ID bản chương trình, ID/mã môn nguồn, khối nếu có, tín chỉ và nguồn | Biết mỗi chương trình có môn nào; đối chiếu với tiến độ cá nhân bằng ID nguồn/mã môn có kiểm tra. |
| Bằng chứng quan hệ | Môn được học, môn liên quan, loại nguồn gốc, ID đề cương, phiên bản, kỳ áp dụng nguồn, thời điểm lấy, dữ liệu nguồn cần thiết | Giữ chính xác thông tin trường trả. Nhiều đề cương của cùng môn có thể đưa ra các quan hệ khác nhau. |
| Quan hệ áp dụng cho bản chương trình | ID bản chương trình, môn được học, môn liên quan, loại quan hệ đã chuẩn hóa, liên kết tới bằng chứng, trạng thái xác minh, thời gian hiệu lực nếu biết | Cho solver biết quan hệ nào có cơ sở áp dụng cho bản CTĐT cụ thể; một nguồn có thể được tham chiếu bởi nhiều chương trình chỉ khi có căn cứ. |
| Đợt giải / bản chụp | ID chương trình, phiên bản dữ liệu tiến độ, danh sách quan hệ áp dụng, các giả định, phiên bản solver/luật và thời điểm | Giúp so sánh phương án và kiểm tra kết quả cũ dùng dữ liệu nào. Chưa chốt chính sách lưu giữ. |

Tên bảng, kiểu trường, ràng buộc khóa và cách lưu cụ thể cần thử với dữ liệu thực trước khi chốt SQL. Thiết kế phải đủ khả năng biểu diễn nhóm điều kiện phức tạp (ví dụ nhiều lựa chọn hoặc ngưỡng), không mặc định mọi điều kiện đều là một cặp A–B đơn giản.

## Luồng tra cứu dự kiến

1. Kết nối myBK và nhận mã CTĐT trong hồ sơ sinh viên. Đối chiếu ID/mã nguồn với bản chương trình của Pods; giữ khóa sinh viên và năm áp dụng CTĐT là hai trường khác nhau.
2. Đồng bộ tiến độ khối–môn, bảng điểm và lịch học. Giữ dữ liệu thực, tình trạng chưa rõ và phần sinh viên xác nhận riêng với kịch bản đậu/rớt.
3. Lấy danh sách môn và quan hệ đã được xác định phù hợp cho bản CTĐT đó; mỗi quan hệ đi kèm nguồn và trạng thái xác minh. Có thể sử dụng bản CTĐT công khai liên quan nếu tiến độ sinh viên chưa đủ dữ liệu; chưa mặc định toàn bộ bản sao chung phải là nguồn chính.
4. Nếu không tìm thấy chương trình, không chọn được đề cương, quan hệ không đầy đủ hoặc nguồn mâu thuẫn, phản hồi trạng thái cần xác minh. Không trình bày lộ trình là đã kiểm tra đầy đủ điều kiện khi chưa làm được.
5. Bộ chuyển đổi tạo đầu vào solver: bản CTĐT, các môn/khối/ngưỡng, lịch sử và môn đang học, quan hệ áp dụng, các kỳ, kỳ hè và kịch bản. Không gửi token, mật khẩu, họ tên hoặc dữ liệu nhận dạng không cần thiết.

## Ví dụ minh họa

Với bản chương trình `P`, đề cương có căn cứ cho thấy A là tiên quyết của B và C là môn song hành của B, bản quan hệ được xác minh cho `P` có thể lưu:

| Bản chương trình | Môn | Môn liên quan | Loại | Nguồn |
| --- | --- | --- | --- | --- |
| P | B | A | Tiên quyết | Phiên bản đề cương/nguồn được xác minh |
| P | B | C | Song hành | Phiên bản đề cương/nguồn được xác minh |

Theo cách hiểu đã trao đổi, bộ giải xếp A trước B; C trước hoặc cùng kỳ B. Nếu CTĐT khác chưa có bằng chứng, không tự sao chép hai dòng trên qua CTĐT đó. Đây là ví dụ giả định, không phải quan hệ của môn thật.

## K25/K24

Mã chương trình myBK của sinh viên là nguồn ưu tiên. Nếu K25 một ngành áp dụng bản K24, lưu quan hệ áp dụng có chứng cứ giữa khóa/ngành/loại chương trình và đúng phiên bản; ngành có bản K25 riêng dùng bản đó khi có căn cứ. Không tự nối mọi ngành K25 sang K24 hoặc chọn năm gần nhất mà không kiểm chứng.

## Việc cần kiểm chứng trước triển khai

1. Khảo sát và so sánh đề cương nhiều phiên bản, đặc biệt quan hệ thay đổi theo kỳ, CTĐT/khóa và môn tương đương; xác minh ý nghĩa nguồn và điều kiện học trước/đạt.
2. Tìm nguồn chính thức cho việc quan hệ theo môn có áp dụng cho từng bản CTĐT ra sao; không dùng việc dữ liệu cùng mã môn để tự xác nhận sự tương đương.
3. Đo độ phủ theo CTĐT mục tiêu và phân loại các trạng thái không có bản đề cương, có bản nhưng không có dữ liệu quan hệ, rỗng, mâu thuẫn và đã xác minh.
4. Chốt hành vi solver/UX khi thiếu điều kiện, lưu phiên bản và nguồn, và các ca kiểm thử có đáp án. Đối chiếu CP-SAT cũ trước khi tái sử dụng.
5. Lập schema và nhập một tập mẫu thật có kiểm tra. **Hiện PostgreSQL Pods mới có dữ liệu CTĐT thô, chưa có bảng quan hệ tiên quyết/song hành đã được nạp và xác minh.**
