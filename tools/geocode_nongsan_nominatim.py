"""Tra tọa độ gần đúng cho chủ thể nông sản chưa có tọa độ, bằng OpenStreetMap Nominatim.

Ghi kết quả ra data/ocop/nongsan_geocode_nominatim.json (có thể chạy lại, không tra lại địa chỉ đã có).

Tuân thủ chính sách của Nominatim (https://operations.osmfoundation.org/policies/nominatim/):
- tối đa 1 yêu cầu mỗi giây, tuần tự;
- có User-Agent định danh ứng dụng (chung, không kèm thông tin cá nhân);
- lưu kết quả để không tra lại;
- chỉ tra địa chỉ doanh nghiệp công khai của cổng nông sản, giới hạn trong khung Lâm Đồng (viewbox + bounded).

Địa chỉ không khớp thì bỏ dần thành phần đầu (số nhà, thôn) rồi thử lại; `dropped` ghi số thành phần đã bỏ,
số càng lớn thì vị trí càng gần đúng (ví dụ chỉ đúng tới xã).

Chạy (từ thư mục gốc repo): python tools/geocode_nongsan_nominatim.py [--limit N]
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "ocop" / "nongsan_lamdong_raw.json"
OUT = ROOT / "data" / "ocop" / "nongsan_geocode_nominatim.json"
ENDPOINT = "https://nominatim.openstreetmap.org/search"
USER_AGENT = "ocop-lamdong-portal-geocoder/1.0 (do an chuyen nganh; tra dia chi doanh nghiep cong khai)"
DELAY_SECONDS = 1.1
# Khung Lâm Đồng: trái, trên, phải, dưới (kinh độ, vĩ độ).
VIEWBOX = "107.0,12.95,109.3,10.3"
LAT_RANGE = (10.3, 12.95)
LON_RANGE = (107.0, 109.3)
MAX_DROPPED = 3


def split_address(address: str) -> list[str]:
    parts = [p.strip(" .") for p in re.split(r"\s*[,;–—]\s*|\s+-\s+", address) if p.strip(" .")]
    return [p for p in parts if not re.fullmatch(r"(?i)(lâm đồng|việt nam|vietnam)", p)]


def fold(text: str) -> str:
    """Chữ thường, bỏ dấu và đ→d, để so khớp tên địa danh viết khác dấu (Mađaguôi / Madaguoi)."""
    text = unicodedata.normalize("NFD", text.lower().replace("đ", "d"))
    return re.sub(r"\s+", " ", "".join(c for c in text if unicodedata.category(c) != "Mn")).strip()


PREFIX = re.compile(
    r"^(?:thon|xa|phuong|thi tran|tt|huyen|h|tp|thanh pho|tinh|t|to dan pho|khu pho|khu|ap|so|duong|quoc lo|ql|tl|tinh lo)\.?\s*"
)


def anchor_of(parts: list[str]) -> str | None:
    """Tên địa danh cụ thể đầu tiên trong địa chỉ (bỏ tiền tố hành chính và số), dùng để kiểm tra kết quả."""
    for part in parts:
        name = fold(part)
        for _ in range(3):
            name = PREFIX.sub("", name)
        name = re.sub(r"\d+[a-z/]*", " ", name)
        name = re.sub(r"\s+", " ", name).strip(" .")
        if len(name) >= 3:
            return name
    return None


def search(query: str) -> list[dict]:
    params = {
        "q": f"{query}, Lâm Đồng, Việt Nam",
        "format": "jsonv2",
        "limit": "1",
        "addressdetails": "1",
        "countrycodes": "vn",
        "viewbox": VIEWBOX,
        "bounded": "1",
        "accept-language": "vi",
    }
    request = urllib.request.Request(f"{ENDPOINT}?{urllib.parse.urlencode(params)}", headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.loads(response.read().decode("utf-8"))


def geocode(address: str) -> dict:
    parts = split_address(address)
    for dropped in range(0, min(MAX_DROPPED, max(len(parts) - 1, 0)) + 1):
        query = ", ".join(parts[dropped:])
        time.sleep(DELAY_SECONDS)
        try:
            results = search(query)
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
            return {"status": "error", "error": f"{type(exc).__name__}: {exc}"[:160], "query": query}
        if results:
            hit = results[0]
            lat, lon = float(hit["lat"]), float(hit["lon"])
            anchor = anchor_of(parts[dropped:])
            # Kết quả phải nhắc tới địa danh cụ thể trong địa chỉ, nếu không là khớp nhầm.
            if anchor and anchor not in fold(hit.get("display_name") or ""):
                continue
            if LAT_RANGE[0] <= lat <= LAT_RANGE[1] and LON_RANGE[0] <= lon <= LON_RANGE[1]:
                return {
                    "status": "found", "query": query, "dropped": dropped,
                    "anchor": anchor, "latitude": round(lat, 6), "longitude": round(lon, 6),
                    "display_name": hit.get("display_name"), "category": hit.get("category"),
                    "type": hit.get("type"), "addresstype": hit.get("addresstype"),
                    "importance": hit.get("importance"),
                }
    return {"status": "not_found", "query": ", ".join(parts)}


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=None)
    args = ap.parse_args()

    salers = json.loads(RAW.read_text(encoding="utf-8"))["salers"]
    done = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {"results": {}}
    results: dict[str, dict] = done["results"]
    todo = [s for s in salers if s["latitude"] is None and s["address"] and str(s["id"]) not in results]
    if args.limit:
        todo = todo[: args.limit]
    print(f"Cần tra {len(todo)} địa chỉ")
    for index, saler in enumerate(todo, 1):
        result = geocode(saler["address"])
        result["address"] = saler["address"]
        result["fetched_at"] = date.today().isoformat()
        results[str(saler["id"])] = result
        OUT.write_text(
            json.dumps({"source": "OpenStreetMap Nominatim", "results": results}, ensure_ascii=False, indent=1) + "\n",
            encoding="utf-8", newline="\n",
        )
        print(f"{index}/{len(todo)} {saler['id']}: {result['status']}"
              + (f" (bỏ {result['dropped']} thành phần)" if result["status"] == "found" else ""))
    found = sum(1 for r in results.values() if r["status"] == "found")
    print(f"Tổng đã tra {len(results)}, tìm thấy {found}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
