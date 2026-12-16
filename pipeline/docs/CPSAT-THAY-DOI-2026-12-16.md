# CP-SAT: bốn sửa đổi ngày 16/12/2026

Mục đích: `planner/solvers/cpsat.py` theo đúng luật của report "Modeling Academic Planning", để dùng
được trong phần đánh giá. **Cách gọi, đầu vào, đầu ra không đổi**; không cần cài thêm gì.
Thứ tự mục tiêu cũng không đổi.

## Đã sửa gì

Mỗi sửa đổi là một commit riêng.

| # | Trước đây | Bây giờ | Ở đâu |
|---|---|---|---|
| 1 | Lần "giả định rớt" (`assumed_fail`) không theo luật nào, chỉ tính tải | Theo mọi luật như một lần học thật: tiên quyết, song hành, mở môn, kỳ hè, cấp độ, mốc tín chỉ, kỳ nghỉ / khóa, hạn. Trái luật thì `UNSAT` | `_MoHinh.attempts()` |
| 2 | Môn đã đạt xin học cải thiện bỏ qua song hành và mốc tín chỉ | Theo cả hai | `_quy_dinh_quan_he`, `_quy_dinh_moc_tin_chi` |
| 3 | Phần dư của mọi khối tính vào tự chọn tự do; bộ giải có thể thêm môn tự chọn thừa | Khối ghi `"surplus_transferable": false` thì phần dư không sang tự do. Môn bộ giải tự thêm chỉ vừa đủ phần còn thiếu | `_khong_xep_mon_thua`, `normalize.py` |
| 4 | Quan hệ học trước (`prior`) bị bỏ qua | Tính như tiên quyết | `_quy_dinh_quan_he` |

## Cần để ý

- **Sửa đổi 4 thay quyết định 18/11 (bỏ H6).** Chỉ áp cho CP-SAT; engine ASP và `evaluation/validate.py`
  vẫn không xét `prior`. Nếu muốn giữ quyết định cũ, `git revert` đúng commit
  "CP-SAT: quan hệ học trước (prior) tính như tiên quyết"; ba sửa đổi kia không phụ thuộc vào nó.
- **`surplus_transferable` là trường tùy chọn.** Không ghi thì phần dư được chuyển như cũ. Dữ liệu Pods hiện
  không có trường này (`core_input.py` chỉ chép một số trường của khối), nên trên web các khối A, B, D của KHMT
  vẫn chuyển phần dư. Muốn chặn thì phải thêm trường này vào dữ liệu và vào `core_input.py`.
- **Có thể gặp `UNSAT` nhiều hơn** khi sinh viên giả định rớt một môn chưa học được, hoặc đặt số TC tối thiểu
  của kỳ cao hơn phần còn phải học. Số TC muốn (`semester_targets`) không còn kéo thêm môn thừa. Môn sinh viên
  ghim, xin học lại hoặc muốn học vẫn được dư.

## Chạy thử

Từ thư mục `pipeline/`:

```
python -m pytest planner/tests/test_luat_report.py -q        # 12 test, đáp án xếp tay cho bốn sửa đổi
python -m evaluation.run_scenarios --solver cpsat            # các kịch bản mẫu
python -m planner.cli --solver cpsat < input.json            # như web gọi
```

## Đã kiểm

- Test của nhánh: `planner/tests evaluation/tests stepwise` 193 qua, 1 lỗi. Lỗi đó là
  `test_solve_asp.py::test_khmt_real_size_is_optimal_and_valid`, đo thời gian của engine ASP (30,2 giây, mức
  30 giây) và đã lỗi sẵn trên máy này trước khi sửa. Test Pods backend: 278 qua.
- Bộ `evaluation/constraint_cases` hiện tại của nhánh `research-pipeline` (mới hơn bộ 160 dòng trước đây):
  171/191 trước, 183/191 sau.
- 41 đề KHMT có nghiệm, lấy mẫu từ bộ benchmark của `research-pipeline`, 25 giây mỗi đề, mục tiêu S11, S1, S2,
  kiểm bằng validator của nhánh đó: trước 39 lộ trình, 21 trái luật; sau 40 lộ trình, 0 trái luật. 20 đề vô
  nghiệm: trước nhận ra 19, sau nhận ra 20. Sinh viên trong các đề này là sinh viên mô phỏng.

## Còn lệch report (chưa sửa)

Danh sách trong code: `LECH_REPORT` ở `cpsat.py`.

- **Tự chọn tự do đếm theo ô 3 TC:** còn thiếu 1 TC vẫn xếp cả ô. Report đếm theo TC còn thiếu.
- **Phần dư chỉ sang khối tự do:** chưa có `surplus_to` (chuyển sang khối khác) và lựa chọn "không tính"; môn
  không tính vào khối nào vẫn cộng TC tích lũy.
- **Số TC muốn** có thể nâng trần sinh viên tự đặt thêm 2 TC (quyết định Pods 23/11).
- **Thứ tự mục tiêu:** vượt mức trường (`SM`) đứng đầu, thiếu 11 TC (`S11`) đứng sau `S2`; report gộp cả hai vào
  `S11` ở đầu. Phần đánh giá tự đặt thứ tự từ bên ngoài nên không cần sửa.

Bảy trong tám dòng còn trượt thuộc hai mục đầu. Dòng còn lại (`17-unrequested-surplus-rejected`) do cách kiểm:
bộ kiểm ghim cả lộ trình cho sẵn, mà bộ giải coi môn ghim là môn sinh viên xin.

Ngoài bộ giải: `evaluation/validate.py` báo nhầm "không nằm ở kỳ đã khóa" khi sinh viên ghim một môn đúng vào
kỳ giả định rớt môn đó. Lỗi này có từ trước, chưa sửa.
