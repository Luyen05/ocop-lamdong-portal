-- Tìm kiếm không dấu và chỉ mục còn thiếu.
--
-- - Extension unaccent: tìm "dau tay" ra "Dâu tây".
-- - Chỉ mục không gian trên geom::geography: truy vấn điểm gần nhất ép kiểu sang geography (đơn vị mét) nên
--   chỉ mục trên geom (kiểu geometry) không được dùng.
-- - Chỉ mục khóa ngoại hay dùng để lọc và nối bảng.
-- Chạy trong một transaction, chạy lặp lại an toàn. Database tạo mới từ schema.sql không cần chạy file này.
-- Sau khi chạy, mở tools/kiem-tra-database.sql trong pgAdmin: kết quả rỗng là khớp repo.
BEGIN;

CREATE EXTENSION IF NOT EXISTS unaccent WITH SCHEMA public;

CREATE INDEX IF NOT EXISTS idx_tourism_locations_geography
  ON tourism_locations USING GIST ((geom::geography));

CREATE INDEX IF NOT EXISTS idx_ocop_products_subject ON ocop_products (subject_id);
CREATE INDEX IF NOT EXISTS idx_ocop_products_category ON ocop_products (category_id);
CREATE INDEX IF NOT EXISTS idx_product_images_product ON product_images (product_id, sort_order);
CREATE INDEX IF NOT EXISTS idx_location_images_location ON location_images (location_id, sort_order);

COMMIT;
