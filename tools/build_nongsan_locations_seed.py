"""Sinh database/seed_nongsan_locations.sql: điểm "Cơ sở sản xuất" trên bản đồ cho các chủ thể nhập từ cổng nông sản.

Chạy: python tools/build_nongsan_locations_seed.py   (sau tools/build_nongsan_seed.py và nạp seed_nongsan_lamdong.sql)

Nguồn tọa độ: vị trí mỗi đơn vị tự đánh dấu trên trang chủ thể của cổng nongsandalatlamdong.vn (trường
latitude, longitude trong data/ocop/nongsan_lamdong_raw.json). Đơn vị chưa nhập (0, 0) thì không có điểm.

Quy tắc:
- Chỉ lấy tọa độ nằm trong khung Lâm Đồng (vĩ độ 10,3–12,95; kinh độ 107,0–109,3), giống build_tourism_seed.py.
- Loại hình `workshop` (Cơ sở sản xuất), nguồn vị trí `admin_import`, trạng thái đã duyệt.
- Mọi sản phẩm nongsan-% của chủ thể được gắn vào điểm với vai trò `displayed` (giới thiệu tại đây); không khẳng định
  sản xuất hay bán tại địa chỉ đó vì cổng không nói rõ.
- Tọa độ do đơn vị tự đánh dấu, chưa kiểm chứng thực địa (ghi trong mô tả và ghi chú duyệt).
"""
from __future__ import annotations

import importlib.util
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "ocop" / "nongsan_lamdong_raw.json"
OUT = ROOT / "database" / "seed_nongsan_locations.sql"
ADMIN_EMAIL = "public-reference-admin@local.invalid"

LAT_RANGE = (10.3, 12.95)
LON_RANGE = (107.0, 109.3)

_spec = importlib.util.spec_from_file_location("build_nongsan_seed", Path(__file__).with_name("build_nongsan_seed.py"))
_products_seed = importlib.util.module_from_spec(_spec)  # type: ignore[arg-type]
_spec.loader.exec_module(_products_seed)  # type: ignore[union-attr]
slugify, q, rows, district_of = (
    _products_seed.slugify, _products_seed.q, _products_seed.rows, _products_seed.district_of,
)


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    data = json.loads(RAW.read_text(encoding="utf-8"))
    retrieved = data["metadata"]["retrieved_at"]
    region_of: dict[int, str] = {}
    for product in data["products"]:
        if product["star"] in (3, 4, 5) and product["saler_id"]:
            region_of.setdefault(product["saler_id"], product["region"])

    location_rows, skipped = [], {"chưa nhập tọa độ": 0, "ngoài khung Lâm Đồng": 0, "không có sản phẩm nhập": 0}
    for saler in data["salers"]:
        if saler["latitude"] is None or saler["longitude"] is None:
            skipped["chưa nhập tọa độ"] += 1
            continue
        if not (LAT_RANGE[0] <= saler["latitude"] <= LAT_RANGE[1] and LON_RANGE[0] <= saler["longitude"] <= LON_RANGE[1]):
            skipped["ngoài khung Lâm Đồng"] += 1
            continue
        if saler["id"] not in region_of:
            skipped["không có sản phẩm nhập"] += 1
            continue
        name = re.sub(r"\s+", " ", saler["name"] or "").strip()
        address = (saler["address"] or "").strip() or region_of[saler["id"]]
        slug = f"nongsan-diem-{saler['id']}-{slugify(name)}"[:120].rstrip("-")
        location_rows.append([
            q(f"nongsan-saler-{saler['id']}@local.invalid"), q(name), q(name), q(slug),
            q(district_of(region_of[saler["id"]])), q(address),
            repr(saler["longitude"]), repr(saler["latitude"]), q(saler["url"]),
        ])

    note = (
        f"Nhập từ cổng nongsandalatlamdong.vn (thu thập {retrieved}). Vị trí do đơn vị tự đánh dấu trên cổng, "
        "chưa kiểm chứng thực địa."
    )
    sql = f"""-- Điểm "Cơ sở sản xuất" từ tọa độ đơn vị tự đánh dấu trên cổng nông sản Đà Lạt – Lâm Đồng.
-- Sinh tự động bởi tools/build_nongsan_locations_seed.py từ data/ocop/nongsan_lamdong_raw.json (thu thập {retrieved}).
-- Cần nạp sau seed_nongsan_lamdong.sql. Chạy lặp lại an toàn. Tọa độ chưa kiểm chứng thực địa.

BEGIN;

WITH loc_rows(subject_email, subject_name, name, slug, district, address, longitude, latitude, source_url) AS (
VALUES
{rows(location_rows)}
)
INSERT INTO tourism_locations (
  subject_id, name, slug, type, district, address, geom, services, description, source_url,
  status, location_source, reviewed_by, reviewed_at, review_note
)
SELECT COALESCE(
         (SELECT s.id FROM subjects s JOIN users u ON u.id = s.user_id WHERE u.email = r.subject_email),
         (SELECT MIN(s.id) FROM subjects s WHERE LOWER(s.name) = LOWER(r.subject_name))),
       r.name, r.slug, 'workshop', r.district, r.address,
       ST_SetSRID(ST_MakePoint(r.longitude, r.latitude), 4326), '{{}}'::TEXT[],
       'Địa chỉ của ' || r.name || ' theo cổng thông tin nông sản Đà Lạt – Lâm Đồng. Vị trí do đơn vị tự đánh dấu trên cổng, chưa kiểm chứng thực địa.',
       r.source_url, 'approved', 'admin_import', adm.id, CURRENT_TIMESTAMP, {q(note)}
FROM loc_rows r
CROSS JOIN users adm
WHERE adm.email = {q(ADMIN_EMAIL)}
ON CONFLICT (slug) DO UPDATE SET
  subject_id = EXCLUDED.subject_id, name = EXCLUDED.name, district = EXCLUDED.district,
  address = EXCLUDED.address, geom = EXCLUDED.geom, description = EXCLUDED.description,
  source_url = EXCLUDED.source_url
WHERE tourism_locations.status = 'approved';

-- Gắn mọi sản phẩm nhập từ cổng của chủ thể vào điểm của chủ thể đó (vai trò: giới thiệu tại đây).
INSERT INTO location_ocop_products (location_id, product_id, role)
SELECT l.id, p.id, 'displayed'
FROM tourism_locations l
JOIN ocop_products p ON p.subject_id = l.subject_id
WHERE l.slug LIKE 'nongsan-diem-%' AND p.slug LIKE 'nongsan-%'
ON CONFLICT (location_id, product_id) DO NOTHING;

COMMIT;
"""
    OUT.write_text(sql, encoding="utf-8", newline="\n")
    print(json.dumps({"locations": len(location_rows), "skipped": skipped}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
