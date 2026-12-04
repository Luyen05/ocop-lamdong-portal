"""Mã một lần gửi qua email: chỉ lưu SHA-256, có hạn, dùng một lần; cấp mã mới thì mã cũ cùng loại hết hiệu lực."""

from __future__ import annotations

import hashlib
import secrets
from datetime import datetime, timedelta, timezone

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.models.user import User, UserEmailToken


VERIFY_EMAIL = "verify_email"
RESET_PASSWORD = "reset_password"
LIFETIMES = {VERIFY_EMAIL: timedelta(hours=48), RESET_PASSWORD: timedelta(minutes=30)}


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def hash_token(raw: str) -> str:
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def revoke_tokens(db: Session, user_id: int, purpose: str | None = None) -> None:
    statement = update(UserEmailToken).where(UserEmailToken.user_id == user_id, UserEmailToken.used_at.is_(None))
    if purpose:
        statement = statement.where(UserEmailToken.purpose == purpose)
    db.execute(statement.values(used_at=now_utc()))


def issue_token(db: Session, user: User, purpose: str) -> str:
    """Cấp mã mới (người gọi commit). Trả về mã gốc để đưa vào đường dẫn trong thư."""

    revoke_tokens(db, user.id, purpose)
    raw = secrets.token_urlsafe(32)
    db.add(
        UserEmailToken(
            user_id=user.id,
            purpose=purpose,
            token_hash=hash_token(raw),
            expires_at=now_utc() + LIFETIMES[purpose],
        )
    )
    return raw


def consume_token(db: Session, raw: str, purpose: str) -> User | None:
    """Đánh dấu đã dùng và trả về người dùng; None nếu mã sai, đã dùng hoặc hết hạn (người gọi commit)."""

    token = db.scalar(
        select(UserEmailToken)
        .where(UserEmailToken.token_hash == hash_token(raw), UserEmailToken.purpose == purpose)
        .with_for_update()
    )
    if token is None or token.used_at is not None:
        return None
    expires_at = token.expires_at if token.expires_at.tzinfo else token.expires_at.replace(tzinfo=timezone.utc)
    if expires_at <= now_utc():
        return None
    token.used_at = now_utc()
    return db.get(User, token.user_id)
