"""Quên mật khẩu, xác nhận email và thư thông báo."""

import re
from collections.abc import Generator
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

import app.services.email as email_service
from app.core.config import get_settings
from app.core.database import Base, get_db
from app.main import app
from app.models.role import Role
from app.models.user import User, UserEmailToken


PASSWORD = "MatKhauAnToan123"


@pytest.fixture
def context(monkeypatch) -> Generator[tuple[TestClient, sessionmaker, list], None, None]:
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    testing_session = sessionmaker(bind=engine, expire_on_commit=False)
    Base.metadata.create_all(engine)
    with testing_session() as session:
        session.add_all(
            [Role(id=1, name="admin", description="a"), Role(id=2, name="subject", description="s"), Role(id=3, name="user", description="u")]
        )
        session.commit()

    def override_get_db() -> Generator[Session, None, None]:
        with testing_session() as session:
            yield session

    outbox: list[tuple[str, str, str]] = []
    monkeypatch.setattr(email_service, "deliver", lambda to, subject, body: outbox.append((to, subject, body)))
    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as client:
        yield client, testing_session, outbox
    app.dependency_overrides.clear()
    Base.metadata.drop_all(engine)


def register(client: TestClient, email: str = "nguoidung@example.com") -> dict:
    response = client.post("/api/v1/auth/register", json={"email": email, "password": PASSWORD, "full_name": "Nguyễn Văn A"})
    assert response.status_code == 201, response.text
    return response.json()


def login(client: TestClient, email: str, password: str = PASSWORD):
    return client.post("/api/v1/auth/login", json={"email": email, "password": password})


def header(client: TestClient, email: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {login(client, email).json()['access_token']}"}


def token_in(body: str) -> str:
    return re.search(r"token=([A-Za-z0-9_-]+)", body).group(1)


def test_register_sends_verification_link_and_verifying_marks_the_account(context) -> None:
    client, _, outbox = context
    created = register(client)

    assert created["email_verified"] is False and created["email_notifications"] is True
    to, subject, body = outbox[-1]
    assert to == "nguoidung@example.com" and "Xác nhận email" in subject
    assert f"{get_settings().frontend_base_url}/xac-nhan-email?token=" in body

    token = token_in(body)
    assert client.post("/api/v1/auth/verify-email", json={"token": token}).status_code == 200
    again = client.post("/api/v1/auth/verify-email", json={"token": token})
    assert again.status_code == 400 and again.json()["code"] == "INVALID_OR_EXPIRED_TOKEN"
    assert client.get("/api/v1/auth/me", headers=header(client, "nguoidung@example.com")).json()["email_verified"] is True


def test_forgot_password_does_not_reveal_which_emails_exist(context) -> None:
    client, _, outbox = context
    register(client)
    outbox.clear()

    known = client.post("/api/v1/auth/forgot-password", json={"email": "NguoiDung@Example.com"})
    unknown = client.post("/api/v1/auth/forgot-password", json={"email": "khongco@example.com"})

    assert known.status_code == unknown.status_code == 202
    assert known.json() == unknown.json()
    assert [item[0] for item in outbox] == ["nguoidung@example.com"]


def test_reset_password_changes_it_once_and_verifies_the_email(context) -> None:
    client, _, outbox = context
    register(client)
    client.post("/api/v1/auth/forgot-password", json={"email": "nguoidung@example.com"})
    token = token_in(outbox[-1][2])

    done = client.post("/api/v1/auth/reset-password", json={"token": token, "new_password": "MatKhauMoi456"})

    assert done.status_code == 200
    assert login(client, "nguoidung@example.com").status_code == 401
    signed_in = login(client, "nguoidung@example.com", "MatKhauMoi456")
    assert signed_in.status_code == 200
    me = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {signed_in.json()['access_token']}"})
    assert me.json()["email_verified"] is True
    assert "vừa được thay đổi" in outbox[-1][1]
    reused = client.post("/api/v1/auth/reset-password", json={"token": token, "new_password": "MatKhauKhac789"})
    assert reused.status_code == 400


def test_expired_and_superseded_reset_links_are_rejected(context) -> None:
    client, testing_session, outbox = context
    register(client)
    client.post("/api/v1/auth/forgot-password", json={"email": "nguoidung@example.com"})
    first = token_in(outbox[-1][2])
    client.post("/api/v1/auth/forgot-password", json={"email": "nguoidung@example.com"})
    second = token_in(outbox[-1][2])

    assert client.post("/api/v1/auth/reset-password", json={"token": first, "new_password": "MatKhauMoi456"}).status_code == 400
    with testing_session() as session:
        for row in session.scalars(select(UserEmailToken).where(UserEmailToken.purpose == "reset_password")):
            row.expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
        session.commit()
    expired = client.post("/api/v1/auth/reset-password", json={"token": second, "new_password": "MatKhauMoi456"})
    assert expired.status_code == 400
    assert login(client, "nguoidung@example.com").status_code == 200


def test_changing_or_resetting_the_password_revokes_older_sessions(context) -> None:
    client, _, outbox = context
    register(client)
    other_device = header(client, "nguoidung@example.com")
    this_device = header(client, "nguoidung@example.com")

    changed = client.post(
        "/api/v1/auth/change-password",
        headers=this_device,
        json={"current_password": PASSWORD, "new_password": "MatKhauMoi456"},
    )

    assert changed.status_code == 204
    assert client.get("/api/v1/auth/me", headers=other_device).status_code == 401
    assert client.get("/api/v1/auth/me", headers=this_device).status_code == 401
    renewed = {"Authorization": f"Bearer {changed.headers['x-access-token']}"}
    assert client.get("/api/v1/auth/me", headers=renewed).status_code == 200

    client.post("/api/v1/auth/forgot-password", json={"email": "nguoidung@example.com"})
    client.post("/api/v1/auth/reset-password", json={"token": token_in(outbox[-1][2]), "new_password": "MatKhauKhac789"})
    assert client.get("/api/v1/auth/me", headers=renewed).status_code == 401


def test_only_token_hashes_are_stored(context) -> None:
    client, testing_session, outbox = context
    register(client)
    raw = token_in(outbox[-1][2])

    with testing_session() as session:
        stored = session.scalars(select(UserEmailToken)).all()

    assert stored and all(row.token_hash != raw and len(row.token_hash) == 64 for row in stored)


def test_locked_and_technical_accounts_get_no_reset_link(context) -> None:
    client, testing_session, outbox = context
    register(client)
    with testing_session() as session:
        session.scalar(select(User)).is_active = False
        session.add(User(role_id=3, email="nongsan-saler-1@local.invalid", hashed_password="x", full_name="Kỹ thuật"))
        session.commit()
    outbox.clear()

    assert client.post("/api/v1/auth/forgot-password", json={"email": "nguoidung@example.com"}).status_code == 202
    assert outbox == []
    assert email_service.is_deliverable("nongsan-saler-1@local.invalid") is False


def test_too_many_requests_for_one_email_are_refused(context) -> None:
    client, _, _ = context
    for _ in range(3):
        assert client.post("/api/v1/auth/forgot-password", json={"email": "a@example.com"}).status_code == 202

    blocked = client.post("/api/v1/auth/forgot-password", json={"email": "a@example.com"})

    assert blocked.status_code == 429
    assert blocked.json()["code"] == "TOO_MANY_EMAIL_REQUESTS"


def test_resend_verification_needs_login_and_stops_after_verifying(context) -> None:
    client, _, outbox = context
    register(client)
    assert client.post("/api/v1/auth/resend-verification").status_code == 401
    auth = header(client, "nguoidung@example.com")
    outbox.clear()

    assert client.post("/api/v1/auth/resend-verification", headers=auth).status_code == 202
    client.post("/api/v1/auth/verify-email", json={"token": token_in(outbox[-1][2])})
    outbox.clear()
    done = client.post("/api/v1/auth/resend-verification", headers=auth)

    assert "đã được xác nhận" in done.json()["message"]
    assert outbox == []


def test_changing_password_sends_a_notice(context) -> None:
    client, _, outbox = context
    register(client)
    outbox.clear()

    response = client.post(
        "/api/v1/auth/change-password",
        headers=header(client, "nguoidung@example.com"),
        json={"current_password": PASSWORD, "new_password": "MatKhauMoi456"},
    )

    assert response.status_code == 204
    assert "vừa được thay đổi" in outbox[-1][1]


@pytest.mark.parametrize(("verify", "notifications", "expected"), [(True, True, 1), (False, True, 0), (True, False, 0)])
def test_moderation_result_is_emailed_only_to_verified_users_who_want_it(context, verify, notifications, expected) -> None:
    client, testing_session, outbox = context
    register(client)
    if verify:
        client.post("/api/v1/auth/verify-email", json={"token": token_in(outbox[-1][2])})
    auth = header(client, "nguoidung@example.com")
    assert client.patch("/api/v1/auth/me", headers=auth, json={"email_notifications": notifications}).status_code == 200
    created = client.post(
        "/api/v1/subject-applications",
        headers=auth,
        json={
            "name": "Hợp tác xã Mẫu", "type": "cooperative", "tax_code": "HTX-9", "representative": "Nguyễn Văn A",
            "phone": "0912345678", "email": "htx@example.com", "address": "Phường 8, Đà Lạt", "district": "Đà Lạt",
        },
    )
    assert created.status_code == 201, created.text
    register(client, "quantri@example.com")
    with testing_session() as session:
        session.scalar(select(User).where(User.email == "quantri@example.com")).role_id = 1
        session.commit()
    outbox.clear()

    decided = client.patch(
        f"/api/v1/admin/subject-applications/{created.json()['id']}/moderation",
        headers=header(client, "quantri@example.com"),
        json={"status": "approved", "note": "Hợp lệ."},
    )

    assert decided.status_code == 200
    notices = [item for item in outbox if "hồ sơ chủ thể" in item[1].lower()]
    assert len(notices) == expected
    if expected:
        assert "đã được duyệt" in notices[0][2] and "/tai-khoan" in notices[0][2]


def test_smtp_delivery_uses_tls_login_and_never_runs_without_configuration(monkeypatch, caplog) -> None:
    sent: list[str] = []

    class FakeSmtp:
        def __init__(self, host, port, timeout=None) -> None:
            sent.append(f"connect {host}:{port}")

        def __enter__(self):
            return self

        def __exit__(self, *args) -> None:
            return None

        def starttls(self, context=None) -> None:
            sent.append("tls")

        def login(self, user, password) -> None:
            sent.append(f"login {user}")

        def send_message(self, message) -> None:
            sent.append(f"send {message['To']} | {message['Subject']}")

    monkeypatch.setattr(email_service.smtplib, "SMTP", FakeSmtp)
    settings = get_settings()
    monkeypatch.setattr(settings, "smtp_host", "")
    email_service.deliver("a@example.com", "Tiêu đề", "Nội dung bí mật token=abc")
    assert sent == [] and "bí mật" not in caplog.text

    monkeypatch.setattr(settings, "smtp_host", "smtp.example.com")
    monkeypatch.setattr(settings, "smtp_from", "ocop@example.com")
    monkeypatch.setattr(settings, "smtp_username", "ocop")
    email_service.deliver("a@example.com", "Tiêu đề\r\nBcc: x@example.com", "Nội dung")

    assert sent == ["connect smtp.example.com:587", "tls", "login ocop", "send a@example.com | Tiêu đề Bcc: x@example.com"]
