from datetime import date, datetime, time, timedelta, timezone
import hashlib
from typing import Annotated, Literal
import uuid
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, File, Form, HTTPException, Path, Query, UploadFile, status
from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator
from sqlalchemy import func, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.models import (
    Category,
    Coupon,
    CouponRedemption,
    Delivery,
    Inventory,
    InventoryTransaction,
    Order,
    OrderStatusHistory,
    Payment,
    PaymentTransaction,
    Product,
    ProductImage,
    ServiceablePincode,
    Subcategory,
    User,
)
from app.notifications import queue_customer_notification, queue_opted_in_offer_notifications
from app.api.auth import UserRead
from app.api.commerce import OrderRead
from app.api.delivery import DeliveryRead
from app.schemas import CategoryRead, ProductImageRead, ProductRead, SubcategoryRead
from app.security import get_current_user, hash_password, require_roles
from app.media_storage import (
    MediaStorageError,
    delete_media_object,
    delete_media_object_for_url,
    store_media_object,
)

router = APIRouter(prefix="/admin", tags=["administration"])


class CategoryWrite(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    slug: str = Field(pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$", max_length=90)
    description: str = Field(default="", max_length=240)
    image_url: str = Field(default="", max_length=500)
    image_alt: str = Field(default="", max_length=160)
    sort_order: int = Field(default=0, ge=0)
    is_active: bool = True


class SubcategoryWrite(BaseModel):
    category_id: int
    name: str = Field(min_length=2, max_length=100)
    slug: str = Field(pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$", max_length=120)
    image_url: str = Field(default="", max_length=500)
    image_alt: str = Field(default="", max_length=160)
    sort_order: int = Field(default=0, ge=0)
    is_active: bool = True


class ProductWrite(BaseModel):
    category_id: int
    subcategory_id: int | None = None
    name: str = Field(min_length=2, max_length=140)
    slug: str = Field(pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$", max_length=160)
    description: str = Field(default="", max_length=5000)
    image_url: str = Field(default="", max_length=500)
    subcategory: str = Field(default="", max_length=100)
    variation_group: str = Field(default="", max_length=160)
    price_paise: int = Field(ge=0)
    compare_at_price_paise: int | None = Field(default=None, ge=0)
    unit_label: str = Field(default="500 g", min_length=1, max_length=40)
    is_active: bool = True
    sort_order: int = Field(default=0, ge=0)

    @model_validator(mode="after")
    def require_price_for_active_sku(self) -> "ProductWrite":
        if self.is_active and self.price_paise <= 0:
            raise ValueError("An active product must have a positive configured price")
        if self.compare_at_price_paise is not None and (
            self.price_paise <= 0 or self.compare_at_price_paise <= self.price_paise
        ):
            raise ValueError("Compare-at price must be greater than the positive selling price")
        return self


class InventoryAdjustment(BaseModel):
    quantity_delta: int = Field(ge=-100000, le=100000)
    reason: str = Field(min_length=3, max_length=200)

    @field_validator("quantity_delta")
    @classmethod
    def reject_zero_adjustment(cls, value: int) -> int:
        if value == 0:
            raise ValueError("Inventory adjustment must be non-zero")
        return value


class ProductImageWrite(BaseModel):
    image_url: str = Field(min_length=1, max_length=500)
    alt_text: str = Field(default="", max_length=160)
    sort_order: int = Field(default=0, ge=0)
    set_primary: bool = False


class PincodeWrite(BaseModel):
    pincode: str = Field(pattern=r"^[0-9]{6}$")
    area: str = Field(min_length=2, max_length=100)
    city: str = Field(default="Bengaluru", min_length=2, max_length=80)
    state: str = Field(default="Karnataka", min_length=2, max_length=80)
    is_serviceable: bool = True
    delivery_fee_paise: int = Field(default=0, ge=0)
    free_delivery_threshold_paise: int | None = Field(default=None, ge=0)
    estimated_delivery_minutes: int | None = Field(default=None, gt=0)


class CouponWrite(BaseModel):
    code: str = Field(min_length=2, max_length=40, pattern=r"^[A-Z0-9][A-Z0-9_-]{1,39}$")
    description: str = Field(default="", max_length=240)
    discount_type: Literal["percentage", "fixed"]
    discount_value: int = Field(ge=1)
    max_discount_paise: int | None = Field(default=None, ge=0)
    minimum_order_paise: int = Field(default=0, ge=0)
    starts_at: datetime | None = None
    expires_at: datetime | None = None
    usage_limit: int | None = Field(default=None, ge=0)
    is_active: bool = True

    @field_validator("code", mode="before")
    @classmethod
    def normalize_coupon_code(cls, value: str) -> str:
        return value.strip().upper() if isinstance(value, str) else value

    @model_validator(mode="after")
    def validate_coupon_rules(self) -> "CouponWrite":
        if self.discount_type == "percentage" and self.discount_value > 100:
            raise ValueError("Percentage discounts cannot exceed 100")
        if self.starts_at is not None and self.expires_at is not None:
            starts = self.starts_at.replace(tzinfo=timezone.utc) if self.starts_at.tzinfo is None else self.starts_at
            expires = self.expires_at.replace(tzinfo=timezone.utc) if self.expires_at.tzinfo is None else self.expires_at
            if starts >= expires:
                raise ValueError("Coupon expiry must be after its start time")
        return self


class StaffCreate(BaseModel):
    email: EmailStr | None = None
    full_name: str = Field(min_length=2, max_length=120)
    password: str = Field(min_length=12, max_length=128)
    phone: str | None = Field(default=None, pattern=r"^\+?[0-9]{10,15}$")
    role: Literal["admin", "staff", "delivery"]

    @field_validator("phone", mode="before")
    @classmethod
    def normalize_phone(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value

    @model_validator(mode="after")
    def require_portal_phone(self) -> "StaffCreate":
        if self.role in {"admin", "delivery"} and not self.phone:
            raise ValueError("A unique phone number is required for Admin and Delivery accounts")
        if self.role in {"admin", "staff"} and not self.email:
            raise ValueError("An email address is required for Admin and operations staff accounts")
        return self


class StaffUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=120)
    phone: str | None = Field(default=None, pattern=r"^\+?[0-9]{10,15}$")
    is_active: bool | None = None

    @field_validator("phone", mode="before")
    @classmethod
    def normalize_phone(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value


class StaffPasswordReset(BaseModel):
    password: str = Field(min_length=12, max_length=128)


class AccountStatusWrite(BaseModel):
    is_active: bool


class OrderStatusWrite(BaseModel):
    status: Literal["preparing", "ready_for_pickup", "out_for_delivery", "delivered", "cancelled"]
    note: str = Field(default="", max_length=300)


class AssignDeliveryWrite(BaseModel):
    partner_user_id: int


class AdminOrderRead(OrderRead):
    delivery_partner_id: int | None = None
    delivery_partner_name: str | None = None
    delivery_partner_phone: str | None = None
    delivery_assignment_status: str | None = None


class AdminPincodeRead(BaseModel):
    pincode: str
    area: str
    city: str
    state: str
    is_serviceable: bool
    delivery_fee_paise: int
    free_delivery_threshold_paise: int | None
    estimated_delivery_minutes: int | None

    model_config = ConfigDict(from_attributes=True)


class AdminCouponRead(BaseModel):
    id: int
    code: str
    description: str
    discount_type: str
    discount_value: int
    max_discount_paise: int | None
    minimum_order_paise: int
    starts_at: datetime | None
    expires_at: datetime | None
    usage_limit: int | None
    usage_count: int
    is_active: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class InventoryRead(BaseModel):
    product_id: int
    product_name: str
    on_hand: int
    reserved: int
    available: int
    low_stock_threshold: int

    model_config = ConfigDict(from_attributes=True)


class SalesReportDay(BaseModel):
    date: date
    total_orders: int
    paid_orders: int
    revenue_paise: int


async def _store_admin_image(file: UploadFile, bucket: str) -> tuple[str, str]:
    content = await file.read(10 * 1024 * 1024 + 1)
    if len(content) > 10 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="Image exceeds the 10 MB limit")

    extension: str | None = None
    if content.startswith(b"\xff\xd8\xff"):
        extension = "jpg"
    elif content.startswith(b"\x89PNG\r\n\x1a\n"):
        extension = "png"
    elif content.startswith(b"RIFF") and content[8:12] == b"WEBP":
        extension = "webp"
    if extension is None:
        raise HTTPException(status_code=415, detail="Only JPEG, PNG and WebP images are supported")

    filename = f"{uuid.uuid4().hex}.{extension}"
    content_type = {
        "jpg": "image/jpeg",
        "png": "image/png",
        "webp": "image/webp",
    }[extension]
    try:
        url = store_media_object(bucket, filename, content, content_type)
    except MediaStorageError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    return url, filename


@router.get("/dashboard")
def dashboard(
    _: Annotated[User, Depends(require_roles("admin"))],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, int]:
    today_start = datetime.now(ZoneInfo("Asia/Kolkata")).replace(
        hour=0,
        minute=0,
        second=0,
        microsecond=0,
    ).astimezone(timezone.utc)
    captured_today_order_ids = (
        select(Payment.order_id)
        .join(PaymentTransaction, PaymentTransaction.payment_id == Payment.id)
        .where(
            PaymentTransaction.status == "captured",
            PaymentTransaction.created_at >= today_start,
        )
        .distinct()
    )
    cod_delivered_today_order_ids = (
        select(Order.id)
        .join(Delivery, Delivery.order_id == Order.id)
        .where(
            Order.payment_method == "cod",
            Order.payment_status == "paid",
            Delivery.delivered_at >= today_start,
        )
    )
    today_revenue_order_ids = captured_today_order_ids.union(
        cod_delivered_today_order_ids
    )
    return {
        "products": db.scalar(select(func.count(Product.id)).where(Product.is_active.is_(True))) or 0,
        "customers": db.scalar(select(func.count(User.id)).where(User.role == "customer")) or 0,
        "open_orders": db.scalar(
            select(func.count(Order.id)).where(Order.status.not_in(["delivered", "cancelled"]))
        ) or 0,
        "low_stock": db.scalar(
            select(func.count(Inventory.id)).where(
                Inventory.on_hand - Inventory.reserved <= Inventory.low_stock_threshold
            )
        ) or 0,
        "total_orders": db.scalar(select(func.count(Order.id))) or 0,
        "total_revenue_paise": db.scalar(
            select(func.coalesce(func.sum(Order.total_paise), 0)).where(
                Order.payment_status == "paid"
            )
        ) or 0,
        "today_orders": db.scalar(
            select(func.count(Order.id)).where(Order.created_at >= today_start)
        ) or 0,
        "today_revenue_paise": db.scalar(
            select(func.coalesce(func.sum(Order.total_paise), 0)).where(
                Order.payment_status == "paid",
                Order.id.in_(today_revenue_order_ids),
            )
        ) or 0,
        "pending_orders": db.scalar(
            select(func.count(Order.id)).where(
                Order.status.not_in(["delivered", "cancelled"])
            )
        ) or 0,
        "completed_orders": db.scalar(
            select(func.count(Order.id)).where(Order.status == "delivered")
        ) or 0,
        "confirmed_orders": db.scalar(
            select(func.count(Order.id)).where(Order.status == "confirmed")
        ) or 0,
        "processing_orders": db.scalar(
            select(func.count(Order.id)).where(Order.status.in_(["preparing", "ready_for_pickup"]))
        ) or 0,
        "out_for_delivery_orders": db.scalar(
            select(func.count(Order.id)).where(Order.status == "out_for_delivery")
        ) or 0,
        "delivered_orders": db.scalar(
            select(func.count(Order.id)).where(Order.status == "delivered")
        ) or 0,
        "cancelled_orders": db.scalar(
            select(func.count(Order.id)).where(Order.status == "cancelled")
        ) or 0,
    }


@router.get("/reports/sales", response_model=list[SalesReportDay])
def sales_report(
    _: Annotated[User, Depends(require_roles("admin"))],
    db: Annotated[Session, Depends(get_db)],
    days: int = Query(default=30, ge=7, le=365),
) -> list[SalesReportDay]:
    local_timezone = ZoneInfo("Asia/Kolkata")
    today = datetime.now(local_timezone).date()
    start_date = today - timedelta(days=days - 1)
    start_utc = datetime.combine(
        start_date,
        time.min,
        tzinfo=local_timezone,
    ).astimezone(timezone.utc)
    end_utc = datetime.combine(
        today + timedelta(days=1),
        time.min,
        tzinfo=local_timezone,
    ).astimezone(timezone.utc)
    report = {
        start_date + timedelta(days=offset): SalesReportDay(
            date=start_date + timedelta(days=offset),
            total_orders=0,
            paid_orders=0,
            revenue_paise=0,
        )
        for offset in range(days)
    }
    orders = db.scalars(
        select(Order).where(
            Order.created_at >= start_utc,
            Order.created_at < end_utc,
        )
    ).all()
    for order in orders:
        created_at = order.created_at
        if created_at.tzinfo is None:
            created_at = created_at.replace(tzinfo=timezone.utc)
        day = created_at.astimezone(local_timezone).date()
        row = report.get(day)
        if row is None:
            continue
        row.total_orders += 1
        if order.payment_status == "paid":
            row.paid_orders += 1
            row.revenue_paise += order.total_paise
    return list(report.values())


@router.get("/categories", response_model=list[CategoryRead])
def admin_categories(
    _: Annotated[User, Depends(require_roles("admin"))],
    db: Annotated[Session, Depends(get_db)],
) -> list[Category]:
    return list(db.scalars(select(Category).order_by(Category.sort_order, Category.name)).all())


@router.post("/categories", response_model=CategoryRead, status_code=status.HTTP_201_CREATED)
def create_category(
    payload: CategoryWrite,
    _: Annotated[User, Depends(require_roles("admin"))],
    db: Annotated[Session, Depends(get_db)],
) -> Category:
    category = Category(**payload.model_dump())
    db.add(category)
    try:
        db.commit()
    except Exception:
        db.rollback()
        raise HTTPException(status_code=409, detail="Category name or slug already exists")
    db.refresh(category)
    return category


@router.patch("/categories/{category_id}", response_model=CategoryRead)
def update_category(
    category_id: int,
    payload: CategoryWrite,
    _: Annotated[User, Depends(require_roles("admin"))],
    db: Annotated[Session, Depends(get_db)],
) -> Category:
    category = db.get(Category, category_id)
    if category is None:
        raise HTTPException(status_code=404, detail="Category not found")
    for key, value in payload.model_dump().items():
        setattr(category, key, value)
    try:
        db.commit()
    except Exception:
        db.rollback()
        raise HTTPException(status_code=409, detail="Category name or slug already exists")
    db.refresh(category)
    return category


@router.post("/categories/{category_id}/image/upload", response_model=CategoryRead)
async def upload_category_image(
    category_id: int,
    _: Annotated[User, Depends(require_roles("admin"))],
    db: Annotated[Session, Depends(get_db)],
    file: UploadFile = File(...),
    image_alt: str = Form(default="", max_length=160),
) -> Category:
    category = db.get(Category, category_id)
    if category is None:
        raise HTTPException(status_code=404, detail="Category not found")
    image_url, filename = await _store_admin_image(file, "categories")
    category.image_url = image_url
    category.image_alt = image_alt
    try:
        db.commit()
    except Exception:
        db.rollback()
        delete_media_object("categories", filename)
        raise
    db.refresh(category)
    return category


@router.get("/subcategories", response_model=list[SubcategoryRead])
def admin_subcategories(
    _: Annotated[User, Depends(require_roles("admin"))],
    db: Annotated[Session, Depends(get_db)],
    category_id: int | None = Query(default=None, ge=1),
) -> list[Subcategory]:
    statement = select(Subcategory).order_by(Subcategory.category_id, Subcategory.sort_order, Subcategory.name)
    if category_id is not None:
        statement = statement.where(Subcategory.category_id == category_id)
    return list(db.scalars(statement).all())


@router.post("/subcategories", response_model=SubcategoryRead, status_code=status.HTTP_201_CREATED)
def create_subcategory(
    payload: SubcategoryWrite,
    _: Annotated[User, Depends(require_roles("admin"))],
    db: Annotated[Session, Depends(get_db)],
) -> Subcategory:
    if db.get(Category, payload.category_id) is None:
        raise HTTPException(status_code=422, detail="Category does not exist")
    subcategory = Subcategory(**payload.model_dump())
    db.add(subcategory)
    try:
        db.commit()
    except Exception:
        db.rollback()
        raise HTTPException(status_code=409, detail="Subcategory name or slug already exists for this category")
    db.refresh(subcategory)
    return subcategory


@router.patch("/subcategories/{subcategory_id}", response_model=SubcategoryRead)
def update_subcategory(
    subcategory_id: int,
    payload: SubcategoryWrite,
    _: Annotated[User, Depends(require_roles("admin"))],
    db: Annotated[Session, Depends(get_db)],
) -> Subcategory:
    subcategory = db.get(Subcategory, subcategory_id)
    if subcategory is None:
        raise HTTPException(status_code=404, detail="Subcategory not found")
    if db.get(Category, payload.category_id) is None:
        raise HTTPException(status_code=422, detail="Category does not exist")
    for key, value in payload.model_dump().items():
        setattr(subcategory, key, value)
    try:
        db.commit()
    except Exception:
        db.rollback()
        raise HTTPException(status_code=409, detail="Subcategory name or slug already exists for this category")
    db.refresh(subcategory)
    return subcategory


@router.post("/subcategories/{subcategory_id}/image/upload", response_model=SubcategoryRead)
async def upload_subcategory_image(
    subcategory_id: int,
    _: Annotated[User, Depends(require_roles("admin"))],
    db: Annotated[Session, Depends(get_db)],
    file: UploadFile = File(...),
    image_alt: str = Form(default="", max_length=160),
) -> Subcategory:
    subcategory = db.get(Subcategory, subcategory_id)
    if subcategory is None:
        raise HTTPException(status_code=404, detail="Subcategory not found")
    image_url, filename = await _store_admin_image(file, "subcategories")
    subcategory.image_url = image_url
    subcategory.image_alt = image_alt
    try:
        db.commit()
    except Exception:
        db.rollback()
        delete_media_object("subcategories", filename)
        raise
    db.refresh(subcategory)
    return subcategory


@router.get("/products", response_model=list[ProductRead])
def admin_products(
    _: Annotated[User, Depends(require_roles("admin"))],
    db: Annotated[Session, Depends(get_db)],
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
) -> list[Product]:
    return list(
        db.scalars(
            select(Product).options(
                joinedload(Product.category),
                joinedload(Product.inventory),
                joinedload(Product.subcategory_entry),
            )
            .order_by(Product.id.desc()).offset(offset).limit(limit)
        ).unique().all()
    )


@router.post("/products", response_model=ProductRead, status_code=status.HTTP_201_CREATED)
def create_product(
    payload: ProductWrite,
    _: Annotated[User, Depends(require_roles("admin"))],
    db: Annotated[Session, Depends(get_db)],
) -> Product:
    if db.get(Category, payload.category_id) is None:
        raise HTTPException(status_code=422, detail="Category does not exist")
    subcategory = None
    if payload.subcategory_id is not None:
        subcategory = db.get(Subcategory, payload.subcategory_id)
        if subcategory is None or subcategory.category_id != payload.category_id:
            raise HTTPException(status_code=422, detail="Subcategory does not belong to this category")
    elif payload.subcategory:
        subcategory = db.scalar(
            select(Subcategory).where(
                Subcategory.category_id == payload.category_id,
                Subcategory.name == payload.subcategory,
            )
        )
    product = Product(**payload.model_dump())
    if subcategory is not None:
        product.subcategory_entry = subcategory
        product.subcategory = subcategory.name
    db.add(product)
    try:
        db.flush()
        db.add(Inventory(product_id=product.id, on_hand=0))
        db.commit()
    except Exception:
        db.rollback()
        raise HTTPException(status_code=409, detail="Product slug already exists")
    db.refresh(product)
    return product


@router.patch("/products/{product_id}", response_model=ProductRead)
def update_product(
    product_id: int,
    payload: ProductWrite,
    _: Annotated[User, Depends(require_roles("admin"))],
    db: Annotated[Session, Depends(get_db)],
) -> Product:
    product = db.get(Product, product_id)
    if product is None:
        raise HTTPException(status_code=404, detail="Product not found")
    if db.get(Category, payload.category_id) is None:
        raise HTTPException(status_code=422, detail="Category does not exist")
    subcategory = None
    if payload.subcategory_id is not None:
        subcategory = db.get(Subcategory, payload.subcategory_id)
        if subcategory is None or subcategory.category_id != payload.category_id:
            raise HTTPException(status_code=422, detail="Subcategory does not belong to this category")
    elif payload.subcategory:
        subcategory = db.scalar(
            select(Subcategory).where(
                Subcategory.category_id == payload.category_id,
                Subcategory.name == payload.subcategory,
            )
        )
    for key, value in payload.model_dump().items():
        setattr(product, key, value)
    if subcategory is not None:
        product.subcategory_entry = subcategory
        product.subcategory = subcategory.name
    try:
        db.commit()
    except Exception:
        db.rollback()
        raise HTTPException(status_code=409, detail="Product slug already exists")
    db.refresh(product)
    return product


@router.delete("/products/{product_id}", status_code=status.HTTP_204_NO_CONTENT)
def deactivate_product(
    product_id: int,
    _: Annotated[User, Depends(require_roles("admin"))],
    db: Annotated[Session, Depends(get_db)],
) -> None:
    product = db.get(Product, product_id)
    if product is None:
        raise HTTPException(status_code=404, detail="Product not found")
    product.is_active = False
    db.commit()


@router.get("/products/{product_id}/images", response_model=list[ProductImageRead])
def list_product_images(
    product_id: int,
    _: Annotated[User, Depends(require_roles("admin"))],
    db: Annotated[Session, Depends(get_db)],
) -> list[ProductImage]:
    if db.get(Product, product_id) is None:
        raise HTTPException(status_code=404, detail="Product not found")
    return list(
        db.scalars(
            select(ProductImage)
            .where(ProductImage.product_id == product_id)
            .order_by(ProductImage.sort_order, ProductImage.id)
        ).all()
    )


@router.post("/products/{product_id}/images", response_model=ProductImageRead, status_code=status.HTTP_201_CREATED)
def add_product_image(
    product_id: int,
    payload: ProductImageWrite,
    _: Annotated[User, Depends(require_roles("admin"))],
    db: Annotated[Session, Depends(get_db)],
) -> ProductImage:
    product = db.get(Product, product_id)
    if product is None:
        raise HTTPException(status_code=404, detail="Product not found")
    image = ProductImage(
        product_id=product_id,
        image_url=payload.image_url,
        alt_text=payload.alt_text,
        sort_order=payload.sort_order,
    )
    db.add(image)
    if payload.set_primary:
        product.image_url = payload.image_url
    db.commit()
    db.refresh(image)
    return image


@router.patch("/products/{product_id}/images/{image_id}", response_model=ProductImageRead)
def update_product_image(
    product_id: int,
    image_id: int,
    payload: ProductImageWrite,
    _: Annotated[User, Depends(require_roles("admin"))],
    db: Annotated[Session, Depends(get_db)],
) -> ProductImage:
    image = db.scalar(
        select(ProductImage).where(
            ProductImage.id == image_id,
            ProductImage.product_id == product_id,
        )
    )
    if image is None:
        raise HTTPException(status_code=404, detail="Product image not found")
    image.image_url = payload.image_url
    image.alt_text = payload.alt_text
    image.sort_order = payload.sort_order
    if payload.set_primary:
        db.get(Product, product_id).image_url = payload.image_url
    db.commit()
    db.refresh(image)
    return image


@router.delete("/products/{product_id}/images/{image_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_product_image(
    product_id: int,
    image_id: int,
    _: Annotated[User, Depends(require_roles("admin"))],
    db: Annotated[Session, Depends(get_db)],
) -> None:
    image = db.scalar(
        select(ProductImage).where(
            ProductImage.id == image_id,
            ProductImage.product_id == product_id,
        )
    )
    if image is None:
        raise HTTPException(status_code=404, detail="Product image not found")
    product = db.get(Product, product_id)
    if product is not None and product.image_url == image.image_url:
        remaining = db.scalar(
            select(ProductImage)
            .where(
                ProductImage.product_id == product_id,
                ProductImage.id != image_id,
            )
            .order_by(ProductImage.sort_order, ProductImage.id)
            .limit(1)
        )
        product.image_url = remaining.image_url if remaining is not None else ""
    try:
        delete_media_object_for_url(image.image_url, "products")
    except MediaStorageError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    db.delete(image)
    db.commit()


@router.post("/products/{product_id}/images/upload", response_model=ProductImageRead, status_code=status.HTTP_201_CREATED)
async def upload_product_image(
    product_id: int,
    _: Annotated[User, Depends(require_roles("admin"))],
    db: Annotated[Session, Depends(get_db)],
    file: UploadFile = File(...),
    alt_text: str = Form(default="", max_length=160),
    sort_order: int = Form(default=0, ge=0),
    set_primary: bool = Form(default=False),
) -> ProductImage:
    product = db.get(Product, product_id)
    if product is None:
        raise HTTPException(status_code=404, detail="Product not found")

    public_url, filename = await _store_admin_image(file, "products")
    image = ProductImage(
        product_id=product_id,
        image_url=public_url,
        alt_text=alt_text,
        sort_order=sort_order,
    )
    db.add(image)
    if set_primary:
        product.image_url = public_url
    try:
        db.commit()
    except Exception:
        db.rollback()
        delete_media_object("products", filename)
        raise
    db.refresh(image)
    return image


@router.get("/inventory", response_model=list[InventoryRead])
def inventory_list(
    _: Annotated[User, Depends(require_roles("admin"))],
    db: Annotated[Session, Depends(get_db)],
) -> list[InventoryRead]:
    rows = db.execute(
        select(Inventory, Product.name)
        .join(Product, Product.id == Inventory.product_id)
        .order_by(Product.name)
    ).all()
    return [
        InventoryRead(
            product_id=stock.product_id,
            product_name=name,
            on_hand=stock.on_hand,
            reserved=stock.reserved,
            available=stock.on_hand - stock.reserved,
            low_stock_threshold=stock.low_stock_threshold,
        )
        for stock, name in rows
    ]


@router.post("/inventory/{product_id}/adjust", response_model=InventoryRead)
def adjust_inventory(
    product_id: int,
    payload: InventoryAdjustment,
    user: Annotated[User, Depends(require_roles("admin"))],
    db: Annotated[Session, Depends(get_db)],
) -> InventoryRead:
    stock = db.scalar(select(Inventory).where(Inventory.product_id == product_id))
    product = db.get(Product, product_id)
    if stock is None or product is None:
        raise HTTPException(status_code=404, detail="Inventory record not found")
    result = db.execute(
        update(Inventory)
        .where(
            Inventory.id == stock.id,
            Inventory.on_hand + payload.quantity_delta >= Inventory.reserved,
            Inventory.on_hand + payload.quantity_delta >= 0,
        )
        .values(on_hand=Inventory.on_hand + payload.quantity_delta)
    )
    if result.rowcount != 1:
        db.rollback()
        raise HTTPException(status_code=409, detail="Adjustment would make available stock negative")
    db.add(InventoryTransaction(
        product_id=product_id,
        changed_by_user_id=user.id,
        quantity_delta=payload.quantity_delta,
        reason=payload.reason,
    ))
    db.commit()
    db.refresh(stock)
    return InventoryRead(
        product_id=product_id,
        product_name=product.name,
        on_hand=stock.on_hand,
        reserved=stock.reserved,
        available=stock.on_hand - stock.reserved,
        low_stock_threshold=stock.low_stock_threshold,
    )


@router.get("/pincodes", response_model=list[AdminPincodeRead])
def admin_pincodes(
    _: Annotated[User, Depends(require_roles("admin"))],
    db: Annotated[Session, Depends(get_db)],
    q: str | None = Query(default=None, max_length=100),
    serviceable: bool | None = Query(default=None, alias="is_serviceable"),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> list[ServiceablePincode]:
    statement = select(ServiceablePincode)
    if q and q.strip():
        term = f"%{q.strip()}%"
        statement = statement.where(
            or_(
                ServiceablePincode.pincode.ilike(term),
                ServiceablePincode.area.ilike(term),
                ServiceablePincode.city.ilike(term),
            )
        )
    if serviceable is not None:
        statement = statement.where(ServiceablePincode.is_serviceable.is_(serviceable))
    return list(
        db.scalars(
            statement.order_by(ServiceablePincode.pincode).offset(offset).limit(limit)
        ).all()
    )


@router.put("/pincodes/{pincode}", response_model=AdminPincodeRead)
def upsert_pincode(
    pincode: Annotated[str, Path(pattern=r"^[0-9]{6}$")],
    payload: PincodeWrite,
    _: Annotated[User, Depends(require_roles("admin"))],
    db: Annotated[Session, Depends(get_db)],
) -> ServiceablePincode:
    if pincode != payload.pincode:
        raise HTTPException(status_code=422, detail="Path PIN code must match the request")
    row = db.scalar(select(ServiceablePincode).where(ServiceablePincode.pincode == pincode))
    if row is None:
        row = ServiceablePincode(**payload.model_dump(), minimum_order_paise=0)
        db.add(row)
    else:
        for key, value in payload.model_dump().items():
            setattr(row, key, value)
        row.minimum_order_paise = 0
    db.commit()
    db.refresh(row)
    return row


@router.delete("/pincodes/{pincode}", status_code=status.HTTP_204_NO_CONTENT)
def delete_pincode(
    pincode: Annotated[str, Path(pattern=r"^[0-9]{6}$")],
    _: Annotated[User, Depends(require_roles("admin"))],
    db: Annotated[Session, Depends(get_db)],
) -> None:
    row = db.scalar(select(ServiceablePincode).where(ServiceablePincode.pincode == pincode))
    if row is None:
        raise HTTPException(status_code=404, detail="Delivery area not found")
    if db.scalar(select(Order.id).where(Order.pincode == pincode).limit(1)) is not None:
        raise HTTPException(
            status_code=409,
            detail="Delivery area has order history; deactivate it instead",
        )
    db.delete(row)
    db.commit()


@router.get("/coupons", response_model=list[AdminCouponRead])
def admin_coupons(
    _: Annotated[User, Depends(require_roles("admin"))],
    db: Annotated[Session, Depends(get_db)],
) -> list[Coupon]:
    return list(db.scalars(select(Coupon).order_by(Coupon.code)).all())


@router.post(
    "/coupons",
    response_model=AdminCouponRead,
    status_code=status.HTTP_201_CREATED,
)
def create_coupon(
    payload: CouponWrite,
    _: Annotated[User, Depends(require_roles("admin"))],
    db: Annotated[Session, Depends(get_db)],
) -> Coupon:
    coupon = Coupon(**payload.model_dump())
    db.add(coupon)
    try:
        db.flush()
        queue_opted_in_offer_notifications(db, coupon)
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="A coupon with this code already exists") from exc
    db.refresh(coupon)
    return coupon


@router.patch("/coupons/{coupon_id}", response_model=AdminCouponRead)
def update_coupon(
    coupon_id: int,
    payload: CouponWrite,
    _: Annotated[User, Depends(require_roles("admin"))],
    db: Annotated[Session, Depends(get_db)],
) -> Coupon:
    coupon = db.get(Coupon, coupon_id)
    if coupon is None:
        raise HTTPException(status_code=404, detail="Coupon not found")
    for key, value in payload.model_dump().items():
        setattr(coupon, key, value)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="A coupon with this code already exists") from exc
    db.refresh(coupon)
    return coupon


@router.delete("/coupons/{coupon_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_coupon(
    coupon_id: int,
    _: Annotated[User, Depends(require_roles("admin"))],
    db: Annotated[Session, Depends(get_db)],
) -> None:
    coupon = db.get(Coupon, coupon_id)
    if coupon is None:
        raise HTTPException(status_code=404, detail="Coupon not found")
    has_redemptions = db.scalar(
        select(CouponRedemption.id)
        .where(CouponRedemption.coupon_id == coupon_id)
        .limit(1)
    ) is not None
    if has_redemptions or coupon.usage_count > 0:
        raise HTTPException(
            status_code=409,
            detail="Coupon has redemption history; deactivate it instead",
        )
    db.delete(coupon)
    db.commit()


@router.get("/customers", response_model=list[UserRead])
def customers(
    _: Annotated[User, Depends(require_roles("admin"))],
    db: Annotated[Session, Depends(get_db)],
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> list[User]:
    return list(
        db.scalars(
            select(User).where(User.role == "customer").order_by(User.created_at.desc())
            .offset(offset).limit(limit)
        ).all()
    )


@router.patch("/customers/{customer_id}", response_model=UserRead)
def update_customer(
    customer_id: int,
    payload: AccountStatusWrite,
    _: Annotated[User, Depends(require_roles("admin"))],
    db: Annotated[Session, Depends(get_db)],
) -> User:
    customer = db.get(User, customer_id)
    if customer is None or customer.role != "customer":
        raise HTTPException(status_code=404, detail="Customer account not found")
    if customer.is_active and not payload.is_active:
        customer.token_version += 1
    customer.is_active = payload.is_active
    db.commit()
    db.refresh(customer)
    return customer


@router.get("/orders", response_model=list[AdminOrderRead])
def admin_orders(
    _: Annotated[User, Depends(require_roles("admin"))],
    db: Annotated[Session, Depends(get_db)],
    status_filter: str | None = Query(default=None, alias="status", max_length=30),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> list[AdminOrderRead]:
    statement = select(Order).options(joinedload(Order.items)).order_by(Order.created_at.desc())
    if status_filter:
        statement = statement.where(Order.status == status_filter)
    orders = list(db.scalars(statement.offset(offset).limit(limit)).unique().all())
    if not orders:
        return []
    assignments = db.execute(
        select(Delivery, User.full_name, User.phone)
        .outerjoin(User, Delivery.partner_user_id == User.id)
        .where(Delivery.order_id.in_([order.id for order in orders]))
    ).all()
    assignments_by_order = {
        delivery.order_id: (delivery, partner_name, partner_phone)
        for delivery, partner_name, partner_phone in assignments
    }
    results = []
    for order in orders:
        result = OrderRead.model_validate(order).model_dump()
        assignment = assignments_by_order.get(order.id)
        if assignment is not None:
            delivery, partner_name, partner_phone = assignment
            result.update(
                delivery_partner_id=delivery.partner_user_id,
                delivery_partner_name=partner_name,
                delivery_partner_phone=partner_phone,
                delivery_assignment_status=delivery.status,
            )
        results.append(AdminOrderRead(**result))
    return results


@router.patch("/orders/{order_id}/status", response_model=OrderRead)
def change_order_status(
    order_id: int,
    payload: OrderStatusWrite,
    user: Annotated[User, Depends(require_roles("admin"))],
    db: Annotated[Session, Depends(get_db)],
) -> Order:
    order = db.get(Order, order_id)
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")
    delivery = db.scalar(select(Delivery).where(Delivery.order_id == order.id))
    allowed = {
        "confirmed": {"preparing", "cancelled"},
        "preparing": {"ready_for_pickup", "cancelled"},
        "ready_for_pickup": {"out_for_delivery", "cancelled"},
        "out_for_delivery": {"delivered"},
    }
    if delivery is not None and delivery.partner_user_id is not None:
        allowed["ready_for_pickup"] = {"cancelled"}
        allowed["out_for_delivery"] = set()
    if payload.status not in allowed.get(order.status, set()):
        raise HTTPException(status_code=409, detail=f"Cannot move order from {order.status} to {payload.status}")
    if payload.status == "preparing" and order.payment_method == "razorpay" and order.payment_status != "paid":
        raise HTTPException(status_code=409, detail="Online payment must be captured before preparation")
    if payload.status == "cancelled" and order.payment_status == "paid":
        raise HTTPException(status_code=409, detail="Paid orders require a refund workflow before cancellation")
    if payload.status == "cancelled" and order.payment_method == "razorpay":
        raise HTTPException(
            status_code=409,
            detail="Online payment orders cannot be cancelled until refund handling is available",
        )

    order.status = payload.status
    db.add(OrderStatusHistory(
        order_id=order.id,
        changed_by_user_id=user.id,
        status=payload.status,
        note=payload.note,
    ))
    queue_customer_notification(
        db,
        user_id=order.user_id,
        event_key=f"order:{order.id}:status:{payload.status}",
        event_type="order_status",
        title=f"Order {payload.status.replace('_', ' ')}",
        body=f"Your order {order.order_number} is now {payload.status.replace('_', ' ')}.",
    )
    if payload.status == "cancelled":
        stock_transactions = db.scalars(
            select(InventoryTransaction).where(
                InventoryTransaction.order_id == order.id,
                InventoryTransaction.reason == "order",
            )
        ).all()
        for transaction in stock_transactions:
            inventory = db.scalar(
                select(Inventory).where(Inventory.product_id == transaction.product_id)
            )
            if inventory is not None:
                qty = abs(transaction.quantity_delta)
                inventory.on_hand += qty
                db.add(InventoryTransaction(
                    product_id=transaction.product_id,
                    changed_by_user_id=user.id,
                    order_id=order.id,
                    quantity_delta=qty,
                    reason="cancellation",
                ))
    if payload.status == "delivered":
        if order.payment_method == "razorpay":
            order.payment_status = "paid" if order.payment_status == "paid" else "pending"
    if delivery:
        if payload.status == "cancelled":
            delivery.status = "cancelled"
        if payload.status == "delivered":
            delivery.delivered_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(order)
    return order


@router.post("/orders/{order_id}/assign-delivery", response_model=DeliveryRead)
def assign_delivery(
    order_id: int,
    payload: AssignDeliveryWrite,
    _: Annotated[User, Depends(require_roles("admin"))],
    db: Annotated[Session, Depends(get_db)],
) -> Delivery:
    order = db.get(Order, order_id)
    partner = db.get(User, payload.partner_user_id)
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")
    if partner is None or partner.role != "delivery" or not partner.is_active:
        raise HTTPException(status_code=422, detail="Active delivery partner not found")
    delivery = db.scalar(select(Delivery).where(Delivery.order_id == order.id))
    if delivery is None:
        delivery = Delivery(order_id=order.id)
        db.add(delivery)
    delivery.partner_user_id = partner.id
    delivery.status = "assigned"
    delivery.assigned_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(delivery)
    return delivery


@router.post("/staff", response_model=UserRead, status_code=status.HTTP_201_CREATED)
def create_staff(
    payload: StaffCreate,
    _: Annotated[User, Depends(require_roles("admin"))],
    db: Annotated[Session, Depends(get_db)],
) -> User:
    email = (
        str(payload.email).lower()
        if payload.email is not None
        else f"delivery-{hashlib.sha256(payload.phone.encode()).hexdigest()}@accounts.meatify.invalid"
    )
    if db.scalar(select(User.id).where(User.email == email)):
        raise HTTPException(status_code=409, detail="An account with this email already exists")
    if payload.phone is not None and db.scalar(select(User.id).where(User.phone == payload.phone)):
        raise HTTPException(status_code=409, detail="An account with this phone number already exists")
    user = User(
        email=email,
        full_name=payload.full_name,
        password_hash=hash_password(payload.password),
        phone=payload.phone,
        role=payload.role,
        must_change_password=True,
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="An account with this email or phone number already exists") from exc
    db.refresh(user)
    return user


@router.get("/staff", response_model=list[UserRead])
def staff_members(
    _: Annotated[User, Depends(require_roles("admin"))],
    db: Annotated[Session, Depends(get_db)],
) -> list[User]:
    return list(
        db.scalars(
            select(User)
            .where(User.role.in_(["staff", "delivery"]))
            .order_by(User.role, User.full_name)
        ).all()
    )


@router.patch("/staff/{staff_id}", response_model=UserRead)
def update_staff(
    staff_id: int,
    payload: StaffUpdate,
    _: Annotated[User, Depends(require_roles("admin"))],
    db: Annotated[Session, Depends(get_db)],
) -> User:
    member = db.get(User, staff_id)
    if member is None or member.role not in {"admin", "staff", "delivery"}:
        raise HTTPException(status_code=404, detail="Team account not found")
    if payload.full_name is not None:
        member.full_name = payload.full_name.strip()
    phone_changed = payload.phone is not None and payload.phone != member.phone
    if phone_changed:
        phone_owner = db.scalar(
            select(User.id).where(User.phone == payload.phone, User.id != member.id)
        )
        if phone_owner is not None:
            raise HTTPException(status_code=409, detail="An account with this phone number already exists")
        member.phone = payload.phone
    if payload.is_active is not None:
        if member.is_active and not payload.is_active:
            member.token_version += 1
        member.is_active = payload.is_active
    if phone_changed:
        member.token_version += 1
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="An account with this phone number already exists") from exc
    db.refresh(member)
    return member


@router.post("/staff/{staff_id}/password-reset", response_model=UserRead)
def reset_staff_password(
    staff_id: int,
    payload: StaffPasswordReset,
    _: Annotated[User, Depends(require_roles("admin"))],
    db: Annotated[Session, Depends(get_db)],
) -> User:
    member = db.get(User, staff_id)
    if member is None or member.role not in {"staff", "delivery"}:
        raise HTTPException(status_code=404, detail="Staff account not found")
    member.password_hash = hash_password(payload.password)
    member.must_change_password = True
    member.token_version += 1
    db.commit()
    db.refresh(member)
    return member
