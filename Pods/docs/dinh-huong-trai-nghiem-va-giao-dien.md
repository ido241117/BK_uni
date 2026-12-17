# Pods — định hướng trải nghiệm và giao diện

Trạng thái: bản đề xuất đầu tiên để cùng xem; chưa phải thiết kế cuối. Ngày 25/11/2026.

## Mục tiêu trải nghiệm

Một sinh viên mở Pods cần nhanh chóng biết mình đang ở bước nào, thông tin nào cần kiểm tra, hành động tiếp theo là gì, và thay đổi một giả định thì lộ trình thay đổi ra sao. Giao diện nên trong, sáng, nét rõ ràng, tối giản nhưng có cá tính và cảm giác tinh tế; tránh cảm giác xám và quá nhiều ô rời rạc. Đây là mô tả lấy từ trao đổi với bạn, còn cách thể hiện cụ thể là đề xuất để thử.

## Hành trình được đề xuất

1. **Bắt đầu:** giải thích ngắn Pods giúp xem và thử lộ trình đến tốt nghiệp. Đưa ra bước tiếp theo rõ ràng để bắt đầu; cách đăng nhập còn mở.
2. **Kết nối thông tin học tập:** hướng dẫn sinh viên kết nối myBK, giải thích những nhóm dữ liệu được dùng. Cách kết nối và phương án thay thế chưa chốt.
3. **Kiểm tra trước khi lập lộ trình:** sinh viên nhìn lại chương trình, kết quả đã học và môn đang học; xác nhận hoặc chỉnh những điểm chưa đúng. Cách xử lý thiếu dữ liệu cần thiết kế tiếp.
4. **Xem lộ trình:** Pods tự đề xuất kế hoạch. Ưu tiên cho thấy dự kiến hoàn thành khi nào và hành trình theo từng học kỳ; có lối rõ ràng để bắt đầu thử thay đổi.
5. **Điều chỉnh và giải lại:** sinh viên dời môn, chọn kỳ hè hoặc thay đổi giả định; thay đổi giữ ở trạng thái chờ cho đến khi bấm giải. Nếu giải không được, giải thích lý do trong phạm vi có thể xác định.
6. **So sánh:** cho thấy giả định khác nhau, sự thay đổi kỳ dự kiến hoàn thành, tín chỉ theo kỳ và các môn đổi kỳ. Hình thức lưu và so sánh còn mở.

Đây là thứ tự trải nghiệm đề xuất, không mặc định là sáu trang riêng hay sáu bước bắt buộc trong mọi lần sử dụng. Sinh viên quay lại có thể đi thẳng vào lộ trình đã có; cách lưu vẫn chưa chốt.

## Bản đồ màn hình ở mức ý tưởng

| Không gian | Câu hỏi của sinh viên | Hành động chính dự kiến |
| --- | --- | --- |
| Bắt đầu / kết nối | Pods giúp mình gì, dữ liệu lấy từ đâu? | Bắt đầu, kết nối hoặc tiếp tục |
| Kiểm tra thông tin | Thông tin chương trình và môn học đã đúng chưa? | Xem lại, chỉnh khi cần, tạo lộ trình |
| Lộ trình | Mình dự kiến hoàn thành khi nào và từng kỳ học gì? | Xem kỳ học, thử điều chỉnh |
| Chỉnh phương án | Nếu mình đổi một điều thì chuyện gì xảy ra? | Chỉnh, sau đó bấm giải lại |
| So sánh | Các giả định và kết quả khác nhau ở đâu? | Đối chiếu và chọn phương án để tiếp tục |

Các không gian này có thể là trang, phần trong trang hoặc bảng mở bên cạnh. Chưa quyết định cấu trúc điều hướng cuối cùng.

## Phân cấp nội dung của màn hình lộ trình

**Đề xuất:**

1. Cho biết sinh viên đang xem lộ trình nào và đây là kết quả dự kiến.
2. Đặt thông tin dự kiến hoàn thành ở vị trí dễ thấy nhất, kèm ngữ cảnh vừa đủ.
3. Hiện các học kỳ theo thứ tự, mỗi kỳ có tên, tổng tín chỉ và môn. Hướng đang được quan tâm: tên kỳ bên trái, môn bên phải, các kỳ xếp dọc.
4. Cho thấy rõ nơi sinh viên có thể bắt đầu điều chỉnh; sau chỉnh sửa, phân biệt thay đổi chờ giải với kết quả đã tính.
5. Đặt hành động **Giải lại** ở nơi dễ thấy khi có thay đổi; kết quả và giải thích gắn với nội dung liên quan.
6. Có đường dẫn rõ ràng tới so sánh phương án; không mặc định cách lưu khi chưa quyết định.

Chi tiết như kéo thả, bấm để chuyển kỳ, vị trí nút và cách hiển thị trên điện thoại cần thử bằng bản nháp trước khi chốt.

## Định hướng thị giác

**Đã nghe từ bạn:** tối giản nhưng sang và nghệ thuật; sáng, trong, nét rõ; không thích nền xám và nhiều ô tách rời. Bạn nhắc Lucid, OriginKit, 21st.dev, GetLayer và Motion Sites như những nguồn cảm hứng, chưa chọn mẫu cụ thể. Chưa khẳng định một hệ chữ hay phong cách cụ thể của bất kỳ nguồn nào vì chưa có mẫu được chọn.

**Đề xuất để thử:**

- Dùng nền sáng có sắc màu nhẹ, độ tương phản đủ rõ; chọn một màu chủ đạo và một màu nhấn có chủ đích thay vì tô nhiều màu. Bảng màu cụ thể chưa chốt.
- Chữ không chân rõ nét, có hỗ trợ tiếng Việt tốt; phân biệt tiêu đề, thông tin chính, chú thích bằng kích thước, độ đậm và khoảng cách. Không tự nhận một phông là phông của Lucid khi chưa có mẫu xác thực.
- Tạo nhịp bằng khoảng trắng, đường phân cách, căn lề và nhóm nội dung; chỉ dùng khung khi nó giúp phân biệt hoặc tương tác rõ hơn.
- Chọn một hệ chiều rộng nội dung và lề nhất quán, đồng thời thay đổi theo màn hình lớn/nhỏ. Con số chính xác sẽ được thử trên bản thiết kế.
- Mỗi màn hình có một hành động chính rõ ràng; các trạng thái như đang xem, đã chỉnh, đang giải, có kết quả hoặc gặp vướng mắc phải dễ nhận biết.
- Chuyển động nếu có chỉ hỗ trợ định hướng và phản hồi tương tác; không cản đọc hay thao tác.

### Tham khảo MTWorkspace

Đọc mã giao diện MTWorkspace cho thấy dự án có thanh điều hướng phân nhóm, tab cho bảng điểm/tiến độ, trạng thái kết nối SSO và các chỉ số học tập. Đây là những ví dụ hữu ích để cân nhắc cách gọi tên và tổ chức thông tin sinh viên đã quen.

Pods không mặc định lấy nguyên bố cục, danh sách chức năng, màu hay các thẻ chỉ số của MTWorkspace. Trang lộ trình cần được thiết kế theo hành động chính của Pods và sở thích bạn mô tả: sạch, gọn, thoáng, sáng và rõ ràng. Đây là nhận xét từ đọc mã, chưa phải đánh giá sau khi trực tiếp trải nghiệm giao diện chạy thật.

## Lộ trình thiết kế tiếp theo

1. Dùng định hướng trên để tạo một hoặc vài hướng hình ảnh có thể nhìn và so sánh, trước khi quyết định design system.
2. Chọn hướng phù hợp, rồi phát triển các thành phần dùng chung: màu, chữ, khoảng cách, nút, trạng thái và các thành phần lộ trình.
3. Thiết kế từ hành trình tổng thể tới từng màn hình, gồm cả trạng thái trống, dữ liệu thiếu, thay đổi chờ giải, lỗi và so sánh.
4. Kiểm tra trải nghiệm với dữ liệu minh họa; chỉ sau đó cụ thể hóa kỹ thuật và tích hợp.

## Còn mở

Mẫu tham khảo cụ thể; màu và font; mức độ cá tính; cấu trúc điều hướng; các bước đăng nhập và kết nối; hình thức chỉnh và so sánh; cách lưu phương án; quy tắc nội dung và dữ liệu. Các chi tiết trong bản HTML cũ chỉ là thử nghiệm, không phải quyết định thiết kế.
