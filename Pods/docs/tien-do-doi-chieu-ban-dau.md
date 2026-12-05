# Tiến độ myBK và đối chiếu ban đầu

Ngày 25/11/2026. Adapter trong `backend/pods/progress.py` đọc response tiến độ có `code=200`, giữ các trường khối, cờ xét và từng dòng môn; nhóm các dòng theo ID khối. Không tự đoán ý nghĩa của cờ hay gộp khối theo tên. Dòng không có ID khối được giữ riêng, cùng ID nhưng giá trị khối mâu thuẫn được cảnh báo.

Bước đối chiếu yêu cầu mã CTĐT của sinh viên phải trùng chính xác mã bản CTĐT công khai. Sau đó so sánh cặp ID khối/mã môn; khác biệt là thông tin cần xem tiếp, không tự coi là sai hay kết luận điều kiện tốt nghiệp. Mã CTĐT cần được lấy từ nguồn thông tin sinh viên/CTĐT, không tự lấy từ các dòng tiến độ nếu response không cung cấp.

Đã thử trong bộ nhớ với mẫu của một sinh viên KHMT 2023: 99 dòng, 19 ID khối, 95 cặp khối/môn trùng; 3 cặp chỉ có trong tiến độ đều được nguồn ghi là môn ngoài CTĐT; không có cặp nào chỉ thuộc CTĐT công khai. Một dòng không có mã môn là dòng thông tin khối tự chọn tự do, không phải môn thiếu mã: xem [thiết kế tự chọn tự do](tu-chon-tu-do.md). Đây là so sánh hai response của một trường hợp cụ thể, không chứng minh mọi ngành đầy đủ hay giống nhau. Không ghi dữ liệu cá nhân ra file hoặc database trong lần thử này.

## Điều cần kiểm tra khi thiết kế solver

`docs/02-ke-hoach.md` là tham khảo, không phải luật tự động của Pods. Ngay trong tài liệu có các phương án khác nhau về khoảng tín chỉ kỳ chính, điều kiện dùng tín chỉ tích lũy và giả định điều kiện tốt nghiệp đã đạt. Các giá trị và trường hợp ngoại lệ cần đối chiếu quy định trường có hiệu lực, thời điểm áp dụng và dữ liệu từng CTĐT trước khi mã hóa. Không dùng số 11–25 cho tất cả hay mặc định ngoại ngữ/MOS/GDTC đã đạt chỉ vì dữ liệu chưa được cung cấp.

Môn ngoài CTĐT cũng không tự được tính vào khối tự chọn tự do chỉ vì xuất hiện ở tiến độ: cần căn cứ về điều kiện và phân bổ. Thiếu dữ liệu hay khác nhau giữa hai nguồn phải giữ là chưa rõ, không tự coi sinh viên đã đạt hoặc chưa đạt.

Chưa có adapter đăng nhập/đồng bộ myBK, bảng lưu tiến độ sinh viên hay solver trong bước này.
