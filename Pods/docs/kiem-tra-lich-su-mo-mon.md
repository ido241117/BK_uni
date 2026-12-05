# Kiểm tra lịch sử mở môn

Ngày 27/11/2026. Bản local sao từ BK_uni có 27.347 cặp môn–kỳ, 19 kỳ từ `201` đến `261`. Đây là ảnh chụp lịch sử, không phải lịch mở môn tương lai.

Script nguồn `Backend/scripts/seed-opened-semesters.mjs` mô tả việc đọc bảng `tblMonHocMoLop` của myBK đã lưu thành HTML, một file cho một kỳ, rồi thêm các cặp môn–kỳ; script không xóa cặp cũ. Ảnh chụp `course_opened_semesters` không có thông tin nguồn, lần lấy và độ đầy đủ cho từng kỳ. Chưa tìm thấy các HTML nguồn `251.html`, `252.html`, v.v. trong những vị trí đã rà; vì vậy chưa soát được bản sao so với từng trang trường đã lưu. Không suy ra script này chắc chắn là nguồn duy nhất của mọi dòng.

Thống kê từ bản sao và 96 mã danh mục KHMT 2023 trong PostgreSQL Pods:

- Các kỳ hè `203`, `213`, `223`, `233`, `253` ghi nhận tương ứng 27, 41, 40, 29, 26 mã KHMT; kỳ `243` ghi 87 mã.
- Toàn tập ghi 3.062 mã ở `241`, 3.087 ở `242`, 3.205 ở `243`; 3.055 mã cùng xuất hiện ở `241`/`242`, 3.037 mã cùng xuất hiện ở `242`/`243`.
- Đây là sự khác biệt đáng kiểm tra, **không chứng minh** kỳ 243 hoặc kỳ khác sai; số lượng môn được tổ chức có thể thay đổi và bản chụp có thể xuất hiện vì nhiều nguyên nhân.

`tools/kiem-tra-lich-mo.py --curriculum DH_CQ_MT_KHM_2023` thống kê các kỳ, số bản ghi và giao nhau. Nếu có trang HTML nguồn, thêm `--html <đường dẫn> --term <mã kỳ>` để so danh sách giữa file và snapshot. Code thử bằng HTML giả trong `test_offering_source_audit.py`. Đối chiếu khớp chỉ chứng minh file và bản chụp khớp nhau, không chứng minh trang trường đầy đủ, không phân trang, hay áp dụng cho tương lai; không tự đánh dấu nguồn đủ tin cậy chỉ từ phép so này.

Đã đối chiếu thêm mẫu thời khóa biểu cá nhân lưu trong workspace với lịch sử kỳ `261`, chỉ in thống kê và không ghi bản sao: có 10 mã riêng biệt trên lịch; 9 mã có bản ghi trong lịch sử, 1 mã không có trong danh mục môn của ảnh chụp, không có mã nào khớp danh mục mà thiếu bản ghi kỳ đó. Một số dòng lịch có thể là hoạt động; kết quả một sinh viên không đủ chứng minh độ đầy đủ của toàn bộ kỳ. Có thể chạy lại bằng `tools/kiem-tra-lich-mo.py --term 261 --schedule-document ../docs/1soapi.md` từ thư mục Pods; công cụ không in mã sinh viên, tên hay điểm.

Kết luận tạm: tiếp tục cho xem lịch sử như bản ghi; **chưa tự tạo ưu tiên mềm từ các kỳ chưa xác minh độ phủ**. Công thức và bước dữ liệu đã chuẩn bị nhưng chưa được bật tự động; không diễn giải không thấy bản ghi là không mở. Cần xác minh nguồn từng kỳ và cơ chế cập nhật trước khi dùng để chấm.
