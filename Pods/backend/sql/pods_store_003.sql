-- 07/12/2026: đếm mã CTĐT myBK chưa có trong bản chụp (vd CLC) để biết nên bổ sung dữ liệu nào trước.
-- Chỉ có mã CTĐT và số lần gặp, không gắn với tài khoản hay thông tin cá nhân.
-- Hoàn tác: DROP TABLE IF EXISTS pods_missing_programs;
CREATE TABLE IF NOT EXISTS pods_missing_programs (
    code        text PRIMARY KEY,
    hits        integer NOT NULL DEFAULT 1,
    first_seen  timestamptz NOT NULL DEFAULT now(),
    last_seen   timestamptz NOT NULL DEFAULT now()
);
ALTER TABLE pods_missing_programs ENABLE ROW LEVEL SECURITY;
