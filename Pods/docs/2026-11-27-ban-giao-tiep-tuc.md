# Bàn giao Pods — 27/11/2026

## Cập nhật cuối buổi

- Pods và PostgreSQL riêng của Pods đã được tắt theo yêu cầu. Workspace đang ở nhánh `feature/goi-y-hoc-phan`; frontend và backend BK_uni được bật lại trên `http://localhost:5173` và cổng API 3210. Pods nằm trong thư mục riêng, hiện là dữ liệu chưa được Git theo dõi; đừng xóa hoặc ghi đè. Trạng thái tiến trình có thể thay đổi sau khi đóng máy.
- Tổng quan Pods được thu gọn; tab Môn & khối mở theo khối, Bảng điểm mở theo học kỳ rồi môn. Bảng điểm hiện có điểm tổng kết và điểm chữ, chưa lấy được điểm thành phần. API `BANGDIEM_MONHOC` đã được gọi lại bằng phiên do chủ tài khoản cung cấp và chỉ thấy các trường điểm tổng kết, không có danh sách điểm thành phần lồng trong response. Cần tìm request được gọi khi mở chi tiết môn trên trang myBK; không lưu token hoặc điểm vào tài liệu.
- Tạo phương án thử mặc định không yêu cầu điền tín chỉ từng kỳ: kỳ chính ưu tiên mềm 15–18 TC, kỳ hè mặc định tắt; điều chỉnh nằm trong phần mở rộng. Lựa chọn giới hạn tín chỉ do người dùng nhập là giới hạn riêng của phương án, không tự coi là quy định trường.
- Đã nối bước thử chọn một số môn đang học từ khối tự chọn sang tự chọn tự do trong bản nháp, bằng hộp chọn tại phần giả định của lộ trình. Khi giải, đóng góp giả định được bỏ khỏi khối nguồn và tính vào tự do, dư được báo riêng. Mới hỗ trợ trường hợp đủ dữ liệu, giả định đạt, đúng một khối tự chọn dạng danh sách khớp nguồn; chưa hỗ trợ kéo thả, môn đã hoàn thành, ngoài tiến độ hoặc lưu lựa chọn lâu dài. Chưa xác minh đây là phân bổ chính thức của trường.
- Đã chạy 234 kiểm thử backend thành công sau thay đổi trên. Thử bằng mẫu học tập lịch sử: 4 môn đủ điều kiện thử lựa chọn, một lần giải có lựa chọn chuyển khối trả phương án thử; chưa thay thế kiểm thử trực tiếp luồng giao diện và xác minh nghiệp vụ.
- Tầm nhìn what-if và GPA đã ghi trong `docs/2026-11-27-ban-nhap-va-what-if.md`. Chỉnh lộ trình trực tiếp, kéo thả, so sánh/lưu bản nháp và tính GPA theo điểm giả định hoặc mục tiêu vẫn chưa hoàn thiện.
- Về SSO: đã bàn khả năng cho sinh viên đăng nhập trên trang SSO trường rồi quay lại Pods qua CAS, thay vì nhập mật khẩu vào Pods. Đây là hướng đáng cân nhắc nhưng **chưa chốt**, chưa xác nhận trường có đăng ký Pods làm service hay cấp quyền truy cập dữ liệu myBK cho ứng dụng không. Phải phân biệt xác thực vào Pods với quyền đọc dữ liệu myBK: ticket cấp cho Pods không tự là token myBK. Luồng local hiện tại nhận mật khẩu tại Pods, backend đăng nhập vào CAS/myBK rồi dùng token myBK đọc dữ liệu; không lưu mật khẩu/token theo code hiện tại. Không khẳng định đã tích hợp SSO chính thức hay đã được trường chấp thuận.

## Mục tiêu và cách làm việc

Pods là sản phẩm riêng trong `Pods/`, giúp sinh viên xem và điều chỉnh kế hoạch học từ hiện tại đến lúc tốt nghiệp. Có thể tham khảo dữ liệu và code BK_uni nhưng phải kiểm chứng các quyết định cũ. Người dùng muốn cùng làm từng bước; chủ động đề xuất, nhận xét khi một ý tưởng có vấn đề và nói rõ phần đã làm, phần còn giả định. Không cần hỏi lại các quyết định đã chốt; khi gặp nghiệp vụ cần ý kiến thì giải thích và hỏi cụ thể.

## Những quyết định đã chốt

- myBK cung cấp dữ liệu cá nhân gồm chương trình, khối/tiến độ, kết quả và lịch; PostgreSQL của Pods giữ dữ liệu CTĐT và quan hệ môn để bổ sung, đối chiếu. Không mặc định hai nguồn giống nhau.
- Lộ trình cho phép đặt tín chỉ từng kỳ, học hè chỉ khi bật, giả định đạt/chưa đạt các môn đang học. Người dùng có thể dời môn, giữ và giải thích thao tác chưa hợp lệ, bấm giải lại, so sánh nhiều phương án; các thao tác sau chưa hoàn thành trên web.
- Tiên quyết cần đạt kỳ trước; song hành cần đạt trước hoặc đồng thời theo giả định phương án. Môn từng đạt không bị mất trạng thái đạt vì đang học cải thiện. Dùng trạng thái đạt từ myBK, không tự quyết ngưỡng điểm khi nguồn đã có cờ đạt.
- Tự chọn tự do thể hiện số tín chỉ còn cần, không tự đề xuất môn cụ thể; phân bổ tín chỉ dư xử lý sau. Tín chỉ là số nguyên.
- Lịch sử mở môn để sinh viên xem và có thể trở thành ưu tiên mềm nội bộ. Không dùng lịch sử chưa đầy đủ làm điều kiện cứng; ưu tiên này chưa tự bật trong đường giải web.
- Giao diện sạch, thoáng, vui và dễ thương nhưng chuyên nghiệp, ít xám, có sáng/tối; người dùng đã thích hướng màu và độ bóng hiện tại.

## Trạng thái code

- `backend/pods/local_web.py`: web local, kết nối SSO/myBK và đọc dữ liệu học tập; dữ liệu phiên giữ trong RAM, hết hạn 30 phút hoặc khi ngắt kết nối. Không coi đây là hệ thống xác thực/phân quyền production. Không ghi thông tin đăng nhập, cookie hay token vào tài liệu/log.
- `backend/pods/catalog_reader.py`: đọc CTĐT Pods local theo chính xác mã chương trình và đọc chi tiết công khai để đối chiếu nhóm.
- `backend/pods/session_planning.py`: ghép dữ liệu phiên, CTĐT, nhóm và lựa chọn kỳ vào bộ giải thử. Chặn khi thiếu nguồn hoặc gặp quan hệ/đầu vào chưa hỗ trợ. Kết quả là thí nghiệm, không xác nhận tốt nghiệp; quan hệ chưa được xác minh đầy đủ.
- `frontend/roadmap.html` và `roadmap.js`: đã nối kiểm tra đầu vào và tạo phương án thử với số kỳ chính, giới hạn tín chỉ từng kỳ, bật kỳ hè và giả định đạt/chưa đạt các môn trên thời khóa biểu. Kết quả hiển thị theo kỳ. Chưa có dời môn, giải lại theo chỉnh sửa, lưu và so sánh phương án.
- Luật khối hiện dựa trên bằng chứng hạn chế, chủ yếu một mẫu tiến độ sinh viên; chưa xác minh đúng toàn bộ 132 CTĐT. Chứng chỉ và các điều kiện khác được hiển thị riêng; chuyên ngành, môn tương đương và xét tốt nghiệp chưa đầy đủ. Thời khóa biểu có thể chứa mục không phải môn đăng ký.
- Có loại quan hệ `prior` (học trước), khác tiên quyết. Đường giải phiên không tự bật giả định cho loại này; gặp loại chưa hỗ trợ thì báo cần kiểm tra. Thiếu một quan hệ trong nguồn vẫn có thể khiến solver không biết để kiểm tra.

## Đã kiểm tra và giới hạn

- Sau thay đổi gần nhất: 10 kiểm thử `test_local_web.py` và 3 kiểm thử `test_session_planning.py` đạt; `node --check Pods/frontend/roadmap.js` đạt. Kiểm thử web dùng dữ liệu giả.
- Đường giải mới đã chạy với mẫu tiến độ, điểm và lịch lịch sử được lưu sẵn, cho kết quả thử với kỳ và giới hạn tín chỉ giả định. Đây không phải test một phiên myBK thực tế trên trình duyệt và không chứng minh lộ trình đúng hay đủ điều kiện tốt nghiệp.
- SSO từng được thử thật trước các thay đổi mới; toàn bộ luồng client → kết nối myBK → lựa chọn → giải → hiển thị sau thay đổi gần nhất **chưa được kiểm thử từ đầu trên trình duyệt**.

## Việc tiếp theo

1. Kiểm thử luồng từ client đến backend/solver bằng phiên myBK thực tế: kết nối, kiểm tra thông tin và kỳ, chọn kỳ/tín chỉ/giả định, giải và đối chiếu kết quả với nguồn. Không in/lưu mật khẩu, token, điểm hay danh sách cá nhân vào log hoặc tài liệu. Làm rõ nguồn gốc nếu gặp kết quả bất thường; sửa lỗi đã xác định.
2. Rà độ đúng và phạm vi nguồn quan hệ theo mã CTĐT, cách nhận diện `prior`, tiên quyết/song hành, cùng độ khớp khối và môn giữa tiến độ với CTĐT. Không khẳng định dữ liệu đủ chỉ vì solver có nghiệm.
3. Hoàn thiện dời môn, giữ thao tác sai và giải thích, giải lại, lưu và so sánh phương án; kiểm thử học lại/cải thiện, điều kiện chuyên ngành, môn tương đương và tín chỉ tự do.
4. Trước production: thiết kế tài khoản, lưu dữ liệu cá nhân/phương án, quản lý phiên và phân quyền, bảo mật, vận hành, sao lưu và triển khai. Không mở bản localhost hiện tại trực tiếp ra Internet.

## Chạy lại

Từ thư mục `BK_uni` trong PowerShell:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\Pods\tools\start-local.ps1
```

Mở `http://127.0.0.1:8765`. Khởi động lại backend sau thay đổi code; phiên RAM cũ sẽ mất. Chi tiết môi trường và kiểm thử xem `Pods/README.md`.
