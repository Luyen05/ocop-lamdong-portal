"""Header cache (Cache-Control, ETag) cho các API công khai chỉ đọc.

Trình duyệt dùng lại phản hồi trong ``max-age`` giây mà không gọi lại máy chủ; hết hạn thì gửi
``If-None-Match`` và nhận 304 (không kèm nội dung) nếu dữ liệu không đổi.

Chỉ áp dụng cho danh sách và tổng hợp công khai. KHÔNG áp dụng cho:

- trang chi tiết sản phẩm và điểm du lịch (mỗi lần mở tăng lượt xem, nội dung thay đổi theo từng lần gọi);
- yêu cầu có header Authorization (dữ liệu có thể khác theo người dùng);
- mọi đường dẫn không nằm trong danh sách trắng (quản trị, chủ thể, tài khoản, đánh giá, chỉ đường, ảnh tải lên).
"""

from __future__ import annotations

import hashlib
import re

from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import Response


# Đường dẫn công khai, đã bỏ tiền tố API (ví dụ /api/v1).
CACHEABLE_PATH = re.compile(
    r"^/(?:"
    r"categories(?:/[^/]+)?"
    r"|products(?:/filter-options|/[^/]+/locations)?"
    r"|locations/filter-options|locations"
    r"|map/locations"
    r"|news"
    r"|tours(?:/[^/]+)?"
    r"|subjects/\d+"
    r")$"
)

# "/products/<slug>" và "/locations/<slug>" là trang chi tiết (tăng lượt xem), nên không có trong danh sách trắng;
# "/products/filter-options", "/products/<slug>/locations", "/locations/filter-options" được nêu rõ ở trên.


def is_cacheable_path(path: str, api_prefix: str) -> bool:
    if not path.startswith(api_prefix):
        return False
    return CACHEABLE_PATH.fullmatch(path[len(api_prefix):].rstrip("/") or "/") is not None


def etag_for(body: bytes) -> str:
    return '"' + hashlib.sha1(body, usedforsecurity=False).hexdigest()[:24] + '"'


def etag_matches(if_none_match: str | None, etag: str) -> bool:
    if not if_none_match:
        return False
    candidates = [value.strip() for value in if_none_match.split(",")]
    return "*" in candidates or any(value.removeprefix("W/") == etag for value in candidates)


class PublicCacheMiddleware(BaseHTTPMiddleware):
    def __init__(self, app, *, api_prefix: str, max_age_seconds: int) -> None:  # type: ignore[no-untyped-def]
        super().__init__(app)
        self.api_prefix = api_prefix.rstrip("/")
        self.max_age_seconds = max_age_seconds

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        response = await call_next(request)
        if (
            self.max_age_seconds <= 0
            or request.method != "GET"
            or response.status_code != 200
            or "authorization" in request.headers
            or not is_cacheable_path(request.url.path, self.api_prefix)
        ):
            return response

        body = b"".join([chunk async for chunk in response.body_iterator])  # type: ignore[attr-defined]
        etag = etag_for(body)
        cache_control = f"public, max-age={self.max_age_seconds}, stale-while-revalidate={self.max_age_seconds * 5}"
        if etag_matches(request.headers.get("if-none-match"), etag):
            return Response(status_code=304, headers={"ETag": etag, "Cache-Control": cache_control})

        headers = {key: value for key, value in response.headers.items() if key.lower() != "content-length"}
        headers["ETag"] = etag
        headers["Cache-Control"] = cache_control
        return Response(content=body, status_code=200, headers=headers, media_type=response.media_type)
