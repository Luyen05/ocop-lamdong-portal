"""Tìm kiếm không phân biệt dấu và hoa thường, ký tự đại diện được hiểu theo nghĩa đen."""

from sqlalchemy import Column, Integer, String, create_engine, select
from sqlalchemy.dialects import postgresql
from sqlalchemy.orm import Session, declarative_base

from app.core.search import contains_pattern, matches, strip_accents


Base = declarative_base()


class Item(Base):
    __tablename__ = "items"
    id = Column(Integer, primary_key=True)
    name = Column(String)


def search(term: str) -> list[str]:
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        session.add_all([Item(name=n) for n in ["Dâu tây Đà Lạt", "Trà Ô long", "Mật ong 100%", "Mật ong 1000", None]])
        session.commit()
        return sorted(session.scalars(select(Item.name).where(matches(Item.name, contains_pattern(term)))))


def test_search_ignores_accents_and_case() -> None:
    assert search("dau tay") == ["Dâu tây Đà Lạt"]
    assert search("DÂU TÂY") == ["Dâu tây Đà Lạt"]
    assert search("da lat") == ["Dâu tây Đà Lạt"]
    assert search("tra o long") == ["Trà Ô long"]


def test_wildcards_are_literal() -> None:
    assert search("100%") == ["Mật ong 100%"]
    assert search("_") == []


def test_postgresql_uses_unaccent_on_both_sides() -> None:
    sql = str(matches(Item.name, "%dau%").compile(dialect=postgresql.dialect()))

    assert sql.count("unaccent(") == 2 and "ILIKE" in sql


def test_strip_accents_handles_d_and_empty() -> None:
    assert strip_accents("Đường Đỏ") == "Duong Do"
    assert strip_accents(None) is None
