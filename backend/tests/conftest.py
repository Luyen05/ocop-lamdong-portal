import os

import pytest

# Test phải cho cùng kết quả trên CI và trong container dev: bỏ các biến cấu hình mà .env của máy đưa vào
# (khóa Cloudinary, khóa JWT, đăng nhập mạng xã hội, email) trước khi ứng dụng đọc cấu hình.
for _name in list(os.environ):
    if _name.startswith(("CLOUDINARY_", "GOOGLE_", "FACEBOOK_", "SMTP_", "EMAIL_", "JWT_")):
        del os.environ[_name]
os.environ["IMAGE_STORAGE"] = "local"

from app.core.rate_limit import reset_rate_limits  # noqa: E402


@pytest.fixture(autouse=True)
def _reset_password_attempts():
    """Bộ đếm nhập sai mật khẩu dùng chung cả tiến trình; xóa trước và sau mỗi test để test không ảnh hưởng nhau."""

    reset_rate_limits()
    yield
    reset_rate_limits()
