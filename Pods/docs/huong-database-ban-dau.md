# Hướng dữ liệu ban đầu cho Pods

Ngày 25/11/2026. Phạm vi bắt đầu: 132 chương trình đang có trong BK_uni; đây là phạm vi dữ liệu ban đầu, không phải cam kết đã hỗ trợ mọi sinh viên hay mọi khóa.

## Quyết định

- Dùng dữ liệu chương trình của BK_uni làm điểm xuất phát để xây cơ sở dữ liệu riêng của Pods: chương trình và phiên bản, môn, khối và thành viên khối, chuyên ngành, điều kiện, quan hệ môn và nguồn của chúng. Thiết kế lại cho Pods, không tiếp tục phụ thuộc database dùng chung khi vận hành.
- Tiến độ, điểm, môn đang học và mã chương trình của cá nhân lấy từ myBK sau xác thực khi có thể; khớp mã chương trình chính xác với dữ liệu Pods. SSO là bước xác thực, không mặc định tự cung cấp mọi dữ liệu.
- Tiến độ cá nhân còn có khối, môn trong từng khối, ngưỡng và tình trạng xét theo myBK. Giữ thông tin này theo từng lần đồng bộ để đối chiếu với CTĐT chung; không tự ghi đè hoặc gộp hai nguồn khi khác nhau.
- Dùng quan hệ BK_uni như dữ liệu ban đầu cần kiểm chứng; lưu rõ nguồn, phiên bản, thời gian và tình trạng xác minh. Phân biệt tiên quyết, song hành, học trước và khuyến nghị; không tự chuyển tất cả thành điều kiện cứng. Không coi không có dòng quan hệ là bằng chứng môn không có điều kiện.
- Khi mã chương trình chưa khớp chính xác, chưa có quan hệ đáng tin hoặc dữ liệu mâu thuẫn, không tự gán chương trình/khóa hay khẳng định lộ trình đủ điều kiện. Nêu thiếu sót để xử lý.
- Dữ liệu myBK công khai đã tải giữ làm bản nguồn đối chiếu tạm thời; chưa xóa khi chưa xác định phần nào thay thế được và phạm vi người dùng thực tế. PDF CTĐT của trường là một nguồn đối chiếu quan hệ và yêu cầu; đề cương là nguồn bổ sung theo phiên bản, không tự mặc định áp cho mọi chương trình.

## Bằng chứng và giới hạn

- BK_uni có 132 chương trình: 46 bản khóa 2023, 40 bản 2024, 2 bản 2025, 44 bản 2026; không suy ra chỉ hai ngành có sinh viên K25. Trường hợp K25 dùng CTĐT K24 cần liên kết theo mã chương trình myBK của sinh viên hoặc căn cứ chính thức, không mặc định toàn bộ ngành dùng K24.
- 5.474 dòng quan hệ đã được chép vào `pods_source.bkuni_relation_candidates` trong `pods_local`, giữ loại, mã/ID chương trình, mã môn và thời điểm chụp; 132/132 chương trình có quan hệ trùng cả mã lẫn ID danh mục myBK. Đây là bảng nguồn tạm, chưa phải schema ứng dụng hoàn chỉnh và chưa được xác minh toàn bộ.
- KHMT 2023 có 37 quan hệ các loại trong BK_uni. Ví dụ CO4029–CO3335 và CO4337–CO3335/CO4029 phù hợp các ví dụ trong PDF đã kiểm tra. Không ngoại suy một vài mẫu thành đúng và đủ cho cả 132 chương trình.
- 1.481 là số bản ghi myBK lọc bậc đại học/hình thức chính quy, bao gồm các biến thể và bản liên quan; không so sánh trực tiếp với 132 để kết luận số ngành còn thiếu.
- `docs/tra.md` chứa request Google Analytics và ảnh trang PDF do Google Drive render, không phải API JSON CTĐT. Ảnh PDF mà người dùng đưa có cột điều kiện môn; điều này xác nhận PDF hữu ích để kiểm chứng, không chứng minh 132 bản BK_uni đã khớp hết.
- Người dùng cho biết dữ liệu Thiên request về local riêng. Ảnh chụp 132 chương trình trong workspace này được xuất từ PostgreSQL được cấu hình trong `Backend/.env`, chỉ đọc; chưa khẳng định đây là cùng một bản hay cùng nguồn cập nhật với dữ liệu local riêng của Thiên.

## Tiếp theo để bắt đầu xây dựng

1. Thiết kế schema Pods độc lập cho chương trình, phiên bản, môn, khối, yêu cầu và quan hệ; hỗ trợ nguồn và trạng thái xác minh, không chép nguyên cấu trúc BK_uni như luật mặc định.
2. Viết bước nhập dữ liệu 132 chương trình từ snapshot BK_uni và kiểm tra số lượng, liên kết, phiên bản, dữ liệu thiếu; không ghi ngược về BK_uni. Đối chiếu các chương trình đại diện với PDF, đặc biệt K25, chuyên ngành và nhóm tự chọn.
3. Xây adapter myBK cho hồ sơ, tiến độ, kết quả, môn đang học; khớp chính xác theo mã nguồn và báo trường hợp chưa hỗ trợ. Tách thông tin sinh viên và các giả định kịch bản khỏi dữ liệu chương trình chung.
4. Chuẩn hóa đầu vào solver và kiểm thử lộ trình trên dữ liệu mẫu thật đã kiểm chứng; dữ liệu chưa được xác minh không tự mang bảo đảm tốt nghiệp.
