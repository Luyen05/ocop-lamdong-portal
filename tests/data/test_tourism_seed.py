from __future__ import annotations

import csv
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CSV_PATH = ROOT / "data" / "tourism" / "diem_du_lich_nong_nghiep_2026.csv"
SEED = ROOT / "database" / "seed_tourism_locations.sql"
MEDIA = ROOT / "database" / "seed_tourism_media.sql"
FREE_LICENSES = {"CC BY 2.0", "CC BY 3.0", "CC BY 4.0", "CC BY-SA 2.0", "CC BY-SA 3.0", "CC BY-SA 4.0", "CC0", "Public domain"}


def csv_rows() -> list[dict[str, str]]:
    with CSV_PATH.open("r", encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def test_seed_has_every_csv_row_and_a_reviewer() -> None:
    seed = SEED.read_text(encoding="utf-8")
    rows = csv_rows()
    for row in rows:
        assert f"'{row['slug']}'" in seed
    assert seed.count("public-reference-admin@local.invalid") == len(rows)
    assert len({row["slug"] for row in rows}) == len(rows)


def test_new_points_cite_an_https_source_and_stay_in_lam_dong() -> None:
    for row in csv_rows():
        assert row["source_url"].startswith("https://")
        assert 10.3 <= float(row["latitude"]) <= 12.95 and 107.0 <= float(row["longitude"]) <= 109.3


def test_media_seed_images_have_free_license_author_and_source_page() -> None:
    media = MEDIA.read_text(encoding="utf-8")
    slugs = {row["slug"] for row in csv_rows()}
    entries = re.findall(r"\('([a-z0-9-]+)',\s*'(https://[^']+)',\s*'(external/[^']+)',.*?'(https://commons\.wikimedia\.org/[^']+)',\s*'([^']+)', '([^']+)'\)", media, re.S)
    assert entries, "không đọc được ảnh nào"
    for slug, image_url, _storage_path, page_url, credit, license_name in entries:
        assert slug in slugs
        assert image_url.startswith("https://upload.wikimedia.org/") and len(image_url) < 500
        assert credit.strip() and license_name in FREE_LICENSES
        assert page_url.startswith("https://commons.wikimedia.org/wiki/File:")


ROUTES = ROOT / "database" / "seed_tuyen_tham_quan.sql"


def test_route_stops_use_known_points_in_order() -> None:
    sql = ROUTES.read_text(encoding="utf-8")
    stops = re.findall(r"\('([a-z0-9-]+)', '([a-z0-9-]+)', (\d+), '", sql)
    known = {row["slug"] for row in csv_rows()}
    by_route: dict[str, list[int]] = {}
    for route, location, position in stops:
        assert location in known, location
        by_route.setdefault(route, []).append(int(position))
    assert len(by_route) == 3
    assert all(positions == list(range(1, len(positions) + 1)) and len(positions) >= 2 for positions in by_route.values())
    # Không tự đặt thời lượng khi chưa có nguồn.
    assert "duration_text" not in sql

