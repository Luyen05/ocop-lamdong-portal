-- Tuyến tham quan gợi ý, ghép từ các điểm du lịch nông nghiệp đã có theo vị trí gần nhau.
-- Không ghi thời lượng, giá hay lịch trình vì chưa có nguồn; chưa khảo sát thực địa.
-- Cần nạp sau seed_tourism_locations.sql. Chạy lặp lại an toàn: các chặng của ba tuyến này được ghi lại từ đầu.
BEGIN;

INSERT INTO tourism_routes (slug, name, description, status)
VALUES
  ('hoa-va-vuon-phia-dong-da-lat', 'Vườn hồng và làng hoa phía đông Đà Lạt',
   'Gợi ý ghép các vườn gần nhau ở phía đông trung tâm Đà Lạt. Chưa khảo sát thực địa: hãy xem đường đi và giờ mở cửa trước khi đi.',
   'published'),
  ('dau-hoa-ca-phe-phia-tay-da-lat', 'Dâu, hoa và cà phê phía tây Đà Lạt',
   'Gợi ý ghép các điểm ở phía tây Đà Lạt, kết thúc gần hồ Tuyền Lâm. Chưa khảo sát thực địa: hãy xem đường đi và giờ mở cửa trước khi đi.',
   'published'),
  ('che-cau-dat-va-nong-trai-bo-sua', 'Đồi chè Cầu Đất và nông trại bò sữa',
   'Gợi ý ghép đồi chè Cầu Đất với nông trại bò sữa ở Đơn Dương. Hai điểm cách nhau khá xa, nên đi bằng xe. Chưa khảo sát thực địa.',
   'published')
ON CONFLICT (slug) DO UPDATE SET
  name = EXCLUDED.name,
  description = EXCLUDED.description;

DELETE FROM tourism_route_stops
WHERE route_id IN (
  SELECT id FROM tourism_routes
  WHERE slug IN ('hoa-va-vuon-phia-dong-da-lat', 'dau-hoa-ca-phe-phia-tay-da-lat', 'che-cau-dat-va-nong-trai-bo-sua'));

WITH stops(route_slug, location_slug, position, note) AS (
VALUES
  ('hoa-va-vuon-phia-dong-da-lat', 'vuon-hong-nha-tom', 1, 'Vườn trái cây'),
  ('hoa-va-vuon-phia-dong-da-lat', 'lang-hoa-thai-phien', 2, 'Làng hoa'),
  ('hoa-va-vuon-phia-dong-da-lat', 'cam-tu-cau-garden', 3, 'Vườn hoa cẩm tú cầu'),
  ('dau-hoa-ca-phe-phia-tay-da-lat', 'vuon-dau-tay-co-lien', 1, 'Vườn dâu tây'),
  ('dau-hoa-ca-phe-phia-tay-da-lat', 'lang-hoa-van-thanh', 2, 'Làng hoa'),
  ('dau-hoa-ca-phe-phia-tay-da-lat', 'me-linh-coffee-garden', 3, 'Vườn cà phê'),
  ('dau-hoa-ca-phe-phia-tay-da-lat', 'canh-dong-lavender-ho-tuyen-lam', 4, 'Cánh đồng hoa oải hương'),
  ('che-cau-dat-va-nong-trai-bo-sua', 'cau-dat-farm', 1, 'Đồi chè và vườn cà phê'),
  ('che-cau-dat-va-nong-trai-bo-sua', 'nong-trai-dalat-milk', 2, 'Nông trại bò sữa')
)
INSERT INTO tourism_route_stops (route_id, location_id, position, note)
SELECT r.id, l.id, s.position, s.note
FROM stops s
JOIN tourism_routes r ON r.slug = s.route_slug
JOIN tourism_locations l ON l.slug = s.location_slug;

COMMIT;
