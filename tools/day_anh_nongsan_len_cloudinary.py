"""Đẩy ảnh chính của sản phẩm nhập từ nongsandalatlamdong.vn lên Cloudinary.

Chạy trong container backend (đã có cấu hình Cloudinary và kết nối database), từ thư mục gốc repo:

    Get-Content tools/day_anh_nongsan_len_cloudinary.py -Raw | docker compose exec -T backend python - --limit 3
    Get-Content tools/day_anh_nongsan_len_cloudinary.py -Raw | docker compose exec -T backend python -

Cần IMAGE_STORAGE=cloudinary. Chỉ xử lý ảnh chính còn ở dạng `external/product-images/nongsan-lamdong/...`;
chạy lại an toàn (ảnh đã chuyển có storage_path mới nên bị bỏ qua). Ảnh lỗi giữ nguyên URL gốc.
Đường dẫn mới `products/<subject_id>/<md5>.<ext>` khớp quy ước ảnh do chủ thể tải lên.
"""
from __future__ import annotations

import argparse
import hashlib
import sys
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import quote

import httpx
from sqlalchemy import text

from app.core.config import get_settings
from app.core.database import SessionLocal
from app.services.image_storage import ALLOWED_IMAGES, cloudinary_upload

MAX_BYTES = 10 * 1024 * 1024
PREFIX = "external/product-images/nongsan-lamdong/"
UA = "Mozilla/5.0 (do-an-ocop-lamdong)"


def detect(content: bytes) -> tuple[str, str] | None:
    for content_type, (ext, check) in ALLOWED_IMAGES.items():
        if check(content[:16]):
            return content_type, ext
    return None


def transfer(row: dict) -> dict:
    result = {"id": row["id"], "old": row["storage_path"]}
    try:
        # Tên file trong HTML có thể ở dạng NFD; máy chủ thường chỉ nhận dạng NFC nên thử cả hai.
        variants = dict.fromkeys(
            quote(unicodedata.normalize(form, row["image_url"]), safe=":/?=&%") for form in ("NFC", "NFD")
        )
        with httpx.Client(timeout=40, headers={"User-Agent": UA}, follow_redirects=True) as client:
            for url in variants:
                response = client.get(url)
                if response.status_code == 200:
                    break
        response.raise_for_status()
        content = response.content
        if len(content) > MAX_BYTES:
            raise ValueError(f"ảnh quá lớn ({len(content)} byte)")
        kind = detect(content)
        if not kind:
            raise ValueError("không phải jpg/png/webp")
        content_type, ext = kind
        digest = hashlib.md5(row["storage_path"].encode("utf-8")).hexdigest()  # noqa: S324 - chỉ để đặt tên ổn định
        new_path = f"products/{row['subject_id']}/{digest}.{ext}"
        result["new"] = new_path
        result["url"] = cloudinary_upload(content, new_path, f"{digest}.{ext}", content_type)
        result["bytes"] = len(content)
    except Exception as exc:  # noqa: BLE001 - báo lỗi từng ảnh, không dừng cả đợt
        result["error"] = f"{type(exc).__name__}: {str(exc)[:120]}"
    return result


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--workers", type=int, default=4)
    args = ap.parse_args()
    if get_settings().image_storage != "cloudinary":
        print("IMAGE_STORAGE phải là cloudinary", file=sys.stderr)
        return 1

    with SessionLocal() as session:
        rows = [dict(r._mapping) for r in session.execute(text(
            "SELECT i.id, i.storage_path, i.image_url, p.subject_id FROM product_images i "
            "JOIN ocop_products p ON p.id = i.product_id "
            "WHERE i.is_primary AND i.storage_path LIKE :prefix ORDER BY i.id LIMIT :n"
        ), {"prefix": PREFIX + "%", "n": args.limit or 100000})]
        print(f"Cần chuyển {len(rows)} ảnh chính")
        done, failed, total = 0, [], 0
        with ThreadPoolExecutor(args.workers) as pool:
            for result in pool.map(transfer, rows):
                if "error" in result:
                    failed.append(result)
                    continue
                session.execute(text(
                    "UPDATE product_images SET storage_path = :new, image_url = :url WHERE id = :id"
                ), result)
                session.commit()
                done += 1
                total += result["bytes"]
        print(f"Đã chuyển {done} ảnh ({total / 1048576:.1f} MB); lỗi {len(failed)}")
        for item in failed:
            print(f"  ảnh {item['id']} ({item['old'].rsplit('/', 1)[-1]}): {item['error']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
