# Kịch bản từng nút bấm của Pods (08/12/2026)

Mỗi dòng: nút → luồng (giao diện → API → lõi/DB) → test phủ → nhận xét.
Test: `U` = unit test `Pods/backend/tests/`, `E[n]` = bước n của `Pods/tools/thu-luong-dau-cuoi.py` (Playwright, kho RAM, Google giả, dữ liệu bịa).
Lượt chạy 08/12: 284 unit test qua, E2E 26/26 bước qua.

## 1. Đăng nhập, đưa tiến độ lên

| Nút | Luồng | Test | Nhận xét |
|---|---|---|---|
| Đăng nhập Google | `account.js` → `POST /api/auth/google` (kiểm aud/iss/hạn) → cookie ký | U `test_account`, E1 | Ổn |
| Dán từ myBK → Nhập | `POST /api/import` → bộ đọc mybk → view + context, lưu theo tài khoản (không lưu điểm vào `progress`) | U `test_paste_then_plan`, E2–E3 | Ổn |
| myBK SSO | `POST /api/connect`; tắt được bằng biến môi trường | U `SsoMappingTest` (chỉ ánh xạ) | **Chưa thử SSO thật từ Render** |
| Ô tải PDF | `#pdf` trong `index.html` đang ẩn | — | **Code chết**: hoặc bật lại, hoặc xóa |
| Chọn CTĐT (khi không nhận ra ngành) | `GET /api/curricula`, `PUT /api/curriculum` | U `test_unknown_program_lets_student_choose` | Ổn |
| Đăng xuất / Xóa dữ liệu | `POST /api/auth/logout` / `DELETE /api/me` (xóa tài khoản, tiến độ, view, phương án, cài đặt) | U `test_delete_me_removes_everything`, E26 | Ổn |

## 2. Tổng quan

| Nút | Luồng | Test | Nhận xét |
|---|---|---|---|
| Hiệu chỉnh → chip Đạt/Đang học/Chưa học → Lưu | `PUT /api/course-statuses` → `refresh_view` tính lại TC từ số gốc myBK (`view.base`) | U `test_adjust_mode_recomputes_credits_and_reverts`, E4–E5 | Ổn. Dùng chung danh sách với popup Môn đang học |
| Bấm tên môn | `course-detail.js` → `GET /api/course-detail/{mã}` (quan hệ, kỳ đã mở, đề cương) | U `test_course_detail_from_store`, E6 | Ổn |
| Ô tìm (gõ không dấu được) | `GET /api/course-search` → `#catalog-hits` cả danh mục trường | U `test_course_search_whole_catalog`, E7 | Ổn |
| Nút "Lịch sử" của môn | `GET /api/course-history/{mã}` | — | **Trùng** với "Các kỳ đã mở" trong Chi tiết môn → nên gộp, bỏ nút |
| Ô tìm trong Bảng điểm | lọc tại chỗ | E8 (chỉ chụp) | Chưa có test lọc |

## 3. Lộ trình

| Nút | Luồng | Test | Nhận xét |
|---|---|---|---|
| Môn đang học · n | popup: "+ Thêm" môn, Đậu/Rớt trên từng dòng, ✕ bỏ; "Lưu và giải lại" → `PUT /api/core-student` rồi `POST /api/core-plan` (giữ Đậu/Rớt) | U `test_in_progress_popup_and_adjust_share_one_list`, E10–E11 | Ổn |
| Bấm chấm môn → bảng thao tác | hàng sáng = chuyển được, hàng mờ kèm lý do | E12–E13 | Kéo thả chưa có test |
| Ghim / bỏ ghim | `scenario.locked` | E14 | Ổn |
| Không mở kỳ này | `scenario.not_offered` (chip trên hàng) | E14 | Ổn |
| Giả định rớt kỳ này | `scenario.assumed_fail` | E14 | **Dễ lẫn** với Rớt ở popup Môn đang học. Khác nhau: Rớt = môn đang học kỳ này; Giả định rớt = môn của kỳ tương lai |
| Đổi môn cùng khối | chọn môn khác trong khối cho ô | — | Chưa có test |
| Cài kỳ: học hè / nghỉ | `summer_opt_in`, `skip_semesters` | E15 | Ổn |
| Cài kỳ: số TC muốn | `semester_targets`; dòng kỳ ghi "/ muốn n TC" | E15, E18 | **Trùng ý** với "TC tối đa mỗi kỳ chính" ở Mục tiêu (một cái là mức trần chung, một cái là mong muốn từng kỳ) |
| Cài kỳ: Khóa kỳ | chụp nguyên kỳ lúc bấm (mọi môn **và ô Tự chọn**, ghim hay chưa) → `locked` + `frozen_semesters`; lõi không thêm môn khác. Nếu sau đó số ô Tự chọn tự do giảm, `core.solve` bỏ ghim ô không còn rồi giải lại | U `test_frozen_semester_keeps_free_slots_when_slot_count_shrinks`, E18 | Sửa 08/12: trước đó chặn khóa khi còn ô FREE_ |
| Ô Tự chọn → chọn môn | `free_choices`; thẻ nháp trừ ngay vào ô ("còn 9/9 → 4/9"), đúng ô đã bấm biến mất | E20 | Ổn |
| Thay đổi chưa giải | liệt kê từng thay đổi, bỏ từng mục / "Bỏ hết" | E16, E21 | Ổn |
| Giải lại | `POST /api/core-plan` → `planner.cli.run` (CP-SAT) | U `CorePlanApiTest`, E17 | Xem rủi ro bên dưới |
| Mục tiêu & ưu tiên | thứ tự mục mềm, hạn tốt nghiệp, TC tối đa, môn muốn học | E24 (chỉ đọc lại) | **Chưa test** đổi thứ tự ưu tiên / hạn tốt nghiệp / TC tối đa |
| Lưu phương án / Phương án đã lưu | `POST/GET/DELETE /api/plans` (tối đa MAX_PLANS bản, khóa dòng khi thêm) | U `test_plans_are_per_user_and_deletable`, `test_store_postgres`, E22 | Mở lại một phương án chưa có test |
| So sánh | đang xem vs Kế hoạch giảng dạy hoặc phương án đã lưu | E23 | Ổn |
| Chi tiết kết quả | yêu cầu cứng của sinh viên + mức đạt mềm | E24 | Ổn |
| Tải lại trang | `GET/PUT /api/planner-settings` giữ kịch bản theo tài khoản | U `test_planner_settings_per_account`, E25 | Ổn |

## 4. Rủi ro thấy khi chạy E2E 08/12

- Cùng một chuỗi thao tác, có lượt lõi chạy hết thời gian (21 giây) và trả lộ trình kém: kỳ tới 0 TC, ra trường muộn hơn. Lượt khác ra lộ trình bình thường trong 1–2 giây. Đây là hành vi của lõi khi chạm giới hạn thời gian, chưa sửa (ngoài phạm vi theo CLAUDE.md: lỗi lõi chỉ ghi lại).
- Thẻ "Tự chọn tự do" hiện "còn 9/9 TC chưa chọn môn" trên **mỗi** ô, kể cả khi khối đã được xếp đủ ô: số là của cả khối, không phải của ô. Có thể gây hiểu lầm.
