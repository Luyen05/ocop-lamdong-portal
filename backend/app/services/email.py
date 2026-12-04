"""Gửi email (SMTP, dùng thư viện chuẩn) và nội dung các thư của hệ thống.

Cấu hình bằng SMTP_HOST, SMTP_PORT, SMTP_USERNAME, SMTP_PASSWORD, SMTP_FROM (xem docs/CAU_HINH.md).
Chưa cấu hình thì không gửi; khi phát triển có thể đặt EMAIL_LOG_BODY=true để in nội dung thư ra log
(không bật ở môi trường thật vì thư chứa đường dẫn đặt lại mật khẩu).

Thư được gửi sau khi trả phản hồi (BackgroundTasks); lỗi gửi chỉ ghi log, không làm hỏng thao tác chính.
"""

from __future__ import annotations

import logging
import smtplib
import ssl
from email.message import EmailMessage

from fastapi import BackgroundTasks

from app.core.config import get_settings
from app.models.user import User


logger = logging.getLogger(__name__)

SIGNATURE = "Cổng thông tin nông sản OCOP và du lịch nông nghiệp Lâm Đồng"


def email_enabled() -> bool:
    settings = get_settings()
    return bool(settings.smtp_host and settings.smtp_from)


def is_deliverable(address: str) -> bool:
    """Tài khoản kỹ thuật dùng miền .invalid không có hộp thư thật."""

    return "@" in address and not address.rsplit("@", 1)[1].lower().endswith(".invalid")


def one_line(text: str) -> str:
    return " ".join(text.split())


def deliver(to: str, subject: str, body: str) -> None:
    settings = get_settings()
    if not email_enabled():
        if settings.email_log_body:
            logger.warning("[email chưa cấu hình SMTP, in ra log]\nTới: %s\nTiêu đề: %s\n\n%s", to, subject, body)
        else:
            logger.info("Chưa cấu hình SMTP nên bỏ qua email '%s'.", subject)
        return
    message = EmailMessage()
    message["From"] = settings.smtp_from
    message["To"] = to
    message["Subject"] = one_line(subject)
    message.set_content(body)
    context = ssl.create_default_context()
    if settings.smtp_port == 465:
        client: smtplib.SMTP = smtplib.SMTP_SSL(
            settings.smtp_host, settings.smtp_port, timeout=settings.smtp_timeout_seconds, context=context
        )
    else:
        client = smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=settings.smtp_timeout_seconds)
    with client:
        if settings.smtp_port != 465 and settings.smtp_starttls:
            client.starttls(context=context)
        if settings.smtp_username:
            client.login(settings.smtp_username, settings.smtp_password.get_secret_value())
        client.send_message(message)


def safe_deliver(to: str, subject: str, body: str) -> None:
    try:
        deliver(to, subject, body)
    except (OSError, smtplib.SMTPException) as error:
        # Không ghi nội dung thư vào log vì có thể chứa mã đặt lại mật khẩu.
        logger.error("Gửi email '%s' thất bại: %s", subject, type(error).__name__)


def queue_email(background: BackgroundTasks, to: str, subject: str, body: str) -> None:
    if is_deliverable(to):
        background.add_task(safe_deliver, to, subject, f"{body}\n\n--\n{SIGNATURE}\n")


def notify_user(background: BackgroundTasks, user: User, subject: str, body: str) -> None:
    """Thư thông báo: chỉ gửi tới tài khoản đang hoạt động, đã xác nhận email và không tắt thông báo."""

    if not (user.is_active and user.email_notifications and user.email_verified_at):
        return
    settings = get_settings()
    queue_email(
        background,
        user.email,
        subject,
        f"Chào {user.full_name},\n\n{body}\n\nTắt thư thông báo tại: {settings.frontend_base_url}/tai-khoan",
    )


def moderation_message(kind: str, name: str, status: str, note: str | None) -> str:
    """Nội dung thư kết quả duyệt sản phẩm hoặc địa điểm."""

    outcome = {"approved": "đã được duyệt và hiển thị công khai", "needs_revision": "cần được bổ sung", "rejected": "bị từ chối"}.get(status, status)
    message = f'{kind} "{name}" {outcome}.'
    return f"{message}\nGhi chú của quản trị viên: {note}" if note else message


def verification_email(full_name: str, link: str) -> tuple[str, str]:
    return (
        "Xác nhận email tài khoản OCOP Lâm Đồng",
        f"Chào {full_name},\n\nBấm vào đường dẫn sau để xác nhận email của bạn (có hiệu lực 48 giờ):\n{link}\n\n"
        "Nếu bạn không đăng ký tài khoản, hãy bỏ qua thư này.",
    )


def password_reset_email(full_name: str, link: str) -> tuple[str, str]:
    return (
        "Đặt lại mật khẩu tài khoản OCOP Lâm Đồng",
        f"Chào {full_name},\n\nBấm vào đường dẫn sau để đặt mật khẩu mới (có hiệu lực 30 phút, dùng một lần):\n{link}\n\n"
        "Nếu bạn không yêu cầu, hãy bỏ qua thư này; mật khẩu của bạn không đổi.",
    )


def password_changed_email(full_name: str) -> tuple[str, str]:
    return (
        "Mật khẩu tài khoản của bạn vừa được thay đổi",
        f"Chào {full_name},\n\nMật khẩu tài khoản của bạn vừa được thay đổi. "
        "Nếu không phải bạn làm, hãy dùng chức năng quên mật khẩu ngay.",
    )
