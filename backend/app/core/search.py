"""Tìm kiếm chứa chuỗi: không phân biệt hoa thường và dấu tiếng Việt, an toàn với ký tự đại diện.

"dau tay" tìm được "Dâu tây". PostgreSQL dùng extension ``unaccent`` (migration 018); SQLite (kiểm thử)
dùng hàm cùng tên được đăng ký khi mở kết nối.
"""

from __future__ import annotations

import sqlite3
import unicodedata

from sqlalchemy import String, event, literal
from sqlalchemy.engine import Engine
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.sql.elements import ColumnElement
from sqlalchemy.sql.functions import GenericFunction

# Ký tự thoát dùng chung cho mọi câu ILIKE ... ESCAPE '\'.
LIKE_ESCAPE = "\\"


def escape_like(value: str) -> str:
    """Thoát `\\`, `%`, `_` để "50%" hay "a_b" không bị hiểu là ký tự đại diện."""

    return (
        value.replace(LIKE_ESCAPE, LIKE_ESCAPE * 2)
        .replace("%", f"{LIKE_ESCAPE}%")
        .replace("_", f"{LIKE_ESCAPE}_")
    )


def contains_pattern(value: str) -> str:
    return f"%{escape_like(value.strip())}%"


def strip_accents(value: str | None) -> str | None:
    """Bỏ dấu, đổi đ → d (giống quy tắc mặc định của unaccent với tiếng Việt)."""

    if value is None:
        return None
    decomposed = unicodedata.normalize("NFD", value.replace("đ", "d").replace("Đ", "D"))
    return "".join(char for char in decomposed if unicodedata.category(char) != "Mn")


class fold_accents(GenericFunction):
    type = String()
    name = "fold_accents"
    inherit_cache = True


@compiles(fold_accents)
def _compile_fold_accents(element, compiler, **kw):  # type: ignore[no-untyped-def]
    return f"unaccent({compiler.process(element.clauses, **kw)})"


@compiles(fold_accents, "sqlite")
def _compile_fold_accents_sqlite(element, compiler, **kw):  # type: ignore[no-untyped-def]
    return f"ocop_unaccent({compiler.process(element.clauses, **kw)})"


@event.listens_for(Engine, "connect")
def _register_sqlite_unaccent(dbapi_connection, _record) -> None:  # type: ignore[no-untyped-def]
    if isinstance(dbapi_connection, sqlite3.Connection):
        dbapi_connection.create_function("ocop_unaccent", 1, strip_accents, deterministic=True)


def matches(column, pattern: str) -> ColumnElement[bool]:
    """`column` chứa chuỗi trong `pattern` (kết quả của contains_pattern), bỏ qua dấu và hoa thường."""

    return fold_accents(column).ilike(fold_accents(literal(pattern, String())), escape=LIKE_ESCAPE)


def ilike_contains(column, value: str) -> ColumnElement[bool]:
    """Như `matches` nhưng nhận thẳng chuỗi người dùng gõ."""

    return matches(column, contains_pattern(value))
