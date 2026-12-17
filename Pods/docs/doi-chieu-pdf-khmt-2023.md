# Đối chiếu PDF CTĐT KHMT 2023 với database Pods

Ngày 25/11/2026. Đây là soát ban đầu dựa trên file `2023_MT_KHMT (2).pdf` do bạn cung cấp và bản myBK `DH_CQ_MT_KHM_2023` đã tải trong `pods_local`; không khẳng định đã khớp từng khối, chuyên ngành và quy tắc.

## Kết luận

**Chưa. Database Pods hiện chưa lưu đủ thông tin trong PDF, đặc biệt là các quan hệ tiên quyết/song hành theo chương trình.** Database có dữ liệu nguồn về chương trình, khối, môn và tín chỉ; không phải chỉ có mã CTĐT và mã môn. Đây là dữ liệu gốc đã thu thập, chưa là mô hình đã xử lý đầy đủ cho solver.

## File PDF có gì

- Chương trình cử nhân KHMT khóa 2023, tổng 128 tín chỉ và nhiều chuyên ngành.
- Các khối bắt buộc/tự chọn, số tín chỉ theo khối, học phần tốt nghiệp và điều kiện tốt nghiệp.
- Dòng môn với mã, tên, tín chỉ và cột học phần tiên quyết/song hành/khuyến nghị.
- Ví dụ từ phần tốt nghiệp: CO4029 ghi `CO3335(SHT)`; CO4337 ghi `CO3335(TQ), CO4029(TQ)`. Tên viết tắt và cách solver áp dụng phải đối chiếu quy định, không chỉ dựa vào parser.
- Phép tìm chữ tự động tìm được ít nhất 55 lần xuất hiện của ký hiệu quan hệ `TQ`, `SHT`, `HT`, `KN` cạnh mã môn. Đây là số lần xuất hiện, không tự coi là số quan hệ duy nhất vì có môn lặp giữa các chuyên ngành và chữ trong PDF có thể bị tách.

## Database Pods hiện có gì cho CTĐT myBK tương ứng

- `pods_source.curriculum_catalog` và `curriculum_detail`: ID/mã bản nguồn, tên, khoa/ngành, năm, thông tin chương trình và JSON chi tiết; phần catalog có tổng tín chỉ, nhưng chi tiết v1 không có trường này ở cấp đầu.
- `pods_source.subject_group`: **18 dòng khối** của bản myBK ID 2512; có ID, tên, mã loại, ngưỡng môn/tín chỉ khi nguồn có.
- `pods_source.group_subject`: **95 dòng liên kết môn–khối**, có dữ liệu môn trong payload gồm mã, tên và tín chỉ khi nguồn cung cấp.
- `pods_source.teaching_plan`: **0 dòng** cho bản ID 2512. Điều này chỉ nói response v1 không có dòng kế hoạch cho bản đó; không khẳng định trường không có kế hoạch ở nguồn khác.
- **Không có bảng quan hệ môn đã được nạp từ PDF/đề cương** trong schema nguồn hiện tại. Vì vậy không thể đọc ra cột tiên quyết/song hành của PDF từ database Pods như hiện nay.

## Đối chiếu mã môn ban đầu

Trích chữ 9 trang PDF bằng PyMuPDF và tìm mã theo mẫu hai chữ cái + bốn chữ số: PDF có 95 mã phân biệt; dữ liệu nhóm của API ID 2512 có 95 mã; giao nhau 93. Ví dụ chỉ thấy trong mẫu mã từ PDF là `PE1003`, `PE1005`; chỉ trong API có `CCGDTC`, `ENG_GC_600`. Phép đếm không chứng minh các mã là tương đương và mẫu regex không bao quát mọi định dạng mã trong PDF. Khác biệt cần đối chiếu quy tắc tương đương/điều kiện và thời điểm dữ liệu, không tự gộp.

PDF bao gồm nhiều chuyên ngành, còn dữ liệu API dùng cho tiến độ tài khoản mẫu có cấu trúc khối theo cách myBK trả; chưa đối chiếu từng chuyên ngành, tên nhóm và ngưỡng để kết luận tương đương.

## Đề cương và liên kết chương trình

Đề cương là nguồn riêng, có `mamonhoc`, phiên bản, kỳ áp dụng, `monhocdieukien` và trường `nganh`. Kiểm tra ba đề cương: hai bản CO2003 có `nganh` dạng danh sách JSON với mã/ID ngành và chuyên ngành, nhưng chưa thấy trường mã CTĐT đầy đủ trong các response đó. ID ngành ở đề cương không được mặc định là ID CTĐT: bản CTĐT nguồn ID 2512 có `major.id` 402, trong khi dữ liệu `nganh` của hai đề cương CO2003 nêu ID 2696 và 3110. Cần tìm hiểu ý nghĩa/khóa đối chiếu trước khi kết luận đề cương được sắp theo mã CTĐT hay áp quan hệ cho chương trình nào.

## Làm sao đạt thông tin như PDF

Có thể thiết kế để giữ cấu trúc khối/môn và cả quan hệ theo từng phiên bản CTĐT; cần tìm nguồn JSON chính thức trả cột quan hệ của bản CTĐT hoặc trích/đối chiếu từ PDF và đề cương. Việc API `v1/curriculum/{id}` hiện thiếu trường quan hệ **không chứng minh không có endpoint khác**. Nếu nguồn nào thiếu hay mâu thuẫn, lưu trạng thái chưa xác minh. Không dùng mức tương đồng mã môn làm bằng chứng đã đủ nội dung.

Việc khảo sát API và mối liên hệ PDF lẽ ra phải được làm trước khi tải hàng loạt. Dữ liệu đã tải được giữ như ảnh chụp nguồn để phân tích, chưa coi là bản dữ liệu hoàn chỉnh cho production.
