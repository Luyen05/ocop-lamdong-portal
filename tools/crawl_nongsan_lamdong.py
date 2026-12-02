"""Thu thập danh mục sản phẩm OCOP từ nongsandalatlamdong.vn (cổng của Sở Nông nghiệp và Môi trường).

Chỉ dùng thư viện chuẩn. Ghi kết quả ra data/ocop/nongsan_lamdong_raw.json.
Chỉ lấy dữ liệu công khai của doanh nghiệp (tên, địa chỉ trụ sở, website, tọa độ trên bản đồ); KHÔNG lấy
số điện thoại, email, mã số thuế, người liên lạc.

Cách chạy (từ thư mục gốc repo):
    python tools/crawl_nongsan_lamdong.py [--cache THU_MUC_CACHE] [--delay 0.2]
"""
from __future__ import annotations

import argparse
import html
import json
import re
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path
from urllib.parse import quote, urljoin

BASE = "https://nongsandalatlamdong.vn/homepages/"
UA = "Mozilla/5.0 (do-an-ocop-lamdong; thu thap du lieu cong khai)"
OUT = Path(__file__).resolve().parent.parent / "data" / "ocop" / "nongsan_lamdong_raw.json"


class Fetcher:
    def __init__(self, cache: Path | None, delay: float) -> None:
        self.cache = cache
        self.delay = delay
        if cache:
            cache.mkdir(parents=True, exist_ok=True)

    def get(self, url: str) -> str:
        key = re.sub(r"[^A-Za-z0-9]+", "_", url.replace(BASE, ""))[:150] + ".html"
        path = self.cache / key if self.cache else None
        if path and path.exists():
            return path.read_text(encoding="utf-8")
        last: Exception | None = None
        for attempt in range(4):
            try:
                time.sleep(self.delay)
                req = urllib.request.Request(quote(url, safe=":/?=&%"), headers={"User-Agent": UA})
                with urllib.request.urlopen(req, timeout=40) as resp:
                    text = resp.read().decode("utf-8", errors="replace")
                if path:
                    path.write_text(text, encoding="utf-8")
                return text
            except (urllib.error.URLError, TimeoutError) as exc:  # noqa: PERF203
                last = exc
                time.sleep(1.5 * (attempt + 1))
        raise RuntimeError(f"Không tải được {url}: {last}")


def clean(text: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", text))).strip()


def abs_url(path: str, page_url: str) -> str:
    return urljoin(page_url, path.replace("\\", "/"))


def parse_items(page: str, page_url: str) -> list[dict]:
    """Các thẻ sản phẩm trong trang danh sách (ProductOCOP / ProductList)."""
    items = []
    for block in page.split("<div class='product-item'>")[1:]:
        pid = re.search(r"ProductDetail\.aspx\?idProduct=(\d+)", block)
        if not pid:
            continue
        name = re.search(r"<div><a style='color:black'[^>]*>(.*?)</a></div>", block, re.S)
        star = re.search(r"OCOP (\d) sao", block)
        price = re.search(r"<div style='color:red'>([^<]*)</div>", block)
        saler = re.search(r"SalerDetail\.aspx\?idSaler=(\d+)'>(.*?)</a>", block, re.S)
        img = re.search(r"<img src='([^']+)' class='img-responsive' style='height:200px'", block)
        region = re.search(r"fa-street-view'></i>\s*([^<]*)<", block)
        items.append({
            "id": int(pid.group(1)),
            "name": clean(name.group(1)) if name else "",
            "star": int(star.group(1)) if star else None,
            "price_text": clean(price.group(1)) if price else "",
            "region": clean(region.group(1)) if region else "",
            "saler_id": int(saler.group(1)) if saler else None,
            "saler_name": clean(saler.group(2)) if saler else "",
            "image": abs_url(img.group(1), page_url) if img else None,
        })
    return items


def last_page(page: str) -> int:
    nums = [int(n) for n in re.findall(r"page=(\d+)", page)]
    return max(nums) if nums else 1


def crawl_listing(fetcher: Fetcher, base_url: str) -> list[dict]:
    first_url = base_url
    first = fetcher.get(first_url)
    items = parse_items(first, first_url)
    # Phân trang hiển thị cửa sổ trượt: đi tới khi hết sản phẩm mới.
    seen = {i["id"] for i in items}
    page_no = 2
    while True:
        url = f"{base_url}&page={page_no}"
        got = parse_items(fetcher.get(url), url)
        new = [i for i in got if i["id"] not in seen]
        if not new:
            break
        seen.update(i["id"] for i in new)
        items.extend(new)
        page_no += 1
        if page_no > 400:
            raise RuntimeError(f"Phân trang bất thường: {base_url}")
    return items


def parse_saler(page: str, page_url: str) -> dict:
    info = re.search(r"<div class='col-md-9 sale-product'>\s*<div class='product-item'>(.*?)</div>", page, re.S)
    text = info.group(1) if info else ""
    def field(label: str) -> str | None:
        m = re.search(label + r":\s*(.*?)(?:<br|$)", text, re.S)
        value = clean(m.group(1)) if m else ""
        return value or None
    name = re.search(r"<h2><a[^>]*><b>(.*?)</b>", text, re.S)
    # Tọa độ đơn vị tự đánh dấu trên bản đồ; (0, 0) nghĩa là chưa nhập.
    point = re.search(r"google\.maps\.LatLng\(\s*(-?[\d.]+)\s*,\s*(-?[\d.]+)\s*\)", page)
    latitude, longitude = (float(point.group(1)), float(point.group(2))) if point else (0.0, 0.0)
    has_point = bool(point) and not (latitude == 0 and longitude == 0)
    return {
        "name": clean(name.group(1)) if name else None,
        "address": field("Địa chỉ"),
        "website": field("Website"),
        "latitude": round(latitude, 6) if has_point else None,
        "longitude": round(longitude, 6) if has_point else None,
    }


def parse_detail(page: str, page_url: str) -> dict:
    imgs = []
    for src in re.findall(r"<img src='([^']*SalerPages/Images/[^']+|[^']*pages/Product/Images/[^']+)'", page):
        url = abs_url(src, page_url)
        if url not in imgs:
            imgs.append(url)
    posted = re.search(r"Ngày đăng:\s*(\d+)/(\d+)/(\d{4})", page)
    stock = re.search(r"Tình trạng:\s*([^<]*)<", page)
    return {
        "images": imgs,
        "posted_at": f"{posted.group(3)}-{int(posted.group(1)):02d}-{int(posted.group(2)):02d}" if posted else None,
        "stock": clean(stock.group(1)) if stock else None,
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", type=Path, default=None, help="thư mục lưu HTML đã tải")
    ap.add_argument("--delay", type=float, default=0.2)
    ap.add_argument("--workers", type=int, default=4)
    args = ap.parse_args()
    fetcher = Fetcher(args.cache, args.delay)

    home = fetcher.get(BASE + "pProduct/ProductOCOP.aspx?idRegion=1")
    regions = {int(i): clean(n) for i, n in re.findall(r"ProductOCOP\.aspx\?idRegion=(\d+)'>(.*?)</a></b></h3>", home, re.S)}
    categories = {int(i): clean(n) for i, n in re.findall(r"ProductList\.aspx\?idProductCategory=(\d+)'>(.*?)</a>", home, re.S)}
    print(f"{len(regions)} khu vực, {len(categories)} danh mục", file=sys.stderr)

    def region_job(rid: int) -> list[dict]:
        return crawl_listing(fetcher, f"{BASE}pProduct/ProductOCOP.aspx?idRegion={rid}")

    def category_job(cid: int) -> list[dict]:
        return crawl_listing(fetcher, f"{BASE}pProduct/ProductList.aspx?idProductCategory={cid}")

    with ThreadPoolExecutor(args.workers) as pool:
        region_results = dict(zip(regions, pool.map(region_job, regions)))
        category_results = dict(zip(categories, pool.map(category_job, categories)))

    products: dict[int, dict] = {}
    for rid, items in region_results.items():
        for item in items:
            current = products.setdefault(item["id"], {**item, "region_ids": []})
            current["region_ids"].append(rid)
    category_of: dict[int, list[str]] = {}
    for cid, items in category_results.items():
        for item in items:
            category_of.setdefault(item["id"], []).append(categories[cid])
    for pid, product in products.items():
        product["site_categories"] = category_of.get(pid, [])
    print(f"{len(products)} sản phẩm trong danh mục OCOP theo khu vực", file=sys.stderr)

    saler_ids = sorted({p["saler_id"] for p in products.values() if p["saler_id"]})

    def saler_job(sid: int) -> dict:
        url = f"{BASE}pSaler/SalerDetail.aspx?idSaler={sid}"
        return {"id": sid, "url": url, **parse_saler(fetcher.get(url), url)}

    def detail_job(pid: int) -> dict:
        url = f"{BASE}pProduct/ProductDetail.aspx?idProduct={pid}"
        return {"id": pid, "url": url, **parse_detail(fetcher.get(url), url)}

    with ThreadPoolExecutor(args.workers) as pool:
        salers = {s["id"]: s for s in pool.map(saler_job, saler_ids)}
        details = {d["id"]: d for d in pool.map(detail_job, products)}
    for pid, product in products.items():
        d = details[pid]
        product["detail_url"] = d["url"]
        product["images"] = d["images"] or ([product["image"]] if product["image"] else [])
        product["posted_at"] = d["posted_at"]

    payload = {
        "metadata": {
            "source": "https://nongsandalatlamdong.vn/",
            "retrieved_at": date.today().isoformat(),
            "note": "Không chứa số điện thoại, email, mã số thuế của chủ thể.",
        },
        "regions": regions,
        "categories": categories,
        "salers": [salers[k] for k in sorted(salers)],
        "products": [products[k] for k in sorted(products)],
    }
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"Đã ghi {OUT}: {len(payload['products'])} sản phẩm, {len(salers)} chủ thể", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
