from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.models import (
    Category,
    Coupon,
    Inventory,
    Order,
    OrderItem,
    Product,
    ServiceablePincode,
    Subcategory,
)
from app.schemas import (
    CategoryRead,
    OfferRead,
    ProductDetailRead,
    ProductList,
    ProductRead,
    ServiceabilityRead,
    SubcategoryRead,
)
from app.serviceability import delivery_fee_paise, resolve_service_area

router = APIRouter()


@router.get("/categories", response_model=list[CategoryRead], tags=["catalog"])
def list_categories(db: Session = Depends(get_db)) -> list[Category]:
    statement = (
        select(Category)
        .where(Category.is_active.is_(True))
        .order_by(Category.sort_order, Category.name)
    )
    return list(db.scalars(statement).all())


@router.get("/offers", response_model=list[OfferRead], tags=["catalog"])
def list_active_offers(db: Session = Depends(get_db)) -> list[Coupon]:
    now = datetime.now(timezone.utc)
    offers = db.scalars(
        select(Coupon)
        .where(Coupon.is_active.is_(True))
        .order_by(Coupon.code)
    ).all()

    def is_active(offer: Coupon) -> bool:
        starts_at = _coupon_time(offer.starts_at) if offer.starts_at is not None else None
        expires_at = _coupon_time(offer.expires_at) if offer.expires_at is not None else None
        return (
            (starts_at is None or starts_at <= now)
            and (expires_at is None or expires_at > now)
            and (offer.usage_limit is None or offer.usage_count < offer.usage_limit)
        )

    return [offer for offer in offers if is_active(offer)]


def _coupon_time(value: datetime) -> datetime:
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)


@router.get("/subcategories", response_model=list[SubcategoryRead], tags=["catalog"])
def list_subcategories(
    category: str | None = Query(default=None, max_length=90),
    db: Session = Depends(get_db),
) -> list[Subcategory]:
    statement = (
        select(Subcategory)
        .join(Category, Category.id == Subcategory.category_id)
        .join(Product, Product.subcategory_id == Subcategory.id)
        .where(
            Product.is_active.is_(True),
            Category.is_active.is_(True),
            Subcategory.is_active.is_(True),
        )
        .distinct()
    )
    if category:
        statement = statement.where(Category.slug == category)
    return list(db.scalars(statement.order_by(Subcategory.sort_order, Subcategory.name)).all())


@router.get("/products", response_model=ProductList, tags=["catalog"])
def list_products(
    q: str | None = Query(default=None, max_length=100),
    category: str | None = Query(default=None, max_length=90),
    subcategory: str | None = Query(default=None, max_length=100),
    min_price_paise: int | None = Query(default=None, ge=0),
    max_price_paise: int | None = Query(default=None, ge=0),
    in_stock: bool = False,
    sort: str = Query(
        default="featured",
        pattern=r"^(featured|price-asc|price-desc|name|bestselling|popular)$",
    ),
    limit: int = Query(default=24, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> ProductList:
    conditions = [Product.is_active.is_(True), Category.is_active.is_(True)]
    if category:
        conditions.append(Category.slug == category)
    if subcategory and subcategory.strip():
        conditions.append(Product.subcategory == subcategory.strip())
    if min_price_paise is not None:
        conditions.append(Product.price_paise >= min_price_paise)
    if max_price_paise is not None:
        conditions.append(Product.price_paise <= max_price_paise)
    if in_stock:
        conditions.append(Inventory.on_hand > Inventory.reserved)
    if q and q.strip():
        term = f"%{q.strip()}%"
        conditions.append(or_(Product.name.ilike(term), Product.description.ilike(term)))

    base = select(Product).join(Product.category).outerjoin(Inventory).where(*conditions)
    sales = None
    if sort in {"bestselling", "popular"}:
        sales_statement = (
            select(
                OrderItem.product_id,
                func.sum(OrderItem.quantity).label("units_sold"),
            )
            .join(Order, Order.id == OrderItem.order_id)
            .where(Order.status == "delivered")
            .group_by(OrderItem.product_id)
        )
        if sort == "popular":
            sales_statement = sales_statement.where(
                Order.created_at >= datetime.now(timezone.utc) - timedelta(days=30)
            )
        sales = sales_statement.subquery()
        base = base.join(sales, sales.c.product_id == Product.id).where(
            sales.c.units_sold > 0
        )
    total = db.scalar(select(func.count()).select_from(base.subquery())) or 0
    statement = base.options(
        joinedload(Product.category),
        joinedload(Product.inventory),
        joinedload(Product.subcategory_entry),
    )
    if sort == "price-asc":
        statement = statement.order_by(Product.price_paise, Product.name)
    elif sort == "price-desc":
        statement = statement.order_by(Product.price_paise.desc(), Product.name)
    elif sort == "name":
        statement = statement.order_by(Product.name, Product.sort_order)
    elif sales is not None:
        statement = statement.order_by(
            sales.c.units_sold.desc(),
            Product.sort_order,
            Product.name,
        )
    else:
        statement = statement.order_by(Product.sort_order, Product.name)
    statement = statement.offset(offset).limit(limit)
    return ProductList(items=list(db.scalars(statement).unique().all()), total=total)


@router.get("/products/{slug}", response_model=ProductDetailRead, tags=["catalog"])
def get_product_detail(
    slug: str,
    db: Session = Depends(get_db),
) -> ProductDetailRead:
    product = db.scalar(
        select(Product)
        .options(
            joinedload(Product.category),
            joinedload(Product.inventory),
            joinedload(Product.subcategory_entry),
            joinedload(Product.images),
        )
        .join(Category, Category.id == Product.category_id)
        .where(
            Product.slug == slug,
            Product.is_active.is_(True),
            Category.is_active.is_(True),
        )
    )
    if product is None:
        raise HTTPException(status_code=404, detail="Product not found")

    variations: list[Product] = []
    if product.variation_group:
        variations = list(
            db.scalars(
                select(Product)
                .options(
                    joinedload(Product.category),
                    joinedload(Product.inventory),
                    joinedload(Product.subcategory_entry),
                    joinedload(Product.images),
                )
                .where(
                    Product.category_id == product.category_id,
                    Product.variation_group == product.variation_group,
                    Product.is_active.is_(True),
                )
                .order_by(Product.sort_order, Product.unit_label)
            ).unique().all()
        )
    return ProductDetailRead.model_validate(product, from_attributes=True).model_copy(
        update={"variations": [ProductRead.model_validate(v, from_attributes=True) for v in variations]}
    )


def _to_serviceability_read(record: ServiceablePincode, subtotal_paise: int) -> ServiceabilityRead:
    return ServiceabilityRead(
        pincode=record.pincode,
        serviceable=record.is_serviceable,
        area=record.area,
        city=record.city,
        state=record.state,
        delivery_fee_paise=(
            delivery_fee_paise(record, subtotal_paise)
            if record.is_serviceable
            else None
        ),
        minimum_order_paise=0,
        free_delivery_threshold_paise=record.free_delivery_threshold_paise,
        estimated_delivery_minutes=record.estimated_delivery_minutes,
    )


@router.get(
    "/serviceability",
    response_model=list[ServiceabilityRead],
    tags=["delivery"],
)
def list_serviceable_areas(
    q: str | None = Query(default=None, max_length=80),
    subtotal_paise: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> list[ServiceabilityRead]:
    statement = select(ServiceablePincode).where(ServiceablePincode.is_serviceable.is_(True))
    if q and q.strip():
        pattern = f"%{q.strip()}%"
        statement = statement.where(
            or_(
                ServiceablePincode.area.ilike(pattern),
                ServiceablePincode.pincode.ilike(pattern),
            )
        )
    records = db.scalars(statement.order_by(ServiceablePincode.area, ServiceablePincode.pincode).limit(60)).all()
    return [_to_serviceability_read(record, subtotal_paise) for record in records]


@router.get(
    "/serviceability/{pincode}",
    response_model=ServiceabilityRead,
    tags=["delivery"],
)
def check_serviceability(
    pincode: str,
    subtotal_paise: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> ServiceabilityRead:
    if len(pincode) != 6 or not pincode.isdigit():
        raise HTTPException(status_code=422, detail="PIN code must contain six digits")

    record = resolve_service_area(db, pincode)
    if record is None:
        return ServiceabilityRead(pincode=pincode, serviceable=False)
    return _to_serviceability_read(record, subtotal_paise)
