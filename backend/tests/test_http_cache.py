from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.http_cache import PublicCacheMiddleware, is_cacheable_path


def make_client(max_age: int = 60) -> TestClient:
    app = FastAPI()
    app.add_middleware(PublicCacheMiddleware, api_prefix="/api/v1", max_age_seconds=max_age)
    calls = {"views": 0}

    @app.get("/api/v1/categories")
    def categories() -> dict:
        return {"items": ["a"]}

    @app.get("/api/v1/products")
    def products() -> dict:
        return {"items": [1, 2]}

    @app.get("/api/v1/products/{slug}")
    def product_detail(slug: str) -> dict:
        calls["views"] += 1
        return {"slug": slug, "views": calls["views"]}

    @app.get("/api/v1/admin/products")
    def admin_products() -> dict:
        return {"items": []}

    @app.get("/api/v1/categories-missing")
    def missing() -> dict:
        return {}

    @app.post("/api/v1/categories")
    def create_category() -> dict:
        return {"ok": True}

    return TestClient(app)


def test_public_list_gets_cache_headers_and_etag() -> None:
    response = make_client().get("/api/v1/categories")

    assert response.status_code == 200
    assert response.json() == {"items": ["a"]}
    assert response.headers["cache-control"].startswith("public, max-age=60")
    assert response.headers["etag"].startswith('"')


def test_matching_etag_returns_304_without_body() -> None:
    client = make_client()
    first = client.get("/api/v1/products")
    again = client.get("/api/v1/products", headers={"If-None-Match": first.headers["etag"]})
    other = client.get("/api/v1/products", headers={"If-None-Match": '"khac"'})

    assert again.status_code == 304
    assert again.content == b""
    assert again.headers["etag"] == first.headers["etag"]
    assert again.headers["cache-control"] == first.headers["cache-control"]
    assert other.status_code == 200


def test_weak_and_wildcard_if_none_match_are_accepted() -> None:
    client = make_client()
    etag = client.get("/api/v1/products").headers["etag"]

    assert client.get("/api/v1/products", headers={"If-None-Match": f"W/{etag}"}).status_code == 304
    assert client.get("/api/v1/products", headers={"If-None-Match": "*"}).status_code == 304


def test_detail_admin_and_unknown_paths_are_not_cached() -> None:
    client = make_client()
    detail_first = client.get("/api/v1/products/tra-xanh")
    detail_second = client.get("/api/v1/products/tra-xanh")

    assert "cache-control" not in detail_first.headers
    assert "etag" not in detail_first.headers
    assert detail_second.json()["views"] == 2  # mỗi lần mở trang chi tiết vẫn tăng lượt xem
    assert "cache-control" not in client.get("/api/v1/admin/products").headers
    assert "cache-control" not in client.get("/api/v1/categories-missing").headers


def test_authenticated_and_non_get_requests_are_not_cached() -> None:
    client = make_client()

    assert "cache-control" not in client.get("/api/v1/categories", headers={"Authorization": "Bearer x"}).headers
    assert "cache-control" not in client.post("/api/v1/categories").headers


def test_zero_seconds_disables_caching() -> None:
    assert "cache-control" not in make_client(0).get("/api/v1/categories").headers


def test_cacheable_path_whitelist() -> None:
    cacheable = [
        "/api/v1/categories", "/api/v1/categories/do-uong", "/api/v1/products", "/api/v1/products/filter-options",
        "/api/v1/products/tra-xanh/locations", "/api/v1/locations", "/api/v1/locations/filter-options",
        "/api/v1/map/locations", "/api/v1/news", "/api/v1/tours", "/api/v1/tours/tuyen-1", "/api/v1/subjects/12",
    ]
    not_cacheable = [
        "/api/v1/products/tra-xanh", "/api/v1/locations/doi-che", "/api/v1/map/route", "/api/v1/map/nearby",
        "/api/v1/auth/me", "/api/v1/reviews/me", "/api/v1/admin/categories", "/api/v1/subject/products",
        "/health", "/uploads/products/1/a.jpg",
    ]
    assert all(is_cacheable_path(path, "/api/v1") for path in cacheable)
    assert not any(is_cacheable_path(path, "/api/v1") for path in not_cacheable)
