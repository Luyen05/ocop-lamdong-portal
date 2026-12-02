"""Tìm ảnh có giấy phép tự do trên Wikimedia Commons cho các điểm du lịch.

Chỉ liệt kê ứng viên kèm giấy phép, tác giả, trang gốc để người duyệt chọn; KHÔNG tự gán ảnh.
Chỉ nhận giấy phép cho phép dùng lại: CC BY, CC BY-SA, CC0, Public domain.

Chạy: python tools/tim_anh_commons.py "Cầu Đất" "Lavender Đà Lạt" ...   (mỗi truy vấn cách nhau 1 giây)
"""
from __future__ import annotations

import html
import json
import re
import sys
import time
import urllib.parse
import urllib.request

API = "https://commons.wikimedia.org/w/api.php"
USER_AGENT = "ocop-lamdong-portal-photo-finder/1.0 (do an chuyen nganh; tim anh Commons)"
ALLOWED = re.compile(r"^(CC BY(?:-SA)?(?: \d\.\d)?|CC0|Public domain|PD)", re.I)


def strip_tags(value: str | None) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", value or ""))).strip()


def search(query: str, limit: int = 10) -> list[dict]:
    params = {
        "action": "query", "format": "json", "generator": "search", "gsrsearch": f"{query} filetype:bitmap",
        "gsrnamespace": "6", "gsrlimit": str(limit), "prop": "imageinfo",
        "iiprop": "url|extmetadata|size|mime", "iiurlwidth": "960",
    }
    request = urllib.request.Request(f"{API}?{urllib.parse.urlencode(params)}", headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=30) as response:
        data = json.loads(response.read().decode("utf-8"))
    out = []
    for page in (data.get("query", {}).get("pages", {}) or {}).values():
        info = (page.get("imageinfo") or [{}])[0]
        meta = info.get("extmetadata") or {}
        license_name = strip_tags((meta.get("LicenseShortName") or {}).get("value"))
        out.append({
            "title": page.get("title"), "license": license_name,
            "allowed": bool(ALLOWED.match(license_name)),
            "author": strip_tags((meta.get("Artist") or {}).get("value"))[:80],
            "description": strip_tags((meta.get("ImageDescription") or {}).get("value"))[:140],
            "width": info.get("width"), "height": info.get("height"), "mime": info.get("mime"),
            "page_url": info.get("descriptionurl"), "file_url": info.get("url"), "thumb_url": info.get("thumburl"),
        })
    return out


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    for query in sys.argv[1:]:
        print(f"\n=== {query}")
        time.sleep(1.0)
        for item in search(query):
            flag = "OK " if item["allowed"] and (item["mime"] or "").startswith("image/") else "bỏ"
            print(f"[{flag}] {item['title']} | {item['license']} | {item['author']} | {item['width']}x{item['height']}")
            if item["description"]:
                print(f"      {item['description']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
