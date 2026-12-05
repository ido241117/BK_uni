# Tự chọn tự do: dữ liệu và ranh giới xử lý

Ngày 25/11/2026. Người dùng xác nhận sinh viên có thể học các môn ngoài danh sách CTĐT để đáp ứng tín chỉ tự chọn tự do và có thể học nhiều hơn ngưỡng. Việc chọn môn nào khi dư, điều kiện được công nhận, cách tính điểm và xử lý phân bổ chưa được quyết định; không tự chọn môn điểm cao nhất.

**Phạm vi lộ trình đã chốt:** nếu khối tự chọn tự do còn thiếu, Pods biểu diễn và đề xuất phần tín chỉ cần hoàn thành của khối, không đề xuất môn cụ thể. Ví dụ nguồn báo yêu cầu 9 TC và đã đạt 3 TC thì phần chênh lệch theo nguồn là 6 TC; nguồn chưa có một trong hai số thì phần còn lại là chưa rõ. Các môn đã học vẫn được giữ khi có dữ liệu, nhưng không cần xác định chính xác môn nào tạo ra 3 TC để hiển thị yêu cầu còn lại. Quy tắc phân bổ môn và tín chỉ dư sẽ xử lý sau.

## Mẫu myBK đã kiểm tra

- Tiến độ KHMT 2023 có dòng `khoikienthucid=90241`, loại `TUCHON_TUDO`, tên “Tự chọn tự do”, yêu cầu 9 tín chỉ, nguồn ghi đã đạt 3 tín chỉ; mã và tên môn ở dòng này rỗng. Đây là thông tin của khối, không phải tên môn bị mất.
- CTĐT myBK công khai tương ứng cũng có khối ID 90241, loại `TUCHON_TUDO`, ngưỡng 9 tín chỉ và danh sách môn rỗng. BK_uni có một khối phạm vi `any` với ngưỡng 9 nhưng ảnh chụp BK_uni chưa giữ ID khối myBK; không tự khẳng định hai bản ghi khớp chắc chỉ vì giống tên/ngưỡng.
- `IM3047` — Giao tiếp trong Kinh doanh — có dòng trong mục `NGOAICTDT` của tiến độ. Chưa có bằng chứng ở các trường đã kiểm tra rằng 3 tín chỉ được ghi cho khối trên được phân bổ chính từ IM3047. Cần giữ cả thông tin môn và con số của khối, không tự kết nối chúng thành kết quả xét chính thức.

## Thiết kế database ứng dụng

Các bảng sau là thiết kế cho bước lưu dữ liệu cá nhân/phương án; **chưa được tạo** vì cần xây chủ sở hữu và phiên đồng bộ trước. Không ghi dữ liệu sinh viên vào bảng CTĐT chung.

1. **Khối CTĐT:** `requirement_group` giữ chương trình/phiên bản, nguồn, ngưỡng, phạm vi chọn theo nguồn và trạng thái kiểm chứng. Với khối danh sách mở, không bắt buộc liệt kê toàn bộ môn vào `group_course`. Việc nối ID khối myBK vào khối ứng dụng cần một bảng ánh xạ có nguồn và trạng thái xác minh; ID `90241` là ID myBK, không phải UUID trong snapshot BK_uni.
2. **Lần học thực tế:** mỗi `course_attempt` thuộc một sinh viên và lần đồng bộ, có mã môn nguồn, môn liên kết trong danh mục nếu xác định được, tín chỉ nguồn, kỳ, kết quả và nguồn. Mã môn có thể chưa có trong danh mục chung; không bắt buộc môn phải có trong `curriculum_course`. Nhiều lần học cùng mã là các bản ghi khác nhau.
3. **Ứng viên thuộc khối:** `elective_candidate` gắn sinh viên, phiên bản CTĐT và khối; trỏ tới lần học thực tế hoặc lựa chọn môn dự kiến trong một phương án. Lưu nguồn, trạng thái đủ điều kiện và phân bổ riêng; cho phép nhiều ứng viên hơn ngưỡng. Dữ liệu đồng bộ thực tế và lựa chọn dự kiến không ghi đè nhau. Các khóa và ràng buộc sở hữu phải đảm bảo sinh viên/phương án/khối cùng ngữ cảnh.
4. **Kết quả phân bổ:** khi đã chốt quy tắc nghiệp vụ, lưu kết quả tính theo từng lần giải, ứng viên nào được phân bổ cho khối nào, tín chỉ được tính và lý do. Không xóa ứng viên dư và không cộng trùng cùng một tín chỉ vào nhiều khối khi chưa có quy tắc cho phép.
5. **Tiến độ nguồn:** lưu riêng ID khối, ngưỡng và số tín chỉ myBK báo trong từng lần đồng bộ. Dù sau này Pods tính ra phân bổ riêng, vẫn hiển thị được nguồn gốc và khác biệt thay vì sửa số của myBK.

Ví dụ: khối yêu cầu 9 TC, sinh viên có 14 TC môn ứng viên: lưu đủ 14 TC và trạng thái của từng môn; chưa kết luận môn nào được tính, bao nhiêu tín chỉ dư, điểm trung bình hay đủ điều kiện tốt nghiệp cho đến khi có luật được xác minh.

## Đã làm trong code

- `progress.py` nhận diện riêng dòng `TUCHON_TUDO` không có mã môn là thông tin khối, không báo đó là môn thiếu mã.
- `free_electives.py` giữ danh sách ứng viên, nhiều lần học và tín chỉ chưa biết; không giới hạn danh sách theo ngưỡng, không mặc định hợp lệ hay phân bổ. Đây là mô hình xử lý trong bộ nhớ, chưa phải việc lưu database hay áp luật solver.
- Hàm `free_elective_requirement` biểu diễn số tín chỉ còn thiếu theo tiến độ nguồn, không đề xuất môn; đây cũng chưa phải solver hay xác nhận tốt nghiệp.
