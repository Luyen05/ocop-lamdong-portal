from datetime import date
from decimal import Decimal
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import and_, case, func, or_, select, update
from sqlalchemy.orm import Session, joinedload, selectinload

from app.core.database import get_db
from app.core.search import contains_pattern, matches
from app.models.category import Category
from app.models.data_source import ProductSource
from app.models.location import TourismLocation, location_ocop_products
from app.models.product import Product
from app.models.subject import Subject
from app.models.user import User
from app.services.visibility import account_allows_public_content
from app.schemas.error import ErrorResponse
from app.schemas.product import (
    ProductCategoryRead,
    ProductDetail,
    ProductFilterOptions,
    ProductImageRead,
    ProductListItem,
    ProductListResponse,
    ProductPublicSourceRead,
    ProductRelatedLocation,
    ProductSubjectRead,
)
from app.schemas.location import ProductLocationItem, ProductLocationResponse
from app.services.location_catalog import (
    location_type_label,
    public_location_filters,
    to_location_list_item,
)


router = APIRouter(prefix="/products", tags=["Products"])

SortOption = Literal["featured", "newest", "name", "-name", "price", "-price", "rating"]
# Câu mô tả sinh tự động khi nhập dữ liệu: sản phẩm còn mang câu này chưa có mô tả thật.
TEMPLATE_DESCRIPTIONS = ("chủ thể sẽ bổ sung mô tả chi tiết", "Dữ liệu mô tả tối thiểu được tổng hợp")


def public_eligibility_filter():
    has_recognition_source = (
        select(ProductSource.product_id)
        .where(
            ProductSource.product_id == Product.id,
            ProductSource.evidence_role == "recognition",
            ProductSource.verification_level.in_(("A", "B1")),
        )
        .exists()
    )
    has_current_certificate = and_(
        Product.cert_code.is_not(None),
        Product.cert_code != "",
        Product.cert_issued_at.is_not(None),
        Product.cert_expires_at.is_not(None),
        Product.cert_expires_at >= date.today(),
        Product.issuing_authority.is_not(None),
        Product.issuing_authority != "",
    )
    return or_(has_recognition_source, has_current_certificate)


def subject_account_active_filter():
    """Tài khoản của chủ thể còn hoạt động (hoặc là tài khoản dữ liệu nguồn công khai):
    admin khóa tài khoản thì sản phẩm ngừng hiện công khai."""

    return (
        select(User.id)
        .where(User.id == Subject.user_id, account_allows_public_content())
        .correlate(Subject)
        .exists()
    )


def public_product_filters():
    """Cần join Product.subject trong câu truy vấn dùng các điều kiện này."""

    return (
        Product.status == "approved",
        Product.is_demo.is_(False),
        Subject.status == "approved",
        subject_account_active_filter(),
        Product.star.is_not(None),
        Product.description.is_not(None),
        public_eligibility_filter(),
    )


def increment_views(db: Session, model, row_id: int, current_views: int) -> int:
    """Tăng lượt xem 1 đơn vị (UPDATE ... SET views = views + 1) cho trang chi tiết công khai.

    Giữ nguyên updated_at ở phía ứng dụng; trên PostgreSQL trigger set_updated_at vẫn đặt lại
    updated_at vì trigger chạy với mọi câu UPDATE.
    """

    db.execute(
        update(model)
        .where(model.id == row_id)
        .values(views=model.views + 1, updated_at=model.updated_at)
        .execution_options(synchronize_session=False)
    )
    db.commit()
    return current_views + 1


def verification_of(product: Product) -> str:
    if (
        product.cert_code
        and product.cert_issued_at
        and product.cert_expires_at
        and product.cert_expires_at >= date.today()
        and product.issuing_authority
    ):
        return "certificate"
    if any(link.evidence_role == "recognition" and link.verification_level == "A" for link in product.source_links):
        return "decision"
    return "public_source"


def featured_order():
    """Sản phẩm có mô tả thật lên trước; trong mỗi nhóm lần lượt mỗi chủ thể một sản phẩm để trang đầu
    không bị một đơn vị đăng nhiều quy cách chiếm hết."""

    templated = case(
        (or_(*(Product.description.contains(phrase, autoescape=True) for phrase in TEMPLATE_DESCRIPTIONS)), 1),
        else_=0,
    )
    turn = func.row_number().over(
        partition_by=(Product.subject_id, templated), order_by=(Product.created_at.desc(), Product.id.desc())
    )
    return (templated.asc(), turn.asc(), Product.created_at.desc())


def to_product_list_item(product: Product) -> ProductListItem:
    primary_image = product.images[0].image_url if product.images else None
    return ProductListItem(
        id=product.id,
        name=product.name,
        slug=product.slug,
        star=product.star,
        price=float(product.price) if product.price is not None else None,
        unit=product.unit,
        description=product.description,
        rating_avg=float(product.rating_avg),
        vietgap_code=product.vietgap_code,
        primary_image_url=primary_image,
        verification=verification_of(product),
        category=ProductCategoryRead(
            id=product.category.id,
            name=product.category.name,
            slug=product.category.slug,
        ),
        subject=ProductSubjectRead(
            id=product.subject.id,
            name=product.subject.name,
            district=product.subject.district,
        ),
        created_at=product.created_at,
    )


@router.get(
    "",
    response_model=ProductListResponse,
    responses={status.HTTP_422_UNPROCESSABLE_ENTITY: {"model": ErrorResponse}},
)
def list_products(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=12, ge=1, le=100),
    search: str | None = Query(default=None, min_length=1, max_length=150),
    category: str | None = Query(default=None, min_length=1, max_length=150),
    star: int | None = Query(default=None, ge=3, le=5),
    district: str | None = Query(default=None, min_length=1, max_length=100),
    min_price: Decimal | None = Query(default=None, ge=0),
    max_price: Decimal | None = Query(default=None, ge=0),
    sort: SortOption = Query(default="newest"),
    db: Session = Depends(get_db),
) -> ProductListResponse:
    if min_price is not None and max_price is not None and min_price > max_price:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={
                "code": "INVALID_PRICE_RANGE",
                "message": "Giá tối thiểu không được lớn hơn giá tối đa.",
                "details": {"min_price": str(min_price), "max_price": str(max_price)},
            },
        )

    filters = list(public_product_filters())
    if search:
        keyword = contains_pattern(search)
        filters.append(
            or_(
                matches(Product.name, keyword),
                matches(Product.description, keyword),
                matches(Subject.name, keyword),
            )
        )
    if category:
        filters.append(func.lower(Category.slug) == category.strip().lower())
    if star is not None:
        filters.append(Product.star == star)
    if district:
        filters.append(func.lower(Subject.district) == func.lower(district.strip()))
    if min_price is not None:
        filters.append(Product.price >= min_price)
    if max_price is not None:
        filters.append(Product.price <= max_price)

    base_statement = select(Product).join(Product.subject).join(Product.category).where(*filters)
    total = db.scalar(
        select(func.count(Product.id))
        .join(Product.subject)
        .join(Product.category)
        .where(*filters)
    ) or 0

    unavailable_price = case(
        (or_(Product.price.is_(None), Product.price <= 0), 1),
        else_=0,
    )
    sort_columns = {
        "featured": featured_order(),
        "newest": (Product.created_at.desc(),),
        "name": (Product.name.asc(),),
        "-name": (Product.name.desc(),),
        "price": (unavailable_price.asc(), Product.price.asc()),
        "-price": (unavailable_price.asc(), Product.price.desc()),
        "rating": (Product.rating_avg.desc(),),
    }
    statement = (
        base_statement.options(
            joinedload(Product.category),
            joinedload(Product.subject),
            selectinload(Product.images),
            selectinload(Product.source_links),
        )
        .order_by(*sort_columns[sort], Product.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    products = list(db.scalars(statement).all())

    return ProductListResponse(
        items=[to_product_list_item(product) for product in products],
        page=page,
        page_size=page_size,
        total=total,
    )


@router.get("/filter-options", response_model=ProductFilterOptions)
def get_product_filter_options(db: Session = Depends(get_db)) -> ProductFilterOptions:
    districts = list(
        db.scalars(
            select(Subject.district)
            .join(Product, Product.subject_id == Subject.id)
            .where(
                *public_product_filters(),
                Subject.district.is_not(None),
                func.trim(Subject.district) != "",
                func.lower(func.trim(Subject.district)).not_in(
                    ("chưa xác định", "không xác định")
                ),
            )
            .distinct()
            .order_by(Subject.district)
        ).all()
    )
    return ProductFilterOptions(districts=districts)


@router.get(
    "/{slug}/locations",
    response_model=ProductLocationResponse,
    responses={status.HTTP_404_NOT_FOUND: {"model": ErrorResponse}},
)
def get_product_locations(slug: str, db: Session = Depends(get_db)) -> ProductLocationResponse:
    """Nơi mua, xem hoặc sản xuất một sản phẩm (cửa hàng và điểm du lịch đã duyệt)."""

    product = db.scalar(
        select(Product).join(Product.subject).where(Product.slug == slug, *public_product_filters())
    )
    if product is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "code": "PRODUCT_NOT_FOUND",
                "message": "Không tìm thấy sản phẩm.",
                "details": {"slug": slug},
            },
        )
    rows = db.execute(
        select(TourismLocation, location_ocop_products.c.role)
        .join(location_ocop_products, location_ocop_products.c.location_id == TourismLocation.id)
        .where(location_ocop_products.c.product_id == product.id, *public_location_filters())
        .options(selectinload(TourismLocation.images))
        .order_by(TourismLocation.name.asc(), TourismLocation.id.asc())
    ).all()
    return ProductLocationResponse(
        product_id=product.id,
        product_name=product.name,
        product_slug=product.slug,
        items=[
            ProductLocationItem(**to_location_list_item(location).model_dump(), role=role)
            for location, role in rows
        ],
    )


@router.get(
    "/{slug}",
    response_model=ProductDetail,
    responses={status.HTTP_404_NOT_FOUND: {"model": ErrorResponse}},
)
def get_product(slug: str, db: Session = Depends(get_db)) -> ProductDetail:
    product = db.scalar(
        select(Product)
        .join(Product.subject)
        .where(
            Product.slug == slug,
            *public_product_filters(),
        )
        .options(
            joinedload(Product.category),
            joinedload(Product.subject),
            selectinload(Product.images),
            selectinload(Product.source_links).joinedload(ProductSource.source),
        )
    )
    if product is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "code": "PRODUCT_NOT_FOUND",
                "message": "Không tìm thấy sản phẩm.",
                "details": {"slug": slug},
            },
        )
    views = increment_views(db, Product, product.id, product.views)

    # Chỉ chọn các cột có từ schema gốc để trang sản phẩm không phụ thuộc migration 008.
    related_locations = db.execute(
        select(
            TourismLocation.id,
            TourismLocation.name,
            TourismLocation.slug,
            TourismLocation.type,
            TourismLocation.district,
        )
        .join(
            location_ocop_products,
            location_ocop_products.c.location_id == TourismLocation.id,
        )
        .where(
            location_ocop_products.c.product_id == product.id,
            *public_location_filters(),
        )
        .order_by(TourismLocation.name.asc(), TourismLocation.id.asc())
    ).all()

    summary = to_product_list_item(product)
    return ProductDetail(
        **summary.model_dump(),
        cert_code=product.cert_code,
        cert_year=product.cert_year,
        cert_issued_at=product.cert_issued_at,
        cert_expires_at=product.cert_expires_at,
        issuing_authority=product.issuing_authority,
        story=product.story,
        ingredients=product.ingredients,
        usage_instructions=product.usage_instructions,
        views=views,
        images=[
            ProductImageRead(
                id=image.id,
                image_url=image.image_url,
                is_primary=image.is_primary,
                sort_order=image.sort_order,
                source_url=image.source_url,
                credit=image.credit,
                license=image.license,
            )
            for image in product.images
        ],
        recognition_sources=[
            ProductPublicSourceRead(
                id=link.source.id,
                title=link.source.title,
                document_number=link.source.document_number,
                issuing_body=link.source.issuing_body,
                published_at=link.source.published_at,
                source_url=link.source.source_url,
                verification_level=link.verification_level,
            )
            for link in product.source_links
            if link.evidence_role == "recognition"
            and link.verification_level in {"A", "B1"}
        ],
        related_locations=[
            ProductRelatedLocation(
                id=location.id,
                name=location.name,
                slug=location.slug,
                type_label=location_type_label(location.type),
                district=location.district,
            )
            for location in related_locations
        ],
        updated_at=product.updated_at,
    )
