# Pods — phân tích nguồn và thiết kế dữ liệu đề xuất

Ngày 25/11/2026 · Bản thảo để cùng xem; chưa chốt kiến trúc hay triển khai sản phẩm.

## 1. Câu hỏi cần giải quyết

Với một sinh viên đã kết nối myBK, dữ liệu tiến độ đã có đủ gì để lập lộ trình? Phần nào cần bổ sung từ đề cương hoặc dữ liệu khác? Pods thực sự phải lưu những gì, và dữ liệu CTĐT đã tải về local có cần duy trì không?

**Kết luận tạm:** dùng tiến độ myBK làm nguồn chính cho tiến độ của chính sinh viên; đề cương trường là nguồn có triển vọng bổ sung quan hệ môn. Chưa đủ chứng cứ để kết luận mọi quan hệ đều lấy được hoặc việc lưu toàn bộ CTĐT chung là bắt buộc. Không dùng kết quả này như xác nhận một lộ trình đã hợp lệ.

## 2. Đã kiểm chứng từng nguồn

| Nguồn | Nội dung quan sát được | Giới hạn đã biết |
| --- | --- | --- |
| SSO + thông tin sinh viên myBK | Kết nối phiên sinh viên; thông tin myBK trả ID, mã CTĐT, ngành, khóa và các trường cá nhân khác. | SSO là xác thực, dữ liệu do các API myBK trả. Chưa chốt đăng nhập Pods hay cơ chế duy trì phiên. Chỉ lưu trường cần thiết. |
| API tiến độ CTĐT của sinh viên | Có ID/tên/loại khối, môn, tín chỉ yêu cầu và đã đạt, các cờ xét, thông tin môn ngoài CTĐT. | Các response thử không thấy quan hệ tiên quyết/song hành. Có cờ/trạng thái cần hiểu đúng; môn chưa đạt trong tiến độ không tự phân biệt chắc chắn rớt/chưa học. Không xem nhãn `diemdat` ở mọi API có cùng ý nghĩa. |
| Bảng điểm theo học kỳ và môn | Có kỳ, mã môn, điểm và cờ đạt trong response đã xem; có cả kỳ miễn/chuyển điểm. | Cần kiểm chứng cách diễn giải các trường, môn học lại/cải thiện, kết quả chưa có điểm và dữ liệu không khớp. Không ghi đè kết quả trước bằng một trạng thái duy nhất. |
| Thời khóa biểu | Có các dòng lịch với mã môn, lớp và kỳ được yêu cầu. | Có thể có nhiều dòng cho cùng môn và hoạt động không tín chỉ; chưa xác nhận lịch luôn bao gồm mọi môn đăng ký hoặc tự cho biết kỳ hiện tại. Cần cho sinh viên kiểm tra. |
| CTĐT công khai | `v1/curriculum/{id}` có khối, môn trong khối và kế hoạch học nếu nguồn trả. | Một số bản là chuyên ngành có bản cha; một số mảng rỗng. Không thấy quan hệ môn trong mẫu; không đồng nhất bản rỗng với không có yêu cầu. |
| Đề cương công khai | `v1/subject-outlines/{id}/full` có trường `monhocdieukien`; đã quan sát mã `TQ`, `SHT`, `HT`, `KN`. | Chưa chứng minh đầy đủ, đúng phiên bản cho mọi môn/CTĐT. Null, rỗng và lỗi chưa được phép gộp thành “không có tiên quyết”. Cần xác minh ý nghĩa từng loại và nguồn áp dụng. |

**Đối chiếu một trường hợp:** tiến độ của bạn và CTĐT chung tương ứng có 18/18 ID khối và 95/95 cặp ID khối–mã môn trùng; có ba môn ở tiến độ được đánh dấu ngoài CTĐT. Đây là một hồ sơ và hai bản lấy ở các thời điểm cụ thể, chưa chứng minh luôn khớp cho người khác, khi cập nhật hoặc khi đổi chương trình.

**Độ phủ đề cương:** danh mục có 6.813 bản. Trong 3.045 mã môn xuất hiện trong các nhóm/kế hoạch của toàn bộ 1.481 bản CTĐT đã lọc, 1.828 mã có ít nhất một bản đề cương trong danh mục. Tập này có nhiều năm và loại chương trình; con số không đại diện cho từng sinh viên và không nói có bao nhiêu quan hệ đã được kiểm chứng.

**Phiên bản:** 1.534/3.351 mã môn có trong danh mục đề cương có nhiều hơn một bản. Ví dụ, CO2003 có hai bản, CI2139 có ba bản cùng kỳ 20261; các bản thử trong từng môn trả cùng tập quan hệ. Đây là mẫu nhỏ, không chứng minh mọi phiên bản đều giống nhau. Không tự chọn đề cương theo số phiên bản hoặc kỳ gần nhất làm quy tắc cuối khi chưa biết ý nghĩa áp dụng.

## 3. Dữ liệu vào cho một lần giải

```text
Sinh viên kết nối myBK
  → mã CTĐT + tiến độ khối/môn + bảng điểm + kỳ/môn đang học
  → kiểm tra và chuẩn hóa, giữ kết quả thật, nguồn và những gì chưa rõ
  + quan hệ môn từ đề cương đã đối chiếu phiên bản/nguồn
  + kịch bản do sinh viên chọn
  → kiểm tra đủ đầu vào → solver → kiểm lại + trả lộ trình và cảnh báo
```

- Mã CTĐT lấy từ myBK là điểm bắt đầu để nhận diện chương trình thực tế. Khóa sinh viên và năm áp dụng CTĐT được lưu riêng; nếu K25 dùng CTĐT K24 thì cần bằng chứng tương ứng, không tự gán theo năm gần nhất.
- ID khối + mã môn là khóa đối chiếu có căn cứ trong mẫu đã thử. Nếu thiếu, khác phiên bản hoặc có môn tương đương/ngoài CTĐT, giữ trạng thái cần xử lý; không tự ghép theo tên.
- Dữ liệu thực và giả định tách biệt. Một môn có thể đã đạt trước đó và đang học lại; giả định rớt lần hiện tại không được xóa kết quả đạt cũ. Chưa coi mọi môn trên thời khóa biểu chắc chắn là môn đang học mà không xác nhận.
- Cần dữ liệu về khối, ngưỡng, môn và trạng thái; quan hệ môn; kỳ lập kế hoạch; các điều kiện tốt nghiệp và kịch bản. Khối/bậc/khóa/điều kiện nào thiếu phải nêu rõ. Không gửi tên, email, mật khẩu hay token vào solver; điểm chỉ khi quy tắc cần dùng.
- Khi thiếu quan hệ, hệ thống phải đánh dấu **chưa xác minh**. Cách nào được phép tạo kết quả tạm và lời cảnh báo tới sinh viên còn là quyết định sản phẩm và cần kiểm tra; không tuyên bố lộ trình chắc chắn hợp lệ khi chưa kiểm được các điều kiện quan trọng. Phân biệt không có lời giải, hết thời gian và lỗi dữ liệu.

## 4. Ba cách tổ chức nguồn

| Cách | Mô tả | Lợi ích | Giới hạn cần xử lý |
| --- | --- | --- | --- |
| A. Gọi myBK khi cần | Mỗi lần giải lấy lại tiến độ và quan hệ/đề cương liên quan. | Ít bản sao lâu dài; tiếp cận thông tin nguồn mới khi gọi thành công. | Phụ thuộc phiên và khả năng phản hồi myBK; có thể cần nhiều request để lấy/đối chiếu đề cương; khó tái hiện kết quả nếu không lưu dữ liệu nguồn/tóm tắt. Chưa đo hiệu năng, giới hạn hay điều khoản sử dụng. |
| B. Giữ bản sao toàn bộ | Tải và đồng bộ CTĐT/đề cương chung vào Pods, rồi giải từ đó. | Chủ động tra cứu và kiểm tra dữ liệu; giảm phụ thuộc myBK khi giải phần dữ liệu chung. | Trùng dữ liệu; phải cập nhật, lưu nguồn/phiên bản và xử lý thiếu/sai. Tiến độ cá nhân vẫn cần nguồn riêng. Không thể giả định bản sao chính xác mãi mãi. |
| C. Kết hợp có chọn lọc | Lấy tiến độ cá nhân từ myBK; giữ tạm hoặc lưu có phiên bản dữ liệu quan hệ/đề cương thực sự cần; CTĐT chung chỉ giữ khi có nhu cầu được chứng minh. | Giảm việc sao chép không cần thiết, có thể tái sử dụng nguồn đã kiểm tra và so sánh khi có thay đổi. | Vẫn cần thiết kế đồng bộ, thời hạn dữ liệu, xóa, lưu bản chụp và xử lý phiên bản; phụ thuộc myBK cho lần đầu hoặc khi dữ liệu thay đổi. |

**Đề xuất để thảo luận, chưa chốt:** bắt đầu khảo sát C, nhưng chưa quyết định cache hay lưu lâu dài, và chưa mặc định nhập tất cả CTĐT. Chọn bằng cách đo các request thực tế, so sánh dữ liệu và làm rõ yêu cầu lưu/so sánh lộ trình của bạn. A có thể đủ nếu myBK phản hồi và khả năng tái hiện phù hợp; B chỉ có lý khi một tính năng hoặc yêu cầu vận hành cần.

## 5. Database Pods: tối thiểu và có điều kiện

Đây là **nhóm dữ liệu**, không phải schema đã duyệt:

1. **Nếu có tài khoản và lưu lộ trình:** định danh tài khoản, các phương án và kết quả/giả định sinh viên chọn lưu. Số lượng và cách lưu vẫn chưa chốt.
2. **Nếu cần tái hiện hoặc so sánh đáng tin:** nguồn, thời điểm đồng bộ, mã CTĐT/phiên bản, bản chụp hoặc định danh dữ liệu dùng khi giải, phiên bản luật và solver, kết quả. Phạm vi lưu và thời hạn phải chọn theo trải nghiệm và quyền riêng tư.
3. **Nếu giữ quan hệ đề cương:** môn, môn liên quan, loại gốc, ID đề cương, phiên bản/học kỳ áp dụng, thời gian kiểm tra và trạng thái xác minh; `không có dữ liệu` phải phân biệt với `đã xác nhận không có quan hệ`. Cách chọn phiên bản còn mở.
4. **Nếu giữ dữ liệu CTĐT chung:** chỉ các bản/môn/khối phục vụ mục đích cụ thể, có ID nguồn và phiên bản; không biến ảnh chụp hiện tại thành dữ liệu gốc vĩnh viễn. 1.481 bản đã tải là nguồn khảo sát, chưa quyết định giữ trong sản phẩm.
5. **Dữ liệu nhạy cảm và phiên:** chỉ thu thập những gì cần cho chức năng; không mặc định lưu mật khẩu trường, token hay toàn bộ response. Cách đăng nhập, thời hạn giữ, cách xóa và khôi phục cần thiết kế trước production.

## 6. Chỗ cần chứng minh tiếp

- API tiến độ có đầy đủ các môn tự chọn sinh viên có thể chọn, kể cả môn ngoài CTĐT, và điều kiện tốt nghiệp hay không? Một hồ sơ chưa đủ trả lời.
- Quy tắc chọn đề cương phù hợp CTĐT/kỳ nào? Khi nhiều bản cùng kỳ nhưng quan hệ khác, nguồn nào được ưu tiên? Cần mẫu và bằng chứng từ trường.
- Có bao nhiêu môn thực tế của từng CTĐT trọng tâm có đề cương và quan hệ đọc được? 1.828/3.045 mới là danh mục toàn tập, không đủ trả lời cho từng sinh viên.
- Khi tiến độ và CTĐT công khai khác ID/phiên bản, hoặc học phần tương đương, làm sao ghép và giải thích đúng? Cần so thêm ví dụ đã được phép dùng.
- MyBK có API quan hệ khác hay cung cấp chính sách chính thức về tần suất/ủy quyền không? Thử nghiệm hiện tại chưa xác nhận.
- Các điều kiện tối thiểu để giải, mức cảnh báo, việc lưu nhiều phương án, hình thức đăng nhập và chế độ khi myBK không sẵn sàng vẫn cần bàn.

## 7. Các quyết định chưa được đưa ra

Chưa chốt A/B/C; chưa chốt giữ hay xóa bản CTĐT local; chưa quyết định sản phẩm có hoạt động khi myBK không truy cập được; chưa chốt thời gian lưu dữ liệu hay chi tiết bảo mật/triển khai; chưa coi solver cũ hay database nháp là production. Những gì đã thử là bằng chứng để chọn, không phải cam kết thiết kế cuối.
