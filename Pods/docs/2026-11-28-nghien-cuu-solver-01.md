# Nghiên cứu solver Pods 01: mô hình và bước kiểm chứng

Ngày 28/11/2026. Đây là bản làm việc để hiểu, kiểm tra và tiếp tục thiết kế solver cho Pods; **không phải bằng chứng đúng quy định trường hoặc kết quả nghiên cứu so sánh đã hoàn thành**.

## 1. Mục tiêu

Xây dựng và đánh giá mô hình lập lộ trình nhiều kỳ cho một sinh viên: dựa trên CTĐT, tiến độ và các giả định, tạo phương án học có thể kiểm tra, điều chỉnh và giải lại. Nghiên cứu riêng hai câu hỏi:

1. Mô hình và dữ liệu hiện tại có diễn đạt đúng các tình huống học vụ đã chốt đến đâu?
2. Với cùng bài toán, cùng dữ liệu và tiêu chí, các cách giải khác nhau đáp ứng tính hợp lệ, chất lượng và thời gian ra sao?

Không khẳng định CP-SAT tốt hơn GA, LLM hay Clingo khi chưa có thí nghiệm tương ứng. Dùng CP-SAT trong OR-Tools là sử dụng bộ giải có sẵn; phần Pods xây là dữ liệu, mô hình, mục tiêu, what-if, kiểm tra và trải nghiệm.

## 2. Các lớp cần phân biệt

`myBK + CTĐT` → chuẩn hóa & đối chiếu → giả định/kịch bản → tạo bài toán → CP-SAT → kiểm tra độc lập → phương án thử. Các nguồn còn thiếu/không thống nhất không được tự biến thành bằng chứng môn không có điều kiện. Kết quả chỉ nói về mô hình và dữ liệu đã cung cấp; không xác nhận tốt nghiệp hay môn chắc chắn mở.

Trong code: `solver_input.py`, `problem_builder.py`, `session_planning.py`, `experimental_planning.py`, `allocation_solver.py`, `allocation_validator.py`, `allocation_pipeline.py`. Bản ghi này ưu tiên code hiện hành; các tài liệu cũ có thể mô tả một giai đoạn khác.

## 3. Ký hiệu cho mô hình phân bổ thử hiện tại

- C: tập môn ứng viên chưa được tính hoàn thành; T: tập kỳ **được bật**, theo thứ tự từ 0; G: các khối dạng danh sách còn thiếu.
- cᵢ: tín chỉ nguyên của môn i; Uₜ: giới hạn tải kỳ t; Rg và Ng: tín chỉ và số môn còn thiếu của khối g do bên chuẩn bị đầu vào cung cấp; F: tín chỉ tự chọn tự do còn thiếu.
- xᵢₜ ∈ {0,1}: xếp môn i vào kỳ t; yᵢ ∈ {0,1}: môn i được chọn; aᵢg ∈ {0,1}: phân bổ môn i vào khối g nếu môn thuộc danh sách khối; fₜ ∈ Z≥0: tín chỉ tự do dự kiến ở kỳ t; pᵢ: vị trí kỳ của i; L: chỉ số kỳ cuối có công việc được xếp.
- D: các môn được xem là đã hoàn thành trong đầu vào thí nghiệm. Tập này có thể chứa kết quả myBK hoặc giả định đạt, hai loại bằng chứng phải được giữ phân biệt ở tầng trên.

### 3.1 Ràng buộc đang có trong bộ phân bổ

1. **Chọn/xếp:** ∑ₜ xᵢₜ = yᵢ; môn bắt buộc có yᵢ = 1. Môn không bắt buộc có thể không được chọn.
2. **Vị trí:** pᵢ = ∑ₜ t·xᵢₜ. Vì kỳ bắt đầu từ 0, pᵢ = 0 có thể là môn ở kỳ đầu hoặc chưa được chọn; chỉ dùng so sánh vị trí khi đã kiểm tra điều kiện chọn.
3. **Quan hệ:** nếu A là tiên quyết B và A chưa thuộc D, yB ≤ yA và khi yB = 1 thì pA < pB. Song hành: yB ≤ yA và pA ≤ pB khi yB = 1. Môn tương lai được giả định đạt. `prior` là loại thử riêng, mặc định bị chặn ở đường web; không tự xem là tiên quyết đã được xác minh.
4. **Phân bổ khối:** ∑g aᵢg ≤ yᵢ; ∑ᵢ cᵢaᵢg ≥ Rg và ∑ᵢ aᵢg ≥ Ng. Đây là chính sách thử không cộng một môn cho hai khối, chưa chứng minh áp dụng cho mọi quy tắc trường.
5. **Tự chọn tự do:** ∑ₜ fₜ = F; đây là tín chỉ nguyên đại diện, không tự chọn môn. ∑ᵢ cᵢxᵢₜ + fₜ ≤ Uₜ. Chưa chứng minh luôn tồn tại môn thật để lấp đúng mỗi phần fₜ.
6. **Dời và đóng môn:** khi đã đưa yêu cầu ghim hợp lệ vào bộ phân bổ thì xᵢₜ = 1; môn được xác nhận đóng ở kỳ t có xᵢₜ = 0. Các điều này có ở lõi thử, chưa có đủ luồng chỉnh trực tiếp trên web.

Code nội bộ quy đổi về đơn vị 1/1000 tín chỉ nhưng `whole_credits.py` chỉ chấp nhận số tín chỉ nguyên; không hiểu đây là sản phẩm cho phép 0,001 TC. Tự do đại diện theo tín chỉ nguyên, không phải một môn giả.

## 4. Hàm mục tiêu của đường web hiện tại

`session_planning.py` đặt ưu tiên mềm 15–18 TC cho các kỳ chính được bật, dùng `balance_before_finish=True` và không truyền kỳ mục tiêu. Trong nhánh đó, thứ tự ưu tiên của `allocation_solver.py` là:

1. Giảm số môn được chọn.
2. Giảm tổng độ lệch khỏi các mức tín chỉ ưu tiên.
3. Giảm chỉ số kỳ cuối có công việc.
4. Giảm chi phí lịch sử mở môn nếu bên gọi cung cấp; web hiện chưa tự truyền điểm ưu tiên lịch sử thật.

Trọng số được tính từ cận trên để thứ tự trên chi phối. Đây là **hành vi hiện tại**, không phải mặc định học vụ hoặc sở thích đã được tất cả sinh viên xác nhận. Nhánh solver khác có thứ tự khác khi không bật `balance_before_finish` hoặc có kỳ mục tiêu. Bộ giải giới hạn 5 giây; trạng thái `optimal`, `feasible`, `infeasible`, `unknown`, `model_invalid` có ý nghĩa khác nhau.

### Thí nghiệm nhỏ đã chạy: ưu tiên trên kỳ rỗng

Dữ liệu giả: 6 môn bắt buộc, mỗi môn 3 TC, không quan hệ; 2 kỳ bật, mỗi kỳ có giới hạn 30 TC và ưu tiên mềm 15–18 TC; `balance_before_finish=True`. Kết quả thực tế: **optimal, kỳ 1 = 15 TC và kỳ 2 = 3 TC**; validator nhận hợp lệ. Một phương án 18 TC ở kỳ 1 và kỳ 2 trống cũng thỏa ràng buộc cứng. Mô hình tính thiếu 15 TC cho kỳ rỗng; tổng độ lệch của 15+3 là 12, còn 18+0 là 15, nên 15+3 được ưu tiên trước khi xét hoàn thành sớm. Đây là hệ quả của mục tiêu hiện tại, không chứng minh solver sai hay quyết định nào là sở thích cuối của người dùng. Cần quyết định riêng: kỳ sau khi đã hoàn thành có nên bị phạt thiếu tín chỉ không; sau đó kiểm tra các ca ít môn, kỳ cuối, kỳ trống giữa chừng và hè.

## 5. Giới hạn có ảnh hưởng đến kết luận

- Quan hệ và nhóm cần xác minh theo đúng phiên bản CTĐT; nguồn thiếu quan hệ không có nghĩa không có tiên quyết. Các cách nhận diện quy tắc khối mới là ứng viên, có bằng chứng tiến độ từ một sinh viên.
- Lịch có thể chứa hoạt động không phải môn đăng ký; trạng thái đạt từ myBK và giả định tương lai không giống nhau. Học lại/cải thiện, môn tương đương, miễn/chuyển, chứng chỉ và điều kiện tốt nghiệp chưa được mô hình hóa đầy đủ.
- Chuyển môn đang học sang tự chọn tự do mới hỗ trợ phạm vi hẹp, phải dự kiến đạt và đủ dữ liệu; chưa phải công nhận chính thức. Chưa có đầy đủ chỉnh vị trí, so sánh phương án, lưu hay giải thích xung đột trên web.
- Validator viết riêng kiểm tra các ràng buộc trong dữ liệu đầu vào của bài phân bổ, nhưng còn dùng chung một số hàm chuẩn hóa và cùng giả định nghiệp vụ; không chứng minh dữ liệu nguồn, tối ưu toàn cục, hoặc một kế hoạch đủ tốt nghiệp. `unknown` không chứng minh vô nghiệm.
- Bản `prior` và ghim của BK_uni khác Pods: BK_uni bỏ `prior` trong CP-SAT và có ghim tuyệt đối; Pods hiện chặn `prior` chưa bật ở đường web, còn ghim của lõi thử là điều kiện cứng. Không diễn giải hai bộ như một.

## 6. Đề xuất kiểm chứng từng bước

**A. Bộ ca nhỏ tự tính tay:** mỗi ca có đầu vào, phương án hợp lệ/không hợp lệ, kỳ vọng và bằng chứng. Tối thiểu: tiên quyết trước; song hành cùng kỳ; kỳ chưa bật; môn đang học đạt/rớt; học cải thiện từng đạt; khối giao nhau không cộng trùng; chuyển sang tự do và phần dư; ưu tiên 15–18 với kỳ cuối/rỗng; ghim xung đột; thiếu dữ liệu/loại quan hệ. Có cả ca vô nghiệm và ca nhiều đáp án đúng. Phân biệt test mô hình với xác minh quy tắc trường.

**B. Đối chiếu nguồn:** chọn KHMT 2023 làm ca khởi đầu, đối chiếu mẫu tiến độ, CTĐT và từng quan hệ với nguồn/căn cứ, ghi những gì biết và chưa biết; sau đó chọn chương trình có cấu trúc khác. Dữ liệu một sinh viên không đại diện cho các ngành khác. Không ghi mật khẩu, token, điểm hoặc danh sách môn cá nhân vào báo cáo.

**C. So sánh phương pháp:** bắt đầu với một baseline đơn giản cùng ràng buộc và validator; sau đó mới xem xét GA, Clingo hoặc LLM. Trước so sánh phải thống nhất semantics, dữ liệu, kỳ, ngoại lệ, objective, thời gian, phần cứng và cách tính kết quả; CP-SAT Pods và Clingo BK_uni hiện chưa tương đương nên chưa so trực tiếp để kết luận. GA/LLM nếu đưa vào cần thiết kế rõ sinh nghiệm, kiểm tra và cách xử lý vi phạm; không giả định một phương pháp sẽ thắng.

**D. Chỉ số:** trạng thái và tỷ lệ có nghiệm được kiểm tra; số/loại vi phạm độc lập; thời gian đến nghiệm đầu và thời gian tổng; kỳ cuối của phần được mô hình hóa; tín chỉ vượt mức/độ lệch; số thay đổi sau what-if; tỷ lệ giải thích đúng/đủ khi có bộ chuẩn; số ca timeout và vô nghiệm. Không tính timeout là vô nghiệm. Kết quả tối ưu/UNSAT phải nêu phạm vi mô hình; với GA hoặc LLM dùng nhiều seed/lần chạy và báo phân phối khi phù hợp.

## 7. Nguồn đọc đầu tiên

- [The CP-SAT-LP Solver, Perron, Didier & Gay (CP 2023)](https://drops.dagstuhl.de/entities/document/10.4230/LIPIcs.CP.2023.3): mô tả CP-SAT-LP và các thành phần solver.
- [OR-Tools CP-SAT](https://developers.google.com/optimization/cp/cp_solver/): mô hình số nguyên và trạng thái kết quả.
- [A mathematical modeling approach to university course planning](https://www.sciencedirect.com/science/article/pii/S0360835221007592/pdf): bài toán lập kế hoạch môn cho sinh viên; phân biệt với xếp thời khóa biểu phòng/giảng viên.
- [Hao et al., NAACL 2025](https://aclanthology.org/2025.naacl-long.176/): nghiên cứu kết hợp LLM với công cụ hình thức trong lập kế hoạch; kết quả thuộc benchmark bài báo, không chuyển thành kết luận về Pods.
