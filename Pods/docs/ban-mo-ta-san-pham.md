# Pods — bản mô tả sản phẩm đầu tiên

Ngày: 25/11/2026 · Trạng thái: bản nháp để cùng xem và điều chỉnh.

Tài liệu này phân biệt điều bạn đã chốt, đề xuất của mình và các vấn đề còn mở. Nó chưa phải đặc tả kỹ thuật hay thiết kế giao diện cuối cùng.

## Mục đích

**Đã thống nhất:** Pods hỗ trợ sinh viên lập và khám phá lộ trình học từ tình hình hiện tại đến khi dự kiến tốt nghiệp. Phiên bản đầu tập trung vào việc lập lộ trình và thử những phương án khác nhau.

Pods sử dụng thông tin học tập của sinh viên cùng dữ liệu chương trình đào tạo, đối chiếu các môn và điều kiện còn thiếu, sau đó đề xuất lộ trình theo học kỳ. Kết quả là kế hoạch dự kiến, dựa trên dữ liệu và giả định tại thời điểm giải.

## Hành trình chính

**Đề xuất của mình, dựa trên những gì đã bàn:**

1. Sinh viên bắt đầu sử dụng Pods và kết nối dữ liệu học tập từ myBK.
2. Pods nhận thông tin và cho sinh viên kiểm tra lại, đặc biệt là chương trình đào tạo và các môn đang học. Cách xác nhận cụ thể còn thiết kế.
3. Pods tự tạo một lộ trình từ hiện tại đến kỳ dự kiến tốt nghiệp.
4. Sinh viên xem toàn cảnh, chỉnh các giả định hoặc lộ trình, rồi chủ động bấm **Giải lại**.
5. Pods cho biết kết quả thay đổi thế nào; nếu không thể giải theo các lựa chọn hiện tại, giải thích lý do trong khả năng dữ liệu và bộ giải cho phép.

Luồng này có thể thay đổi khi thiết kế trải nghiệm. Chưa quyết định phương thức đăng nhập Pods hoặc chi tiết kết nối SSO.

## Những điều bạn đã chốt

- Pods tự đề xuất lộ trình ban đầu; sinh viên không cần tự xếp toàn bộ môn trước.
- Sinh viên cần thấy kỳ dự kiến tốt nghiệp, các học kỳ chính và hè, số tín chỉ và những môn trong từng kỳ.
- Mặc định không học hè. Sinh viên chọn từng kỳ hè muốn học, sau đó bấm giải lại.
- Môn đang học mặc định giả định đậu; sinh viên có thể thử giả định rớt cho từng môn.
- Sinh viên có thể dời môn trong bản nháp và thực hiện nhiều chỉnh sửa trước khi bấm giải lại.
- Vẫn cho dời môn ngay cả khi vị trí mới có thể không hợp lệ. Sau khi bấm giải lại, Pods giải thích nếu không tạo được lộ trình theo thay đổi đó.
- Sinh viên muốn thử và so sánh nhiều phương án, thấy rõ sự khác biệt giữa giả định và kết quả; cách lưu hoặc trình bày các phương án chưa chốt.
- Giao diện dạng các học kỳ xếp dọc, tên kỳ bên trái và môn bên phải là hướng bạn muốn thử; chưa phải thiết kế cuối.

## Trải nghiệm đề xuất để kiểm chứng

Mình đề xuất bắt đầu với một màn hình lộ trình: phần đầu nêu kỳ dự kiến tốt nghiệp; bên dưới là các học kỳ theo thứ tự, mỗi kỳ có số tín chỉ và danh sách môn. Sinh viên có thể xem chi tiết và chỉnh trên lộ trình.

Khi so sánh phương án, ưu tiên làm rõ: giả định nào thay đổi, kỳ dự kiến tốt nghiệp thay đổi thế nào, môn nào chuyển kỳ và khối lượng từng kỳ khác nhau ra sao. Cách trình bày trực quan, lưu bao nhiêu phương án và có cần lưu thủ công vẫn để mở.

Đây là đề xuất để dựng nháp và lấy phản hồi, không phải giao diện đã được duyệt.

## Cách nhìn về điều kiện và lựa chọn

**Đề xuất khung chung:**

- **Điều kiện bắt buộc:** các yêu cầu cần thỏa để một lộ trình được coi là hợp lệ, tùy dữ liệu và quy định áp dụng.
- **Lựa chọn của sinh viên:** những gì sinh viên muốn thử, như kỳ hè, dời môn và giả định đậu/rớt. Ý nghĩa cứng hay mềm của từng lựa chọn cần xác định riêng.
- **Ưu tiên mềm:** tiêu chí giúp chọn giữa những phương án có thể giải, chẳng hạn hoàn thành sớm hay phân bố tín chỉ; danh sách, thứ tự và cách sinh viên điều khiển chưa chốt.
- **Dữ liệu và giả định:** những điều đầu vào đã biết, chưa chắc chắn hoặc được giả định; cần giải thích phù hợp trong kết quả.

Kế hoạch BK_uni là nguồn tham khảo, không mặc định là luật của Pods. Cần phân biệt quy định có nguồn, lựa chọn cũ và đề xuất mới; kiểm tra các trường hợp mâu thuẫn trước khi triển khai.

## Dữ liệu đã khảo sát

- MTWorkspace được clone riêng trong `BK_uni/MTWorkspace`. Code hiện có luồng SSO và lấy bảng điểm myBK; chưa được kiểm chứng đăng nhập thật trong phiên làm việc này.
- Dữ liệu mẫu myBK có kết quả theo học kỳ và theo môn. Response thông tin sinh viên do bạn cung cấp có `curriculum.code` và ID sinh viên; một response tiến độ khác có `mactdt`.
- Response thời khóa biểu theo sinh viên và học kỳ có mã môn, tên, tín chỉ và thông tin lịch. Một môn có thể có nhiều dòng; có cả hoạt động không tín chỉ. Chưa xác nhận thời khóa biểu luôn đầy đủ mọi môn đã đăng ký hoặc cách tự xác định học kỳ hiện tại.
- Code BK_uni có trường `curricula.source_code` và từng đối chiếu mã chương trình myBK từ PDF. Dữ liệu chương trình cũ là nguồn có thể lựa chọn đưa vào database Pods sau khi kiểm tra.
- Dữ liệu thực trong `docs/1soapi.md` chứa thông tin cá nhân; không chép dữ liệu đó vào ví dụ công khai. Cần dùng dữ liệu mẫu đã ẩn thông tin khi chia sẻ.

## Còn mở

- Đăng nhập Pods: Google, tài khoản riêng, SSO trường hoặc kết hợp; tính khả thi của đăng nhập trực tiếp qua SSO cần xác minh.
- Quy trình xác nhận dữ liệu, trường hợp thiếu hoặc sai, đồng bộ lại và nguồn dự phòng như PDF.
- Danh sách ưu tiên mềm, mặc định và mức độ sinh viên có thể điều khiển; quy tắc tín chỉ và các điều kiện theo đúng nguồn áp dụng.
- Ý nghĩa chính xác của việc dời môn khi giải lại, trường hợp nhiều thay đổi xung đột, và cách giải thích khi chưa tìm được nguyên nhân chắc chắn.
- Cách xử lý môn tự chọn, chuyên ngành, điều kiện tốt nghiệp, môn học cải thiện và dữ liệu mở môn chưa đầy đủ.
- Cách trình bày, lưu, khôi phục và so sánh nhiều phương án; các giới hạn sản phẩm nếu có.
- Phong cách hình ảnh, design system, cách hiển thị trên màn hình nhỏ; bố cục và tương tác sẽ được thử qua bản nháp.
- Thiết kế database riêng, bộ giải, phân quyền, cách bảo vệ dữ liệu, triển khai và vận hành; chưa chọn công nghệ cuối cùng.

## Các bước tiếp theo

1. Cùng xem bản mô tả này, chỉnh chỗ chưa đúng ý.
2. Phác trải nghiệm và bản nháp màn hình lộ trình để bạn nhìn và góp ý.
3. Thiết kế dữ liệu, bộ giải và hệ thống dựa trên trải nghiệm được thống nhất; kiểm tra phần có thể dùng lại từ BK_uni.
4. Xây từng phần trong thư mục `Pods`, chạy thử và hoàn thiện theo mục tiêu production.
