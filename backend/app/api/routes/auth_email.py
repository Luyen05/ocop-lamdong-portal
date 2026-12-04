"""Quên mật khẩu, đặt lại mật khẩu và xác nhận email."""

from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.dependencies import CurrentUser
from app.core.config import get_settings
from app.core.database import get_db
from app.core.rate_limit import email_requests, password_attempts
from app.core.security import hash_password
from app.models.user import User
from app.schemas.auth import ForgotPasswordRequest, MessageResponse, ResetPasswordRequest, VerifyEmailRequest
from app.schemas.error import ErrorResponse
from app.services.email import (
    is_deliverable,
    password_changed_email,
    password_reset_email,
    queue_email,
    verification_email,
)
from app.services.email_tokens import (
    RESET_PASSWORD,
    VERIFY_EMAIL,
    consume_token,
    issue_token,
    now_utc,
    revoke_tokens,
)


router = APIRouter(prefix="/auth", tags=["Authentication"])

FORGOT_MESSAGE = "Nếu email này có tài khoản, chúng tôi đã gửi hướng dẫn đặt lại mật khẩu. Hãy kiểm tra hộp thư."
RATE_LIMITED = {status.HTTP_429_TOO_MANY_REQUESTS: {"model": ErrorResponse}}


def limit_email_requests(*, email: str, ip: str) -> None:
    """Chống gửi thư hàng loạt: giới hạn số lần yêu cầu theo email và theo địa chỉ IP."""

    retry_after = email_requests.retry_after(email=email, ip=ip)
    if retry_after > 0:
        minutes = max(1, -(-retry_after // 60))
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail={
                "code": "TOO_MANY_EMAIL_REQUESTS",
                "message": f"Bạn đã yêu cầu gửi thư quá nhiều lần. Vui lòng thử lại sau khoảng {minutes} phút.",
                "details": {"retry_after_seconds": retry_after},
            },
            headers={"Retry-After": str(retry_after)},
        )
    email_requests.record_failure(email=email, ip=ip)


def invalid_token() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail={
            "code": "INVALID_OR_EXPIRED_TOKEN",
            "message": "Đường dẫn không hợp lệ, đã dùng hoặc đã hết hạn. Hãy yêu cầu gửi lại.",
            "details": None,
        },
    )


def send_verification(db: Session, background: BackgroundTasks, user: User) -> None:
    token = issue_token(db, user, VERIFY_EMAIL)
    db.commit()
    link = f"{get_settings().frontend_base_url}/xac-nhan-email?token={token}"
    queue_email(background, user.email, *verification_email(user.full_name, link))


@router.post("/forgot-password", response_model=MessageResponse, status_code=status.HTTP_202_ACCEPTED, responses=RATE_LIMITED)
def forgot_password(
    payload: ForgotPasswordRequest,
    request: Request,
    background: BackgroundTasks,
    db: Annotated[Session, Depends(get_db)],
) -> MessageResponse:
    """Luôn trả cùng một thông báo để không lộ email nào đã đăng ký."""

    limit_email_requests(email=payload.email, ip=request.client.host if request.client else "unknown")
    user = db.scalar(select(User).where(func.lower(User.email) == payload.email))
    if user is not None and user.is_active and is_deliverable(user.email):
        token = issue_token(db, user, RESET_PASSWORD)
        db.commit()
        link = f"{get_settings().frontend_base_url}/dat-lai-mat-khau?token={token}"
        queue_email(background, user.email, *password_reset_email(user.full_name, link))
    return MessageResponse(message=FORGOT_MESSAGE)


@router.post("/reset-password", response_model=MessageResponse, responses={400: {"model": ErrorResponse}})
def reset_password(
    payload: ResetPasswordRequest,
    background: BackgroundTasks,
    db: Annotated[Session, Depends(get_db)],
) -> MessageResponse:
    user = consume_token(db, payload.token, RESET_PASSWORD)
    if user is None or not user.is_active:
        db.rollback()
        raise invalid_token()
    user.hashed_password = hash_password(payload.new_password.get_secret_value())
    user.token_version += 1
    # Mở được đường dẫn trong hộp thư chứng minh người dùng sở hữu email.
    user.email_verified_at = user.email_verified_at or now_utc()
    revoke_tokens(db, user.id)
    db.commit()
    password_attempts.record_success(email=user.email)
    queue_email(background, user.email, *password_changed_email(user.full_name))
    return MessageResponse(message="Đã đặt mật khẩu mới. Bạn có thể đăng nhập.")


@router.post("/verify-email", response_model=MessageResponse, responses={400: {"model": ErrorResponse}})
def verify_email(payload: VerifyEmailRequest, db: Annotated[Session, Depends(get_db)]) -> MessageResponse:
    user = consume_token(db, payload.token, VERIFY_EMAIL)
    if user is None:
        db.rollback()
        raise invalid_token()
    user.email_verified_at = user.email_verified_at or now_utc()
    db.commit()
    return MessageResponse(message="Email đã được xác nhận.")


@router.post(
    "/resend-verification",
    response_model=MessageResponse,
    status_code=status.HTTP_202_ACCEPTED,
    responses={401: {"model": ErrorResponse}, **RATE_LIMITED},
)
def resend_verification(
    request: Request,
    background: BackgroundTasks,
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
) -> MessageResponse:
    if current_user.email_verified_at is not None:
        return MessageResponse(message="Email của bạn đã được xác nhận.")
    limit_email_requests(email=current_user.email, ip=request.client.host if request.client else "unknown")
    send_verification(db, background, current_user)
    return MessageResponse(message="Đã gửi thư xác nhận. Hãy kiểm tra hộp thư.")
