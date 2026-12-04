"""Đưa ảnh đang lưu trên ổ đĩa (URL http://localhost...) lên Cloudinary và cập nhật URL trong database.

Cần làm trước khi đưa dữ liệu lên máy chủ: URL localhost sẽ hỏng trên máy khác. Chạy trong container backend
(đã có cấu hình Cloudinary, kết nối database và thư mục uploads), từ thư mục gốc repo:

    Get-Content tools/day_anh_noi_bo_len_cloudinary.py -Raw | docker compose exec -T backend python -

Giữ nguyên storage_path (nên quyền sở hữu ảnh của chủ thể không đổi) và không xóa file trên ổ đĩa.
Chạy lại an toàn: ảnh đã chuyển không còn URL localhost nên bị bỏ qua.
"""
from __future__ import annotations

import sys

from sqlalchemy import text

from app.core.config import get_settings
from app.core.database import SessionLocal
from app.services.image_storage import ALLOWED_IMAGES, cloudinary_upload

TABLES = ("product_images", "location_images")


def main() -> int:
    settings = get_settings()
    if settings.image_storage != "cloudinary":
        print("IMAGE_STORAGE phải là cloudinary", file=sys.stderr)
        return 1
    moved, failed = 0, []
    with SessionLocal() as session:
        for table in TABLES:
            rows = session.execute(text(
                f"SELECT id, storage_path FROM {table} WHERE image_url LIKE 'http://localhost%' AND storage_path IS NOT NULL ORDER BY id"
            )).all()
            for row_id, storage_path in rows:
                path = settings.upload_directory / storage_path
                if not path.is_file():
                    failed.append(f"{table} {row_id}: không thấy file {storage_path}")
                    continue
                content = path.read_bytes()
                kind = next((ct for ct, (_, check) in ALLOWED_IMAGES.items() if check(content[:16])), None)
                if kind is None:
                    failed.append(f"{table} {row_id}: không phải jpg/png/webp")
                    continue
                try:
                    url = cloudinary_upload(content, storage_path, path.name, kind)
                except Exception as exc:  # noqa: BLE001 - báo từng ảnh, không dừng cả đợt
                    failed.append(f"{table} {row_id}: {type(exc).__name__}")
                    continue
                session.execute(text(f"UPDATE {table} SET image_url = :url WHERE id = :id"), {"url": url, "id": row_id})
                session.commit()
                moved += 1
    print(f"Đã chuyển {moved} ảnh; lỗi {len(failed)}")
    for line in failed:
        print(" ", line)
    return 0 if not failed else 2


if __name__ == "__main__":
    raise SystemExit(main())
