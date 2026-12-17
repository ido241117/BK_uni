-- 07/12/2026: siết dữ liệu kho Pods (theo người dùng: "làm database đàng hoàng").
-- 1) Bảng ghi migration đã chạy: `python -m pods.store --init` chỉ chạy file chưa có, mỗi file một transaction.
-- 2) CHECK: cột JSON phải là object, tên phương án 1–80 ký tự, chặn bản ghi quá lớn (một tài khoản không
--    làm phình DB). Giới hạn đo bằng pg_column_size (kích thước lưu thật, sau nén).
-- 3) Index: các truy vấn theo user_id đều đi qua khóa chính / pods_plans_user (001); không cần thêm.
-- Hoàn tác:
--   ALTER TABLE pods_progress DROP CONSTRAINT IF EXISTS pods_progress_data_object,
--     DROP CONSTRAINT IF EXISTS pods_progress_view_object, DROP CONSTRAINT IF EXISTS pods_progress_size;
--   ALTER TABLE pods_planner_settings DROP CONSTRAINT IF EXISTS pods_settings_object,
--     DROP CONSTRAINT IF EXISTS pods_settings_size;
--   ALTER TABLE pods_plans DROP CONSTRAINT IF EXISTS pods_plans_name_len, DROP CONSTRAINT IF EXISTS pods_plans_json_object,
--     DROP CONSTRAINT IF EXISTS pods_plans_size;
--   DROP TABLE IF EXISTS pods_schema_migrations;
CREATE TABLE IF NOT EXISTS pods_schema_migrations (
    name        text PRIMARY KEY,
    applied_at  timestamptz NOT NULL DEFAULT now()
);
ALTER TABLE pods_schema_migrations ENABLE ROW LEVEL SECURITY;

ALTER TABLE pods_progress DROP CONSTRAINT IF EXISTS pods_progress_data_object;
ALTER TABLE pods_progress ADD CONSTRAINT pods_progress_data_object CHECK (jsonb_typeof(data) = 'object');
ALTER TABLE pods_progress DROP CONSTRAINT IF EXISTS pods_progress_view_object;
ALTER TABLE pods_progress ADD CONSTRAINT pods_progress_view_object CHECK (view IS NULL OR jsonb_typeof(view) = 'object');
ALTER TABLE pods_progress DROP CONSTRAINT IF EXISTS pods_progress_size;
ALTER TABLE pods_progress ADD CONSTRAINT pods_progress_size
    CHECK (pg_column_size(data) < 262144 AND (view IS NULL OR pg_column_size(view) < 1048576));

ALTER TABLE pods_planner_settings DROP CONSTRAINT IF EXISTS pods_settings_object;
ALTER TABLE pods_planner_settings ADD CONSTRAINT pods_settings_object CHECK (jsonb_typeof(settings) = 'object');
ALTER TABLE pods_planner_settings DROP CONSTRAINT IF EXISTS pods_settings_size;
ALTER TABLE pods_planner_settings ADD CONSTRAINT pods_settings_size CHECK (pg_column_size(settings) < 262144);

ALTER TABLE pods_plans DROP CONSTRAINT IF EXISTS pods_plans_name_len;
ALTER TABLE pods_plans ADD CONSTRAINT pods_plans_name_len CHECK (char_length(btrim(name)) BETWEEN 1 AND 80);
ALTER TABLE pods_plans DROP CONSTRAINT IF EXISTS pods_plans_json_object;
ALTER TABLE pods_plans ADD CONSTRAINT pods_plans_json_object
    CHECK (jsonb_typeof(scenario) = 'object' AND jsonb_typeof(result) = 'object');
ALTER TABLE pods_plans DROP CONSTRAINT IF EXISTS pods_plans_size;
ALTER TABLE pods_plans ADD CONSTRAINT pods_plans_size CHECK (pg_column_size(scenario) + pg_column_size(result) < 1048576);
