-- Thu hồi phiên đăng nhập cũ khi đổi hoặc đặt lại mật khẩu.
--
-- users.token_version: số phiên bản ghi trong token đăng nhập; tăng lên thì token cấp trước đó hết hiệu lực.
-- Chạy trong một transaction, chạy lặp lại an toàn. Database tạo mới từ schema.sql không cần chạy file này.
-- Sau khi chạy, mở tools/kiem-tra-database.sql trong pgAdmin: kết quả rỗng là khớp repo.
BEGIN;

ALTER TABLE users ADD COLUMN IF NOT EXISTS token_version INTEGER NOT NULL DEFAULT 0;

COMMIT;
