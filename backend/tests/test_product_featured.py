"""Mức xác minh trong danh sách và thứ tự "gợi ý": sản phẩm có mô tả thật lên trước, xen kẽ các chủ thể."""

from datetime import date, timedelta
from types import SimpleNamespace

from sqlalchemy.dialects import postgresql

from app.api.routes.products import featured_order, verification_of


def product(**values):
    base = {"cert_code": None, "cert_issued_at": None, "cert_expires_at": None, "issuing_authority": None, "source_links": []}
    return SimpleNamespace(**{**base, **values})


def link(level: str, role: str = "recognition"):
    return SimpleNamespace(verification_level=level, evidence_role=role)


def test_current_certificate_wins_over_sources() -> None:
    item = product(
        cert_code="QD-1", cert_issued_at=date(2025, 1, 1), cert_expires_at=date.today() + timedelta(days=30),
        issuing_authority="UBND", source_links=[link("B1")],
    )

    assert verification_of(item) == "certificate"


def test_expired_certificate_falls_back_to_the_source_level() -> None:
    expired = {"cert_code": "QD-1", "cert_issued_at": date(2020, 1, 1), "cert_expires_at": date(2023, 1, 1), "issuing_authority": "UBND"}

    assert verification_of(product(**expired, source_links=[link("A")])) == "decision"
    assert verification_of(product(**expired, source_links=[link("B1")])) == "public_source"
    assert verification_of(product(source_links=[link("A", role="identity")])) == "public_source"


def test_featured_order_ranks_real_descriptions_first_and_rotates_subjects() -> None:
    sql = " ".join(str(column.compile(dialect=postgresql.dialect())) for column in featured_order())

    assert "row_number() OVER (PARTITION BY ocop_products.subject_id" in sql
    assert "CASE WHEN" in sql
