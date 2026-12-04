-- Email của tài khoản: xác nhận địa chỉ, nhận thông báo, quên mật khẩu.
--
-- - users.email_verified_at: thời điểm người dùng xác nhận email (NULL là chưa). Chưa xác nhận vẫn đăng nhập được.
-- - users.email_notifications: có nhận email thông báo kết quả duyệt hay không.
-- - user_email_tokens: mã một lần gửi qua email (xác nhận, đặt lại mật khẩu); chỉ lưu SHA-256 của mã.
-- Tài khoản tạo bằng Google/Facebook (chưa có mật khẩu) coi như đã xác nhận email.
-- Chạy trong một transaction, chạy lặp lại an toàn. Database tạo mới từ schema.sql không cần chạy file này.
-- Sau khi chạy, mở tools/kiem-tra-database.sql trong pgAdmin: kết quả rỗng là khớp repo.
BEGIN;

ALTER TABLE users ADD COLUMN IF NOT EXISTS email_verified_at TIMESTAMPTZ;
ALTER TABLE users ADD COLUMN IF NOT EXISTS email_notifications BOOLEAN NOT NULL DEFAULT TRUE;

CREATE TABLE IF NOT EXISTS user_email_tokens (
  id BIGSERIAL PRIMARY KEY,
  user_id BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  purpose VARCHAR(20) NOT NULL
    CONSTRAINT user_email_tokens_purpose_check CHECK (purpose IN ('verify_email', 'reset_password')),
  token_hash CHAR(64) NOT NULL CONSTRAINT uq_user_email_tokens_hash UNIQUE,
  expires_at TIMESTAMPTZ NOT NULL,
  used_at TIMESTAMPTZ,
  created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_user_email_tokens_user ON user_email_tokens (user_id, purpose);

UPDATE users u SET email_verified_at = u.created_at
WHERE u.email_verified_at IS NULL AND u.hashed_password IS NULL
  AND EXISTS (SELECT 1 FROM user_social_accounts s WHERE s.user_id = u.id);

COMMIT;
