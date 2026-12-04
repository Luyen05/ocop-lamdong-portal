"""Kiểm thử tích hợp trên PostgreSQL + PostGIS thật (các test khác chạy trên SQLite).

Chỉ chạy khi đặt OCOP_POSTGIS_TEST_URL trỏ tới một máy chủ PostGIS mà tài khoản được tạo database:

    docker compose exec backend sh -c 'OCOP_POSTGIS_TEST_URL="${DATABASE_URL%/*}/postgres" python -m pytest -q tests/test_postgis_integration.py'

Mỗi lần chạy tạo database tạm ``ocop_it_<ngẫu nhiên>`` từ database/schema.sql rồi xóa; không đụng database khác.
"""

import os
import secrets
from collections.abc import Generator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.orm import Session, sessionmaker

from app.core.database import get_db
from app.main import app


ADMIN_URL = os.environ.get("OCOP_POSTGIS_TEST_URL", "")
SCHEMA = Path(__file__).resolve().parents[2] / "database" / "schema.sql"

pytestmark = pytest.mark.skipif(not ADMIN_URL, reason="đặt OCOP_POSTGIS_TEST_URL để chạy trên PostGIS thật")

# Ba điểm quanh Đà Lạt, cách tâm tìm kiếm (108.45, 11.94) khoảng 1 km, 10 km và 60 km.
POINTS = [("gan", 108.4592, 11.94), ("vua", 108.5420, 11.94), ("xa", 109.0000, 11.94)]


@pytest.fixture(scope="module")
def database() -> Generator[sessionmaker, None, None]:
    name = f"ocop_it_{secrets.token_hex(4)}"
    url = make_url(ADMIN_URL.replace("postgresql://", "postgresql+psycopg://", 1))
    admin = create_engine(url, isolation_level="AUTOCOMMIT")
    with admin.connect() as connection:
        connection.execute(text(f'CREATE DATABASE "{name}"'))
    engine = create_engine(url.set(database=name))
    try:
        raw = engine.raw_connection()
        try:
            raw.cursor().execute(SCHEMA.read_text(encoding="utf-8"))
            raw.commit()
        finally:
            raw.close()
        factory = sessionmaker(bind=engine, expire_on_commit=False)
        with factory() as session:
            seed(session)
        yield factory
    finally:
        engine.dispose()
        with admin.connect() as connection:
            connection.execute(text(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))
        admin.dispose()


def seed(session: Session) -> None:
    session.execute(text(
        "INSERT INTO users (role_id, email, hashed_password, full_name) "
        "SELECT id, 'chuthe@example.com', 'x', 'Chủ thể' FROM roles WHERE name = 'subject'"
    ))
    session.execute(text(
        "INSERT INTO subjects (user_id, name, type, representative, phone, address, district, status, reviewed_by, reviewed_at) "
        "SELECT id, 'HTX Kiểm thử', 'cooperative', 'A', '0000000000', 'Đà Lạt', 'Đà Lạt', 'approved', id, now() "
        "FROM users WHERE email = 'chuthe@example.com'"
    ))
    session.execute(text("INSERT INTO categories (name, slug) VALUES ('Thực phẩm', 'thuc-pham') ON CONFLICT DO NOTHING"))
    session.execute(text(
        "INSERT INTO ocop_products (subject_id, category_id, name, slug, star, description, status, submitted_at, reviewed_by, "
        "reviewed_at, cert_code, cert_issued_at, cert_expires_at, issuing_authority) "
        "SELECT s.id, c.id, 'Dâu tây Đà Lạt', 'dau-tay-da-lat', 4, 'Mô tả', 'approved', now(), s.user_id, now(), "
        "'QD-IT-1', CURRENT_DATE - 10, CURRENT_DATE + 365, 'UBND tỉnh' "
        "FROM subjects s CROSS JOIN categories c WHERE c.slug = 'thuc-pham'"
    ))
    for slug, longitude, latitude in POINTS:
        session.execute(
            text(
                "INSERT INTO tourism_locations (name, slug, type, district, address, geom, status, reviewed_by, reviewed_at) "
                "SELECT :slug, :slug, 'fruit_garden', 'Đà Lạt', 'Đà Lạt', ST_SetSRID(ST_MakePoint(:lng, :lat), 4326), "
                "'approved', id, now() FROM users WHERE email = 'chuthe@example.com'"
            ),
            {"slug": slug, "lng": longitude, "lat": latitude},
        )
    session.commit()


@pytest.fixture
def client(database: sessionmaker) -> Generator[TestClient, None, None]:
    def override_get_db() -> Generator[Session, None, None]:
        with database() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def test_nearby_orders_by_real_distance_within_the_radius(client: TestClient) -> None:
    response = client.get("/api/v1/map/nearby", params={"latitude": 11.94, "longitude": 108.45, "radius_km": 20})

    assert response.status_code == 200, response.text
    items = response.json()["items"]
    assert [item["slug"] for item in items] == ["gan", "vua"]
    # 0,0092 độ kinh ở vĩ độ 11,94 là khoảng 1 km: khoảng cách trả về phải tính bằng mét.
    assert 950 < items[0]["distance_m"] < 1050


def test_product_search_ignores_vietnamese_accents(client: TestClient) -> None:
    response = client.get("/api/v1/products", params={"search": "dau tay"})

    assert response.status_code == 200, response.text
    assert [item["slug"] for item in response.json()["items"]] == ["dau-tay-da-lat"]


def test_featured_order_runs_on_postgresql(client: TestClient) -> None:
    response = client.get("/api/v1/products", params={"sort": "featured"})

    assert response.status_code == 200, response.text
    assert response.json()["items"][0]["verification"] == "certificate"


def test_distance_query_can_use_the_geography_index(database: sessionmaker) -> None:
    with database() as session:
        session.execute(text("SET LOCAL enable_seqscan = off"))
        plan = "\n".join(
            row[0]
            for row in session.execute(text(
                "EXPLAIN SELECT id FROM tourism_locations "
                "WHERE ST_DWithin((geom)::geography, ST_SetSRID(ST_MakePoint(108.45, 11.94), 4326)::geography, 20000)"
            ))
        )

    assert "idx_tourism_locations_geography" in plan, plan


def test_database_rejects_a_second_primary_image(database: sessionmaker) -> None:
    insert = text(
        "INSERT INTO product_images (product_id, storage_path, image_url, is_primary) "
        "SELECT id, :path, 'https://example.com/a.jpg', TRUE FROM ocop_products WHERE slug = 'dau-tay-da-lat'"
    )
    with database() as session:
        session.execute(insert, {"path": "it/1.jpg"})
        with pytest.raises(IntegrityError):
            session.execute(insert, {"path": "it/2.jpg"})
        session.rollback()


def test_database_rejects_an_approved_location_without_position(database: sessionmaker) -> None:
    with database() as session:
        with pytest.raises(IntegrityError):
            session.execute(text("UPDATE tourism_locations SET geom = NULL WHERE slug = 'gan'"))
        session.rollback()


def test_row_lock_blocks_a_second_moderator(database: sessionmaker) -> None:
    lock = text("SELECT id FROM ocop_products WHERE slug = 'dau-tay-da-lat' FOR UPDATE")
    with database() as first, database() as second:
        first.execute(lock)
        second.execute(text("SET LOCAL lock_timeout = '300ms'"))
        with pytest.raises(OperationalError):
            second.execute(lock)
        second.rollback()
        first.rollback()
