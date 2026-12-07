-- 07/12/2026: trạng thái trang Lộ trình theo tài khoản (kịch bản đang sửa, thứ tự ưu tiên), như
-- `PUT /plans/settings` của BK_uni. Chỉ mã môn/kỳ và lựa chọn, không có điểm hay thông tin cá nhân.
-- Xóa tài khoản thì CASCADE xóa luôn. Hoàn tác: DROP TABLE IF EXISTS pods_planner_settings;
CREATE TABLE IF NOT EXISTS pods_planner_settings (
    user_id     uuid PRIMARY KEY REFERENCES pods_users(id) ON DELETE CASCADE,
    settings    jsonb NOT NULL,
    updated_at  timestamptz NOT NULL DEFAULT now()
);
ALTER TABLE pods_planner_settings ENABLE ROW LEVEL SECURITY;
