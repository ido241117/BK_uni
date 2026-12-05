# Lộ trình hiểu, chạy và bảo vệ solver

Ngày 29/11/2026. Mục tiêu là giúp người thực hiện có thể trình bày đầu cuối **vì sao làm, mô hình là gì, code chạy thế nào, đã kiểm chứng gì, hạn chế và đóng góp là gì**. Pods là sản phẩm hướng tới; nghiên cứu không đồng nghĩa đã hoàn thành sản phẩm hay chứng minh thuật toán mới.

## 1. Bài toán và ranh giới đóng góp

Sinh viên cần lập, chỉnh và so sánh kế hoạch học nhiều kỳ dựa vào tiến độ, CTĐT và điều kiện cá nhân; các thay đổi đậu/rớt, học hè, môn không mở hoặc chọn khối làm các kỳ sau thay đổi. Kết quả là hỗ trợ quyết định theo dữ liệu và giả định, không phải xác nhận của trường.

Nói rõ bốn loại đóng góp, chỉ khẳng định cái đã làm và có bằng chứng:

1. **Dữ liệu:** thu thập/đối chiếu nguồn, chuẩn hóa và giữ trạng thái không chắc chắn, không nhận công bố tính đầy đủ khi chưa kiểm chứng.
2. **Mô hình:** chọn biến, ràng buộc, hàm mục tiêu, cách phân bổ và kịch bản; dùng solver có sẵn. Chưa tuyên bố phát minh CP-SAT.
3. **Hệ thống:** nối dữ liệu, solver, validator và trải nghiệm tương tác; phân biệt đã nối thử với tính năng hoàn thiện.
4. **Đánh giá:** thiết kế và chạy ca kiểm chứng/so sánh, ghi kết quả thật; không trình bày đề xuất thí nghiệm như kết quả đã đạt.

## 2. Hiện trạng để không nhầm

- `research-pipeline` commit quan sát `11eed81`: có CP-SAT `pipeline/planner/solvers/cpsat.py`, ASP/Clingo `pipeline/planner/solvers/asp/`, pipeline sinh dữ liệu và đánh giá `pipeline/synthetic/`, `pipeline/evaluation/`. Các nhánh/commit và README có thể thay đổi: kiểm tra code/commit khi tái lập.
- Pods: `Pods/backend/pods/allocation_solver.py` là mô hình CP-SAT riêng; `allocation_validator.py` kiểm tra lại một số điều kiện đầu ra. `session_planning.py` nối phiên web và bài toán thử. Dữ liệu nhóm/quan hệ còn cần xác minh; chưa khẳng định đủ điều kiện tốt nghiệp.
- Research CP-SAT, ASP adapter và Pods CP-SAT có policy/mục tiêu/biểu diễn khác nhau; ví dụ `prior`, ghim, học hè, thực tập, tự chọn tự do. Không đánh đồng kết quả hoặc benchmark trực tiếp khi chưa thống nhất.
- Đường web Pods hiện có ví dụ chuyển một số môn đang học sang tự do, chưa hoàn chỉnh lưu/so sánh bản nháp, kéo thả, GPA what-if và production. Thí nghiệm nhỏ 18 tín chạy ra 15+3, lý do và giới hạn ghi tại `2026-11-28-nghien-cuu-solver-01.md`.
- Mô phỏng/pilot của nhánh research có ích làm hạ tầng nghiên cứu nhưng dựa trên giả định; chưa chứng minh hành vi sinh viên thật hoặc công bố rằng solver tốt hơn.

## 3. Lộ trình cùng học và làm

### A. Hiểu bài toán và dữ liệu
**Cần tự nói được:** đầu vào/đầu ra, sinh viên muốn quyết định gì, dữ liệu myBK/CTĐT đóng vai gì, giả định và điểm chưa biết, vì sao có what-if.
**Việc làm:** vẽ một luồng từ nguồn → mô hình → solver → validator → kết quả, dùng một ca giả không chứa dữ liệu cá nhân. Đối chiếu nguồn thật chỉ khi có căn cứ; mẫu một sinh viên không đại diện mọi ngành.
**Đầu ra:** bảng nguồn–trường–ý nghĩa–cách kiểm chứng và một ví dụ xuyên suốt.

### B. Formulation: toán ↔ code ↔ ví dụ
**Cần tự giải thích:** tập/chỉ số/tham số; xᵢₜ chọn kỳ, yᵢ chọn môn, aᵢg phân bổ, fₜ tín chỉ tự do; ràng buộc chọn, tiên quyết/song hành, khối, tải, kỳ bật và ghim. Giải thích sự khác biệt trạng thái đã đạt và dự kiến đạt; những điều chưa mô hình hóa.
**Việc làm:** cho từng công thức trỏ đến đoạn code cụ thể, đơn vị tín chỉ, điều kiện kích hoạt, ví dụ hợp lệ/không hợp lệ. Rà cả biểu diễn riêng của Pods và research, không giả làm một model duy nhất. Giải bằng tay một ca nhỏ trước khi chạy.
**Đầu ra:** tài liệu formulation kèm bảng ánh xạ code và bộ ca có đáp án; bản nháp đầu nằm ở `2026-11-28-nghien-cuu-solver-01.md`.

### C. Hiểu planner và thuật toán
**Cần phân biệt:** planner/adapter chuẩn bị bài toán; model định nghĩa bài toán; CP-SAT hoặc Clingo tìm nghiệm; validator kiểm tra lại. CP-SAT dùng OR-Tools, không phải thuật toán lõi tự phát minh. Hiểu propagation, tìm kiếm, conflict learning/LCG, cận và trạng thái ở mức minh họa; không hứa chúng chạy theo một trace cố định. ASP: facts, rules, grounding, solving, mục tiêu theo mức; không nhầm ASP với CP-SAT.
**Việc làm:** lần dấu từ input qua model đến result và validator; bật quan sát phù hợp trên dữ liệu giả; đối chiếu trạng thái gốc và trạng thái web trả.
**Đầu ra:** sơ đồ dòng chạy, bảng thuật ngữ và phần giải thích được bằng lời.

### D. Chạy lại và what-if
**Việc làm:** tạo bộ ca giả nhỏ có thể chạy bằng một lệnh, kỳ vọng rõ, ghi phiên bản môi trường và lệnh. Thử gốc, thay một điều kiện tiên quyết, thay đậu/rớt, thay giới hạn tín chỉ, bật hè, đổi khối, ghim mâu thuẫn. Lưu đầu vào/đầu ra giả, trạng thái, objective và cách kiểm tra; không ghi dữ liệu cá nhân. Tách thời gian dựng mô hình/giải/tổng khi công cụ đo được; không mặc định time limit đồng nghĩa vô nghiệm.
**Đầu ra:** demo tái lập cho thầy và bảng input → thay đổi → kết quả → lý do/giới hạn.

### E. Lập kế hoạch so sánh
**Đối tượng ban đầu:** baseline đơn giản và CP-SAT; xem Clingo, GA, LLM như các nhánh bổ sung có điều kiện, không hứa có sẵn triển khai hoặc kết quả. So với LLM cần xác định rõ prompt, model/phiên bản, dữ liệu, số lượt, tool/validator và chi phí; so GA cần xác định mã hóa, xử lý ràng buộc, seed và số lần chạy.
**Công bằng:** cùng snapshot đầu vào, giả định, luật cứng, mục tiêu và validator; công khai điều khác nhau, phần cứng, thời gian, số luồng và stopping rule. Nếu chưa đồng nhất, chỉ báo sai khác mô hình, không xếp hạng solver.
**Chỉ số đề xuất:** tỷ lệ nghiệm hợp lệ, thời gian đến nghiệm đầu/tổng, trạng thái và tỷ lệ chứng minh tối ưu/vô nghiệm, giá trị mục tiêu hoặc optimality gap khi có cận hợp lệ, độ thay đổi sau what-if, mức tín chỉ lệch, độ phủ dữ liệu. Nhiều lần chạy cho phương pháp ngẫu nhiên và báo phân phối; không tính timeout là vô nghiệm. Kiểm thử độ đúng học vụ riêng khỏi đối chiếu nghiệm theo cùng mô hình.
**Đầu ra:** protocol và sau khi chạy mới có bảng kết quả kèm giới hạn.

### F. Báo cáo và tập bảo vệ
**Đề xuất cấu trúc:** vấn đề/động lực → công trình liên quan → dữ liệu và giới hạn → formulation → kiến trúc/planner/solver → thực nghiệm → kết quả → hạn chế → đóng góp và hướng phát triển.
**Cần có:** mỗi claim gắn với code, nguồn chính thức, ca kiểm hoặc kết quả thực; chỉ nói "tối ưu" theo mô hình khi có chứng minh, không nói chắc tốt nghiệp. Phân biệt đóng góp của nhóm với CP-SAT, Clingo và nguồn dữ liệu bên ngoài; nếu chưa đo thì không khẳng định hơn GA/LLM.
**Đầu ra:** dàn ý report, bảng claim–bằng chứng–giới hạn, slide và bộ câu hỏi hội đồng, cùng demo chạy lại.

## 4. Thứ tự khởi động

1. Chọn một ví dụ môn giả nhỏ, tự tính tay; mô tả các giả định rõ.
2. Ánh xạ ví dụ đó đến code Pods CP-SAT và chạy; thay input từng bước, so với kết quả tính tay và validator.
3. Sau đó đối chiếu formulation của research CP-SAT và ASP, lập bảng sai khác trước khi đưa vào thí nghiệm so sánh.

Đây là một kế hoạch làm việc có thể điều chỉnh với người thực hiện và thầy, không phải tuyên bố phần nghiên cứu/đánh giá đã hoàn thành.
