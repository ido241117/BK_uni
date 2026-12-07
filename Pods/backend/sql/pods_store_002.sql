-- 07/12/2026 (theo người dùng): lưu nguyên màn hình Tổng quan lúc vừa đồng bộ/dán (họ tên, MSSV, lớp, GPA,
-- bảng điểm, thời khóa biểu) để lần sau vào thấy y như cũ. Vẫn không lưu mật khẩu SSO.
-- Sinh viên xóa được bằng nút "Xóa dữ liệu" (xóa pods_users, CASCADE xóa dòng này).
-- Hoàn tác: ALTER TABLE pods_progress DROP COLUMN IF EXISTS view;
ALTER TABLE pods_progress ADD COLUMN IF NOT EXISTS view jsonb;
