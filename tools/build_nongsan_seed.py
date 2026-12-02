"""Sinh database/seed_nongsan_lamdong.sql từ data/ocop/nongsan_lamdong_raw.json.

Chạy: python tools/build_nongsan_seed.py   (sau khi chạy tools/crawl_nongsan_lamdong.py)

Quy tắc:
- Chỉ nhập sản phẩm có hạng sao OCOP (3–5 sao); bỏ sản phẩm không có hạng sao.
- Nguồn mức B1 (cổng thông tin của cơ quan nhà nước, giảng viên đã xác nhận).
- Chủ thể mới dùng tài khoản kỹ thuật @local.invalid bị khóa; chủ thể đã có (trùng tên) được dùng lại.
- Sản phẩm trùng tên + chủ thể với sản phẩm đã nạp từ seed khác thì bỏ qua, giữ bản có nguồn tốt hơn.
- Ảnh lưu URL gốc (storage_path dạng external/...), không tải về.
- Không đưa số điện thoại, email, mã số thuế vào seed.
"""
from __future__ import annotations

import json
import re
import sys
import unicodedata
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "ocop" / "nongsan_lamdong_raw.json"
OUT = ROOT / "database" / "seed_nongsan_lamdong.sql"

PASSWORD_HASH = "$argon2id$v=19$m=65536,t=3,p=4$1AXbivzI3q9g7C7t+AK3xw$tLhgXDoJ5dqNYxG+nCTIwFIoMMBaSu2+gcynwqteNVE"
PORTAL_URL = "https://nongsandalatlamdong.vn/homepages/pProduct/ProductOCOP.aspx"
ADMIN_EMAIL = "public-reference-admin@local.invalid"
MAX_IMAGES = 4

# Danh mục của cổng -> danh mục của dự án (slug). Mặc định: thuc-pham.
CATEGORY_MAP = {
    "Trà khác": "do-uong", "Trà xanh": "do-uong", "Trà Olong": "do-uong", "Trà túi lọc": "do-uong",
    "Trà lài": "do-uong", "Trà Sen": "do-uong", "Trà đen": "do-uong",
    "Cà phê nhân và rang xay nguyên hạt": "do-uong", "Cà phê rang xay bột, đóng gói": "do-uong",
    "cà phê túi lọc, cà phê khác": "do-uong", "Rượu": "do-uong", "Nước cốt": "do-uong",
    "Dược liệu": "thao-duoc", "Atiso": "thao-duoc", "Hoa khô, hoa khác": "thao-duoc",
}


def slugify(value: str) -> str:
    text = unicodedata.normalize("NFD", value.replace("đ", "d").replace("Đ", "D"))
    text = "".join(c for c in text if unicodedata.category(c) != "Mn").lower()
    return re.sub(r"[^a-z0-9]+", "-", text).strip("-")


def q(value) -> str:
    if value is None or value == "":
        return "NULL"
    return "'" + str(value).replace("'", "''") + "'"


def rows(items: list[list[str]]) -> str:
    return ",\n".join("  (" + ", ".join(r) + ")" for r in items)


def parse_price(text: str) -> int:
    digits = re.sub(r"\D", "", text.split("VN")[0])
    return int(digits) if digits else 0


def category_of(product: dict) -> str:
    for name in product.get("site_categories", []):
        slug = CATEGORY_MAP.get(name.strip())
        if slug:
            return slug
    return "thuc-pham"


def subject_type(name: str) -> str:
    if re.match(r"^(hợp tác xã|htx|tổ hợp tác|liên hiệp)", name, re.I):
        return "cooperative"
    if re.search(r"(công ty|doanh nghiệp|chi nhánh|tập đoàn|nhà máy|tnhh)", name, re.I):
        return "enterprise"
    return "household"


def district_of(region: str) -> str:
    part = region.split(" - ")[0].strip() or "Chưa xác định"
    return part[0].lower() + part[1:]


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    data = json.loads(RAW.read_text(encoding="utf-8"))
    retrieved = data["metadata"]["retrieved_at"]
    salers = {s["id"]: s for s in data["salers"]}

    products = []
    skipped = Counter()
    for p in data["products"]:
        if p["star"] not in (3, 4, 5):
            skipped["không có hạng sao OCOP"] += 1
            continue
        if not p["name"] or not p["saler_id"] or not (salers.get(p["saler_id"], {}).get("name") or p["saler_name"]):
            skipped["thiếu tên sản phẩm hoặc chủ thể"] += 1
            continue
        products.append(p)

    # Cổng đăng trùng một sản phẩm nhiều lần: giữ bản có id nhỏ nhất khi chủ thể, tên, sao và giá giống hệt.
    unique: dict[tuple, dict] = {}
    for p in sorted(products, key=lambda item: item["id"]):
        key = (p["saler_id"], re.sub(r"\s+", " ", p["name"]).strip().lower(), p["star"], parse_price(p["price_text"]))
        if key in unique:
            skipped["đăng trùng trên cổng"] += 1
        else:
            unique[key] = p
    products = list(unique.values())

    used_salers = sorted({p["saler_id"] for p in products})
    saler_rows, subject_rows, user_rows = [], [], []
    saler_name = {}
    for sid in used_salers:
        s = salers[sid]
        name = s["name"] or next(p["saler_name"] for p in products if p["saler_id"] == sid)
        name = re.sub(r"\s+", " ", name).strip()
        saler_name[sid] = name
        region = next(p["region"] for p in products if p["saler_id"] == sid)
        address = (s.get("address") or "").strip() or region
        email = f"nongsan-saler-{sid}@local.invalid"
        user_rows.append([q(email), q(f"Dữ liệu mẫu - {name}")])
        subject_rows.append([q(email), q(name), q(subject_type(name)), q(address), q(district_of(region))])

    product_rows, source_rows, image_rows = [], [], []
    used_slugs: set[str] = set()
    for p in products:
        slug = f"nongsan-{p['id']}-{slugify(p['name'])}"[:120].rstrip("-")
        assert slug not in used_slugs, slug
        used_slugs.add(slug)
        price = parse_price(p["price_text"])
        name = re.sub(r"\s+", " ", p["name"]).strip()
        region = p["region"] or "Lâm Đồng"
        description = (
            f"Sản phẩm OCOP {p['star']} sao {name} của {saler_name[p['saler_id']]}, khu vực {region}. "
            "Thông tin được lấy từ cổng thông tin nông sản Đà Lạt – Lâm Đồng; chủ thể sẽ bổ sung mô tả chi tiết."
        )
        stamp = f"{p['posted_at'] or retrieved}"
        email = f"nongsan-saler-{p['saler_id']}@local.invalid"
        product_rows.append([
            q(email), q(saler_name[p["saler_id"]]), q(category_of(p)), q(name), q(slug), str(p["star"]),
            str(price), q("sản phẩm" if price else "liên hệ chủ thể"), q(p["detail_url"]), q(description),
            f"{q(stamp)}::TIMESTAMPTZ",
            q(f"Nhập từ cổng nongsandalatlamdong.vn (nguồn B1, thu thập {retrieved}). Hạng sao theo cổng, chưa đối chiếu quyết định công nhận."),
        ])
        source_rows.append([q(slug), q(region), q(p["detail_url"])])
        # Cổng có sản phẩm trỏ tới ảnh rỗng (.../Images/0): bỏ, giao diện dùng ảnh dự phòng.
        usable = [url for url in p["images"] if not re.search(r"/Images/[^/]{0,3}$", url)]
        for index, url in enumerate(usable[:MAX_IMAGES]):
            image_rows.append([
                q(slug), q(f"external/product-images/nongsan-lamdong/{p['id']}-{index + 1}"), q(url),
                q(f"{name}" if index == 0 else f"{name} - ảnh {index + 1}"),
                "TRUE" if index == 0 else "FALSE", str(index), q(p["detail_url"]),
                q(f"Cổng thông tin nông sản Đà Lạt – Lâm Đồng / {saler_name[p['saler_id']]}"),
            ])

    sql = f"""-- Sản phẩm OCOP từ cổng thông tin nông sản Đà Lạt – Lâm Đồng (nongsandalatlamdong.vn).
-- Sinh tự động bởi tools/build_nongsan_seed.py từ data/ocop/nongsan_lamdong_raw.json (thu thập {retrieved}).
-- Nguồn mức B1. Chủ thể mới dùng tài khoản kỹ thuật @local.invalid, bị khóa; chủ thể trùng tên được dùng lại.
-- Ảnh lưu URL gốc, license để trống. Chạy lặp lại an toàn; bỏ qua sản phẩm trùng tên + chủ thể với seed khác.

BEGIN;

INSERT INTO users (role_id, email, hashed_password, full_name, is_active)
SELECT roles.id, {q(ADMIN_EMAIL)}, {q(PASSWORD_HASH)}, 'Tài khoản nhập dữ liệu nguồn công khai', FALSE
FROM roles WHERE roles.name = 'admin'
ON CONFLICT (email) DO NOTHING;

INSERT INTO data_sources (title, document_number, issuing_body, source_type, published_at, source_url, retrieved_at)
VALUES ('Danh mục sản phẩm OCOP – Cổng thông tin nông sản Đà Lạt – Lâm Đồng', NULL,
        'Sở Nông nghiệp và Môi trường tỉnh Lâm Đồng', 'government_portal', NULL, {q(PORTAL_URL)}, {q(retrieved)}::DATE)
ON CONFLICT (source_url) DO UPDATE SET
  title = EXCLUDED.title, issuing_body = EXCLUDED.issuing_body,
  source_type = EXCLUDED.source_type, retrieved_at = EXCLUDED.retrieved_at;

WITH new_users(email, full_name) AS (
VALUES
{rows(user_rows)}
)
INSERT INTO users (role_id, email, hashed_password, full_name, is_active)
SELECT roles.id, new_users.email, {q(PASSWORD_HASH)}, new_users.full_name, FALSE
FROM new_users CROSS JOIN roles WHERE roles.name = 'subject'
ON CONFLICT (email) DO UPDATE SET full_name = EXCLUDED.full_name, is_active = FALSE;

WITH new_subjects(user_email, name, type, address, district) AS (
VALUES
{rows(subject_rows)}
)
INSERT INTO subjects (user_id, name, type, representative, phone, email, address, district,
                      status, reviewed_by, reviewed_at, rejection_reason)
SELECT u.id, ns.name, ns.type, 'Tài khoản kỹ thuật - không công khai', 'Không công khai', NULL,
       ns.address, ns.district, 'approved', adm.id, CURRENT_TIMESTAMP, NULL
FROM new_subjects ns
JOIN users u ON u.email = ns.user_email
CROSS JOIN users adm
WHERE adm.email = {q(ADMIN_EMAIL)}
  AND NOT EXISTS (
    SELECT 1 FROM subjects other WHERE LOWER(other.name) = LOWER(ns.name) AND other.user_id <> u.id)
ON CONFLICT (user_id) DO UPDATE SET
  name = EXCLUDED.name, type = EXCLUDED.type, address = EXCLUDED.address,
  district = EXCLUDED.district, status = 'approved', rejection_reason = NULL;

WITH product_rows(subject_email, subject_name, category_slug, name, slug, star, price, unit,
                  certificate_url, description, submitted_at, review_note) AS (
VALUES
{rows(product_rows)}
), resolved AS (
  SELECT pr.*,
         COALESCE(
           (SELECT s.id FROM subjects s JOIN users u ON u.id = s.user_id WHERE u.email = pr.subject_email),
           (SELECT MIN(s.id) FROM subjects s WHERE LOWER(s.name) = LOWER(pr.subject_name))) AS subject_id
  FROM product_rows pr
)
INSERT INTO ocop_products (subject_id, category_id, name, slug, star, price, unit, certificate_url,
                           description, status, submitted_at, reviewed_by, reviewed_at, review_note)
SELECT r.subject_id, c.id, r.name, r.slug, r.star, r.price, r.unit, r.certificate_url,
       r.description, 'approved', r.submitted_at, adm.id, r.submitted_at, r.review_note
FROM resolved r
JOIN categories c ON c.slug = r.category_slug
CROSS JOIN users adm
WHERE adm.email = {q(ADMIN_EMAIL)}
  AND r.subject_id IS NOT NULL
  AND NOT EXISTS (
    SELECT 1 FROM ocop_products p
    WHERE p.subject_id = r.subject_id AND LOWER(p.name) = LOWER(r.name) AND p.slug <> r.slug)
ON CONFLICT (slug) DO UPDATE SET
  subject_id = EXCLUDED.subject_id, category_id = EXCLUDED.category_id, name = EXCLUDED.name,
  star = EXCLUDED.star, price = EXCLUDED.price, unit = EXCLUDED.unit,
  certificate_url = EXCLUDED.certificate_url, description = EXCLUDED.description,
  review_note = EXCLUDED.review_note
WHERE ocop_products.status = 'approved';

WITH links(product_slug, original_address, detail_url) AS (
VALUES
{rows(source_rows)}
)
INSERT INTO product_sources (product_id, source_id, verification_level, original_address,
                             evidence_role, verified_at, notes)
SELECT p.id, ds.id, 'B1', l.original_address, 'recognition', {q(retrieved)}::DATE,
       'Trang sản phẩm: ' || l.detail_url || '. Hạng sao theo cổng thông tin của Sở; chưa đối chiếu quyết định công nhận.'
FROM links l
JOIN ocop_products p ON p.slug = l.product_slug
JOIN data_sources ds ON ds.source_url = {q(PORTAL_URL)}
ON CONFLICT (product_id, source_id, evidence_role) DO UPDATE SET
  verification_level = EXCLUDED.verification_level, original_address = EXCLUDED.original_address,
  verified_at = EXCLUDED.verified_at, notes = EXCLUDED.notes;

WITH imgs(product_slug, storage_path, image_url, alt_text, is_primary, sort_order, source_url, credit) AS (
VALUES
{rows(image_rows)}
)
INSERT INTO product_images (product_id, storage_path, image_url, alt_text, is_primary, sort_order,
                            source_url, credit, license)
SELECT p.id, i.storage_path, i.image_url, i.alt_text, i.is_primary, i.sort_order, i.source_url, i.credit, NULL
FROM imgs i
JOIN ocop_products p ON p.slug = i.product_slug
WHERE NOT (i.is_primary AND EXISTS (
  SELECT 1 FROM product_images x WHERE x.product_id = p.id AND x.is_primary AND x.storage_path <> i.storage_path))
ON CONFLICT (storage_path) DO UPDATE SET
  image_url = EXCLUDED.image_url, alt_text = EXCLUDED.alt_text, sort_order = EXCLUDED.sort_order,
  source_url = EXCLUDED.source_url, credit = EXCLUDED.credit;

COMMIT;
"""
    OUT.write_text(sql, encoding="utf-8", newline="\n")
    by_cat = Counter(category_of(p) for p in products)
    print(json.dumps({
        "products": len(products), "subjects": len(subject_rows), "images": len(image_rows),
        "skipped": dict(skipped), "by_category": dict(by_cat),
        "zero_price": sum(1 for p in products if parse_price(p["price_text"]) == 0),
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
