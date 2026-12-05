-- Kho tài khoản Pods trên Supabase riêng (G3, 05/12/2026). Chạy: python -m pods.store --init
-- Không lưu họ tên, MSSV, điểm, mật khẩu. Tiến độ chỉ có mã môn + trạng thái.
-- Xóa tài khoản thì tiến độ và phương án xóa theo (ON DELETE CASCADE).
CREATE TABLE IF NOT EXISTS pods_users (
    id          uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    google_sub  text NOT NULL UNIQUE,
    email       text NOT NULL,
    created_at  timestamptz NOT NULL DEFAULT now(),
    last_login  timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS pods_progress (
    user_id     uuid PRIMARY KEY REFERENCES pods_users(id) ON DELETE CASCADE,
    data        jsonb NOT NULL,
    updated_at  timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS pods_plans (
    id          uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id     uuid NOT NULL REFERENCES pods_users(id) ON DELETE CASCADE,
    name        text NOT NULL,
    scenario    jsonb NOT NULL,
    result      jsonb NOT NULL,
    created_at  timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS pods_plans_user ON pods_plans(user_id, created_at DESC);

-- Supabase mở bảng schema public qua REST API cho khóa anon: bật RLS, không tạo policy nào,
-- nên chỉ kết nối Postgres trực tiếp của máy chủ Pods đọc/ghi được.
ALTER TABLE pods_users    ENABLE ROW LEVEL SECURITY;
ALTER TABLE pods_progress ENABLE ROW LEVEL SECURITY;
ALTER TABLE pods_plans    ENABLE ROW LEVEL SECURITY;
