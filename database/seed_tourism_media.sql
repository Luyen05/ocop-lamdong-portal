-- Ảnh có giấy phép tự do (Wikimedia Commons) cho điểm du lịch có ảnh đúng địa điểm.
-- Mỗi ảnh ghi tác giả, giấy phép và trang gốc; giao diện hiển thị các thông tin này.
-- Cần nạp sau seed_tourism_locations.sql. Chạy lặp lại an toàn.
BEGIN;

WITH media(location_slug, image_url, storage_path, alt_text, is_primary, sort_order, source_url, credit, license) AS (
VALUES
  ('cau-dat-farm',
   'https://upload.wikimedia.org/wikipedia/commons/thumb/7/75/Doi_che_Cau_Dat.jpg/960px-Doi_che_Cau_Dat.jpg',
   'external/location-images/commons/cau-dat-doi-che-1',
   'Đồi chè Cầu Đất, gần Đà Lạt', TRUE, 0,
   'https://commons.wikimedia.org/wiki/File:Doi_che_Cau_Dat.jpg',
   'Hmoong / Wikimedia Commons', 'CC BY 2.0'),
  ('cau-dat-farm',
   'https://upload.wikimedia.org/wikipedia/commons/thumb/7/7d/%C4%90%E1%BB%93i_ch%C3%A8_C%E1%BA%A7u_%C4%90%E1%BA%A5t%2C_th%C3%A1ng_11_n%C4%83m_2011_-_1.jpg/960px-%C4%90%E1%BB%93i_ch%C3%A8_C%E1%BA%A7u_%C4%90%E1%BA%A5t%2C_th%C3%A1ng_11_n%C4%83m_2011_-_1.jpg',
   'external/location-images/commons/cau-dat-doi-che-2',
   'Đồi chè Cầu Đất, ngoại ô Đà Lạt (tháng 11 năm 2011)', FALSE, 1,
   'https://commons.wikimedia.org/wiki/File:%C4%90%E1%BB%93i_ch%C3%A8_C%E1%BA%A7u_%C4%90%E1%BA%A5t,_th%C3%A1ng_11_n%C4%83m_2011_-_1.jpg',
   'Hmoong / Wikimedia Commons', 'CC BY 2.0')
)
INSERT INTO location_images (location_id, image_url, storage_path, alt_text, is_primary, sort_order, source_url, credit, license)
SELECT l.id, m.image_url, m.storage_path, m.alt_text, m.is_primary, m.sort_order, m.source_url, m.credit, m.license
FROM media m
JOIN tourism_locations l ON l.slug = m.location_slug
WHERE NOT (m.is_primary AND EXISTS (
  SELECT 1 FROM location_images x WHERE x.location_id = l.id AND x.is_primary AND x.storage_path IS DISTINCT FROM m.storage_path))
ON CONFLICT (storage_path) WHERE storage_path IS NOT NULL DO UPDATE SET
  image_url = EXCLUDED.image_url, alt_text = EXCLUDED.alt_text, sort_order = EXCLUDED.sort_order,
  source_url = EXCLUDED.source_url, credit = EXCLUDED.credit, license = EXCLUDED.license;

COMMIT;
