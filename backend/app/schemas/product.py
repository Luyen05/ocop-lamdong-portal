from datetime import date, datetime

from typing import Literal

from pydantic import BaseModel


class ProductCategoryRead(BaseModel):
    id: int
    name: str
    slug: str


class ProductSubjectRead(BaseModel):
    id: int
    name: str
    district: str


# Căn cứ để công khai: giấy chứng nhận còn hạn trong hệ thống, quyết định chính thức (nguồn A),
# hoặc nguồn công khai (B1) chưa đối chiếu quyết định công nhận.
ProductVerification = Literal["certificate", "decision", "public_source"]


class ProductListItem(BaseModel):
    id: int
    name: str
    slug: str
    star: int
    price: float | None
    unit: str | None
    description: str
    rating_avg: float
    vietgap_code: str | None
    primary_image_url: str | None
    verification: ProductVerification = "public_source"
    category: ProductCategoryRead
    subject: ProductSubjectRead
    created_at: datetime


class ProductListResponse(BaseModel):
    items: list[ProductListItem]
    page: int
    page_size: int
    total: int


class ProductFilterOptions(BaseModel):
    districts: list[str]


class ProductImageRead(BaseModel):
    id: int
    image_url: str
    is_primary: bool
    sort_order: int
    # Ảnh lấy từ web để minh họa có ghi nguồn; ảnh chủ thể tự tải lên thì để trống.
    source_url: str | None = None
    credit: str | None = None
    license: str | None = None


class ProductPublicSourceRead(BaseModel):
    id: int
    title: str
    document_number: str | None
    issuing_body: str | None
    published_at: date | None
    source_url: str
    verification_level: str


class ProductRelatedLocation(BaseModel):
    """Điểm du lịch đã duyệt có giới thiệu sản phẩm."""

    id: int
    name: str
    slug: str
    type_label: str
    district: str


class ProductDetail(ProductListItem):
    cert_code: str | None
    cert_year: int | None
    cert_issued_at: date | None
    cert_expires_at: date | None
    issuing_authority: str | None
    story: str | None
    ingredients: str | None
    usage_instructions: str | None
    views: int
    images: list[ProductImageRead]
    recognition_sources: list[ProductPublicSourceRead]
    related_locations: list[ProductRelatedLocation] = []
    updated_at: datetime
