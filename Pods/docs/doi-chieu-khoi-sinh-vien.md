# Đối chiếu khối tiến độ với khối CTĐT Pods

Ngày 25/11/2026. `backend/pods/group_matching.py` tìm các cặp khối **ứng viên**, chưa tự lưu ánh xạ xác nhận hay biến kết quả thành điều kiện solver.

## Cách đối chiếu

- Chọn chính xác mã và phiên bản CTĐT Pods, và bản CTĐT công khai myBK có cùng mã. Giữ ID khối myBK của tiến độ để nối với ID khối trong bản công khai; không ghép theo tên khối.
- Chỉ so sánh khối gốc của Pods với khối myBK. Một ứng viên danh sách phải có tập mã môn không rỗng trùng hoàn toàn; ghi riêng ngưỡng tín chỉ có trùng không. Nếu nguồn có mã môn thiếu hoặc trùng trong cùng khối, không gọi đó là tập trùng hoàn toàn.
- Với khối tự chọn tự do không liệt kê môn, cần đúng loại tự chọn tự do của myBK, phạm vi `any` ở Pods và ngưỡng tín chỉ trùng. Đây vẫn là ứng viên, không tự xác nhận.
- Khối con chuyên ngành không bị gộp vào khối gốc. Trường hợp một bên không có ứng viên, nhiều ứng viên hoặc ngưỡng không xác nhận được phải giữ lại để kiểm tra; không mặc định nguồn sai hoặc rỗng.

## Kết quả thử

- KHMT 2023: 5 cặp ứng viên, gồm 4 cặp trùng danh sách môn và 1 cặp tự chọn tự do cùng ngưỡng. Cả 5 cặp có ngưỡng tín chỉ trùng theo hai nguồn. Có 5 khối con chuyên ngành trong Pods; 13 khối myBK không có ứng viên khối gốc Pods theo tiêu chí này. Trong 19 ID khối của tiến độ mẫu, 5 ID có ứng viên và 14 chưa có; khối ngoài CTĐT cũng được giữ lại. Các số này không kết luận thiếu 14 khối trong hệ thống trường.
- Quét 132 ảnh chụp CTĐT của BK_uni và các bản myBK đã tải: tìm được 356 cặp ứng viên; 112 khối gốc Pods và 1.807 khối myBK không có ứng viên theo tiêu chí trên. Có 46 cặp danh sách môn trùng nhưng ngưỡng tín chỉ không trùng hoặc không đủ dữ liệu để so sánh. Không thấy cặp mơ hồ một–nhiều theo tiêu chí này trong tập đã thử; điều đó không chứng minh ánh xạ đúng về nghiệp vụ.
- Đây là thống kê so sánh cấu trúc nguồn, không phải độ chính xác hay mức sẵn sàng sản phẩm. Thực tế các nguồn có thể biểu diễn yêu cầu khác nhau và khối gốc có thể tổng hợp nhiều khối hoặc môn khác.

## Giới hạn hiện tại

Kết quả chỉ dùng để kiểm tra. Chưa nhập ánh xạ xác nhận vào database; hợp đồng solver vẫn báo `student_group_mapping_unverified`. Không lấy sự trùng danh sách môn hay ngưỡng một mình làm bằng chứng đủ để tính tự động, và không coi các khối chưa khớp là hoàn thành.

## Nối theo mã môn mà không ép cấu trúc khối

`backend/pods/progress_catalog.py` giữ từng dòng trong khối myBK như nguồn tiến độ riêng, sau đó đối chiếu mã môn chính xác với danh sách môn của phiên bản CTĐT Pods. Một môn xuất hiện ở nhiều khối được giữ nhiều dòng; mã ngoài danh mục, dòng thiếu mã và dòng khối tự chọn tự do đều được giữ lại với trạng thái riêng. Trùng mã chỉ nói tìm thấy mã môn, không khẳng định đủ điều kiện, đồng nhất tín chỉ hoặc cách phân bổ khối.

Thử dữ liệu KHMT 2023 của một sinh viên: 94 dòng có mã trùng với danh sách môn Pods, 4 dòng có mã không thấy trong danh sách đó, và 1 dòng là yêu cầu khối tự chọn tự do. Trong 4 dòng không trùng có mục `CCGDTC` và 3 môn nguồn xếp vào `NGOAICTDT`; không tự coi chúng là lỗi hay môn không được học. Đặc biệt, không tự quy đổi `CCGDTC` thành `PE1003`/`PE1005` chỉ theo tên.

Hợp đồng solver nháp giữ thêm kết quả đối chiếu mã môn, nhưng chưa dùng nó thay luật phân bổ khối, chưa áp các cờ tiến độ thành đạt/rớt, và vẫn không sẵn sàng giải. Cần kiểm chứng cách dùng các khối, môn và trạng thái myBK để xác định yêu cầu còn lại, nhất là các khối ngoài danh sách, điều kiện tốt nghiệp và mâu thuẫn nguồn.
