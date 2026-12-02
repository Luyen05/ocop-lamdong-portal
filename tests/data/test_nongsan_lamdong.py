from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "ocop" / "nongsan_lamdong_raw.json"
SEED = ROOT / "database" / "seed_nongsan_lamdong.sql"


def load() -> dict:
    return json.loads(RAW.read_text(encoding="utf-8"))


def test_raw_products_are_ocop_rated_and_linked():
    data = load()
    salers = {s["id"] for s in data["salers"]}
    ids = [p["id"] for p in data["products"]]
    assert len(ids) == len(set(ids)) and len(ids) > 300
    for product in data["products"]:
        assert product["star"] in (3, 4, 5)
        assert product["name"] and product["saler_id"] in salers
        assert product["detail_url"].startswith("https://nongsandalatlamdong.vn/")
        assert product["images"] and all(url.startswith("https://") for url in product["images"])


def test_raw_has_no_personal_contact_fields():
    data = load()
    for saler in data["salers"]:
        assert set(saler) == {"id", "url", "name", "address", "website"}
    text = RAW.read_text(encoding="utf-8")
    assert not re.search(r"[\w.+-]+@[\w-]+\.[\w.]+", text)


def test_seed_matches_raw_and_is_safe_to_rerun():
    seed = SEED.read_text(encoding="utf-8")
    assert "'B1'" in seed and "ON CONFLICT (slug) DO UPDATE" in seed
    assert seed.count("BEGIN;") == 1 and seed.rstrip().endswith("COMMIT;")
    slugs = re.findall(r"'(nongsan-\d+-[a-z0-9-]+)', \d, \d+, '", seed)
    assert len(slugs) == len(set(slugs))
    raw_ids = {p["id"] for p in load()["products"]}
    seed_ids = {int(s.split("-")[1]) for s in slugs}
    assert seed_ids <= raw_ids and len(seed_ids) > 300
    assert not re.search(r"nongsandalatlamdong\.vn/pages/[^']*/Images/[^/']{0,3}'", seed)
    # Tài khoản kỹ thuật bị khóa, không có địa chỉ email thật hay số điện thoại.
    assert "@local.invalid" in seed
    assert not re.search(r"[\w.+-]+@(?!local\.invalid)[\w-]+\.[\w.]+", seed)
