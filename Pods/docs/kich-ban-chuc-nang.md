# Kịch bản từng nút bấm của Pods (08/12/2026)

Mỗi dòng: nút → luồng (giao diện → API → lõi/DB) → test phủ → nhận xét.
Test: `U` = unit test `Pods/backend/tests/`, `E[n]` = bước n của `Pods/tools/thu-luong-dau-cuoi.py` (Playwright, kho RAM, Google giả, dữ liệu bịa).
Lượt chạy 08/12 (tối): 284 unit test qua, E2E 31/31 bước qua.

## 1. Đăng nhập, đưa tiến độ lên

| Nút | Luồng | Test | Nhận xét |
|---|---|---|---|
| Đăng nhập Google | `account.js` → `POST /api/auth/google` (kiểm aud/iss/hạn) → cookie ký | U `test_account`, E1 | Ổn |
| Dán từ myBK → Nhập | `POST /api/import` → bộ đọc mybk → view + context, lưu theo tài khoản (không lưu điểm vào `progress`) | U `test_paste_then_plan`, E2–E3 | Ổn |
| myBK SSO | `POST /api/connect`; tắt được bằng biến môi trường | U `SsoMappingTest` (chỉ ánh xạ) | **Chưa thử SSO thật từ Render** |
| Ô tải PDF | `#pdf` trong `index.html` đang ẩn | — | **Code chết**: hoặc bật lại, hoặc xóa |
| Chọn CTĐT (khi không nhận ra ngành) | `GET /api/curricula`, `PUT /api/curriculum` | U `test_unknown_program_lets_student_choose` | Ổn |
| Đăng xuất / Xóa dữ liệu | `POST /api/auth/logout` / `DELETE /api/me` (xóa tài khoản, tiến độ, view, phương án, cài đặt) | U `test_delete_me_removes_everything`, E31 | Ổn |

## 2. Tổng quan

| Nút | Luồng | Test | Nhận xét |
|---|---|---|---|
| Hiệu chỉnh → chip Đạt/Đang học/Chưa học → Lưu | `PUT /api/course-statuses` → `refresh_view` tính lại TC từ số gốc myBK (`view.base`) | U `test_adjust_mode_recomputes_credits_and_reverts`, E4–E5 | Ổn. Dùng chung danh sách với popup Môn đang học |
| Bấm tên môn | `course-detail.js` → `GET /api/course-detail/{mã}` (quan hệ, kỳ đã mở, đề cương) | U `test_course_detail_from_store`, E6 | Ổn |
| Ô tìm (gõ không dấu được) | `GET /api/course-search` → `#catalog-hits` cả danh mục trường | U `test_course_search_whole_catalog`, E7 | Ổn |
| ~~Nút "Lịch sử" của môn~~ | Đã bỏ 08/12 (trùng "Các kỳ đã mở" trong Chi tiết môn). API `/api/course-history` còn ở backend, không ai gọi | — | Xong |
| Ô tìm trong Bảng điểm | lọc tại chỗ | E8 (chỉ chụp) | Chưa có test lọc |

## 3. Lộ trình

| Nút | Luồng | Test | Nhận xét |
|---|---|---|---|
| Môn đang học · n | popup: "+ Thêm" môn, Đậu/Rớt trên từng dòng, ✕ bỏ; "Lưu và giải lại" → `PUT /api/core-student` rồi `POST /api/core-plan` (giữ Đậu/Rớt) | U `test_in_progress_popup_and_adjust_share_one_list`, E10–E11 | Ổn |
| Bấm chấm môn → bảng thao tác | hàng sáng = chuyển được, hàng mờ kèm lý do | E12–E13 | Ổn |
| Kéo thả chấm sang hàng khác | dragstart/drop (sự kiện HTML5 thật của trang) → `pinTo` như "Chuyển vào đây" | E22 | Ổn. Chưa thử bằng chuột thật trên điện thoại |
| Ghim / bỏ ghim | `scenario.locked` | E14 | Ổn |
| Không mở kỳ này | `scenario.not_offered` (chip trên hàng) | E14 | Ổn |
| Thử nếu rớt kỳ này | `scenario.assumed_fail` | E14 | Đổi tên 08/12 (trước là "Giả định rớt", dễ lẫn với Rớt ở popup Môn đang học). Rớt = môn đang học kỳ này; Thử rớt = môn của kỳ tương lai |
| Đổi môn khác cùng khối | chỉ có ở môn đã chọn cho khối tự chọn (môn bắt buộc không có) → mở hộp chọn môn của khối | E23 | Ổn. Lúc viết test lòi lỗi: chọn môn trùng mã với ô lõi tạm xếp cùng kỳ thì không hiện; đã sửa |
| Cài kỳ: học hè / nghỉ | `summer_opt_in`, `skip_semesters` | E15 | Ổn |
| Cài kỳ: TC muốn cho riêng kỳ này | `semester_targets`; dòng kỳ ghi "/ muốn n TC" | E15, E18 | Đổi nhãn 08/12 để khác "Trần TC cho mọi kỳ chính" (Mục tiêu) |
| Cài kỳ: Khóa kỳ | chụp nguyên kỳ lúc bấm (mọi môn **và ô Tự chọn**, ghim hay chưa) → `locked` + `frozen_semesters`; lõi không thêm môn khác. Nếu sau đó số ô Tự chọn tự do giảm, `core.solve` bỏ ghim ô không còn rồi giải lại | U `test_frozen_semester_keeps_free_slots_when_slot_count_shrinks`, E18 | Sửa 08/12: trước đó chặn khóa khi còn ô FREE_ |
| Ô Tự chọn → chọn môn | `free_choices`; thẻ nháp trừ ngay vào ô ("còn 9/9 → 4/9"), đúng ô đã bấm biến mất | E20 | Ổn |
| Thay đổi chưa giải | liệt kê từng thay đổi, bỏ từng mục / "Bỏ hết" | E16, E21 | Ổn |
| Giải lại | `POST /api/core-plan` → `planner.cli.run` (CP-SAT) | U `CorePlanApiTest`, E17 | Xem rủi ro bên dưới |
| Mục tiêu & ưu tiên | thứ tự mục mềm (↑), hạn tốt nghiệp, trần TC, môn muốn học | E24–E25 (đổi thứ tự + hạn, kiểm lõi nhận) | Trần TC và môn muốn học chưa có bước riêng |
| Lưu / mở lại / xóa phương án | `POST/GET/DELETE /api/plans` (tối đa MAX_PLANS bản, khóa dòng khi thêm); mở lại = nạp kịch bản rồi tự giải | U `test_plans_are_per_user_and_deletable`, `test_store_postgres`, E26–E27 | Ổn |
| So sánh | đang xem vs Kế hoạch giảng dạy hoặc phương án đã lưu | E28 | Ổn |
| Chi tiết kết quả | yêu cầu cứng của sinh viên + mức đạt mềm | E29 | Ổn |
| Tải lại trang | `GET/PUT /api/planner-settings` giữ kịch bản theo tài khoản | U `test_planner_settings_per_account`, E30 | Ổn |

## 4. Rủi ro thấy khi chạy E2E 08/12

- Cùng một chuỗi thao tác, có lượt lõi chạy hết thời gian (21 giây) và trả lộ trình kém: kỳ tới 0 TC, ra trường muộn hơn. Lượt khác ra lộ trình bình thường trong 1–2 giây. Đây là hành vi của lõi khi chạm giới hạn thời gian, chưa sửa (ngoài phạm vi theo CLAUDE.md: lỗi lõi chỉ ghi lại).
- Thẻ "Tự chọn tự do" hiện "còn 9/9 TC chưa chọn môn" trên **mỗi** ô, kể cả khi khối đã được xếp đủ ô: số là của cả khối, không phải của ô. Có thể gây hiểu lầm.

## 5. Để mai người dùng tự thử (AI không làm được)

- **SSO myBK thật** trên Render (cần tài khoản thật, AI không giữ mật khẩu).
- Kéo thả bằng chuột thật và trên điện thoại (E2E chỉ bắn sự kiện drag).
- Trần TC mọi kỳ chính, môn muốn học: đổi rồi Giải lại, xem lộ trình có theo không.
- Ô tải PDF đang ẩn: quyết bật lại hay xóa.

## 6. Sinh viên năm 1 (thấy 08/12 khi thử bằng `tools/tao-ban-dan-thu.py`)

- Năm 1 (chưa đạt môn nào hoặc mới xong 1 kỳ): lõi trả **TIMEOUT** với giới hạn 20 s (`TIME_LIMIT`, `core.py`), cả CTĐT KHMT 2024 lẫn 2026. Nâng lên 60 s thì OPTIMAL nhưng mất ~58 s. Năm 2, năm 3: OPTIMAL bình thường.
- Nguyên nhân: còn gần hết môn → bài toán lớn. Lỗi lõi, chưa sửa (CLAUDE.md: chỉ ghi lại). Hướng có thể: hết giờ thì thử lại với giới hạn dài hơn, hoặc cho lõi trả lời giải tốt nhất đang có.

## 7. Kịch bản lõi của trang Lộ trình (`tools/kich-ban-lo-trinh.py`, 08/12)

Dữ liệu JSON bịa, chạy qua đúng hàm của `POST /api/core-plan`. Lượt 08/12: 5/6 đạt.

| Mã | Nút bấm | Mong đợi | Kết quả |
|---|---|---|---|
| K1 | Môn đang học → Rớt môn tự chọn tự do (IM3047) + môn nhóm C đang dư → Lưu và giải lại | thiếu 3 TC Tự chọn tự do → lõi xếp thêm 1 ô | **SAI**: lõi không xếp (lỗi lõi bên dưới) |
| K2 | Môn đang học → Rớt môn bắt buộc → Lưu và giải lại | học lại kỳ sau, môn cần nó dời theo | Đạt |
| K3 | Chấm môn bắt buộc → Kỳ này không mở → Giải lại | môn dời sang kỳ khác | Đạt |
| K4 | Môn tự chọn → Kỳ này không mở → Giải lại | khối vẫn đủ TC (môn khác hoặc kỳ khác) | Đạt (lõi dời kỳ) |
| K5 | Cài kỳ: Khóa + học hè 6 TC; Mục tiêu: hạn tốt nghiệp → Giải lại | kỳ khóa giữ nguyên, hè có môn, kịp hạn | Đạt |
| K6 | Chấm môn tương lai → Thử nếu rớt kỳ này → Giải lại | xếp học lại ở kỳ sau | Đạt |

**Lỗi lõi K1 (chưa sửa, theo CLAUDE.md chỉ ghi lại):** `normalize.py` bước 3 đã trừ TC học vượt nhóm tự chọn (môn đã đạt) khi tính số ô `FREE_`; `cpsat.py` H13 (`share = sum(excess_vars)`) cộng phần vượt đó **lần nữa** → ô `FREE_` còn lại bị coi là đủ. Gặp thật trên tài khoản thử 08/12: rớt IM3047 + CO3017 nhưng lộ trình không thêm ô Tự chọn tự do. Sửa gợi ý: normalize ghi lại phần vượt đã dùng, H13 trừ phần đó khỏi `share`.

## 8. Sửa 08/12 tối theo góp ý dùng thử

- Lõi xếp "một nùi Tự chọn tự do" dù khối đủ: không phải do khối, mà do **luật cứng kỳ chính (trừ kỳ cuối) ≥ 11 TC** (QĐ 285 Điều 15.3, `cpsat.py` ràng buộc `used_after`) cộng ưu tiên S8 (kỳ chính 15–18 TC). Ví dụ: rớt CO4029 thì CO4337 phải sang kỳ sau, nên kỳ 262 không còn là kỳ cuối và phải đủ 11 TC. Phần lõi độn thêm được gắn nhãn "Tự chọn tự do". Trang giờ tách: ô thuộc phần khối còn thiếu ghi "còn X/Y" (ô đầu) hoặc "khối còn thiếu"; phần độn ghi "thêm cho kỳ đủ TC", rê chuột thấy lý do.
- Rớt môn tự chọn: trả lại **khối**, không bắt học lại đúng môn. Lõi có xếp lại môn rớt thì trang hiện là ô "Tự chọn" của khối, ghi "thay <mã> (rớt)", bấm để chọn môn khác. Môn bắt buộc rớt vẫn "học lại".
- Popup Môn đang học: bỏ ô chọn khối (khối theo CTĐT, lõi tự tính, môn dư sang Tự chọn tự do); chỉ hiện tên khối để biết.
- `tools/tao-ban-dan-thu.py`: bản dán có đủ khối thật của CTĐT (Bắt buộc, các nhóm tự chọn, Tự chọn tự do) thay cho "Khối bịa".

## 9. Sửa lõi 08/12 (người dùng đồng ý)

- **Không học dư để kỳ đủ TC:** mức 11 TC cứng thật ra đã tắt từ 19/11 (`facts.credit_limits`: chỉ cứng khi sinh viên tự đặt). Lõi độn môn vì thứ tự ưu tiên Pods gửi (`S1, S8, S2…`) đặt S8 (kỳ chính 15–18 TC) trên S2 (không học dư). Nay `facts.preference_order` luôn xếp S8, S11 ngay sau S2: chỉ dàn môn CẦN học, không thêm môn; kỳ dưới 11 TC thì cảnh báo. Muốn học nhiều hơn: đặt "TC muốn cho riêng kỳ này".
- **Đếm hai lần TC vượt nhóm tự chọn:** `normalize` ghi `_free_excess_used`; `cpsat.py` H13 và `evaluation/validate.py` trừ phần đó. K1 nay đạt.
- Test: lõi 128 qua (không tính ASP); Pods 279 qua; `kich-ban-lo-trinh.py` 6/6; E2E 31/31. `test_whatif12.test_user_can_put_s8_before_s1` sửa theo luật mới.
- Tài khoản thử báo lỗi (rớt CO3017, CO4029, IM3047): trước 262 = 15 TC (độn 4 môn); nay 262 = CO4029 + 1 môn Tự chọn tự do (5 TC, có cảnh báo dưới 11 TC), 271 = CO4337.
