from datetime import datetime, timezone
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.api.commerce import CartRead, _cart_response
from app.database import get_db
from app.models import (
    CartItem,
    Category,
    CustomerNotification,
    Inventory,
    NotificationPreference,
    Order,
    OrderItem,
    Product,
    ProductReview,
    WishlistItem,
    User,
)
from app.schemas import ProductRead
from app.security import get_current_user, require_roles

router = APIRouter(tags=["customer engagement"])


class ProductReviewWrite(BaseModel):
    order_item_id: int = Field(gt=0)
    rating: int = Field(ge=1, le=5)
    body: str = Field(min_length=10, max_length=2000)

    @field_validator("body")
    @classmethod
    def normalize_body(cls, value: str) -> str:
        value = value.strip()
        if len(value) < 10:
            raise ValueError("A review must contain at least 10 non-whitespace characters")
        return value


class ProductReviewRead(BaseModel):
    id: int
    product_id: int
    product_name: str
    order_item_id: int
    rating: int
    body: str
    status: str
    created_at: datetime
    reviewer: str = "Verified customer"


class PublicReviewRead(BaseModel):
    id: int
    rating: int
    body: str
    created_at: datetime
    reviewer: str = "Verified customer"


class ProductReviewSummary(BaseModel):
    average_rating: float | None
    review_count: int
    reviews: list[PublicReviewRead]


class ReviewModerationWrite(BaseModel):
    status: Literal["approved", "rejected"]


class NotificationRead(BaseModel):
    id: int
    event_type: str
    title: str
    body: str
    created_at: datetime
    read_at: datetime | None

    model_config = {"from_attributes": True}


class NotificationPreferenceRead(BaseModel):
    promotional_offers_enabled: bool


class ReorderRead(BaseModel):
    cart: CartRead
    unavailable_products: list[str]


class ProductRecommendationsRead(BaseModel):
    related_products: list[ProductRead]
    frequently_bought_together: list[ProductRead]
    popular_products: list[ProductRead]


def _require_customer(user: User) -> None:
    if user.role != "customer":
        raise HTTPException(status_code=403, detail="Only customer accounts can use this feature")


def _product_options():
    return (
        joinedload(Product.category),
        joinedload(Product.inventory),
        joinedload(Product.subcategory_entry),
        joinedload(Product.images),
    )


@router.get("/wishlist", response_model=list[ProductRead])
def get_wishlist(
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> list[Product]:
    _require_customer(user)
    return list(
        db.scalars(
            select(Product)
            .join(WishlistItem, WishlistItem.product_id == Product.id)
            .join(Product.category)
            .options(*_product_options())
            .where(
                WishlistItem.user_id == user.id,
                Product.is_active.is_(True),
                Category.is_active.is_(True),
            )
            .order_by(WishlistItem.created_at.desc())
        ).unique().all()
    )


@router.put("/wishlist/items/{product_id}", response_model=ProductRead)
def add_wishlist_item(
    product_id: int,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> Product:
    _require_customer(user)
    product = db.scalar(
        select(Product)
        .join(Product.category)
        .options(*_product_options())
        .where(
            Product.id == product_id,
            Product.is_active.is_(True),
            Category.is_active.is_(True),
        )
    )
    if product is None:
        raise HTTPException(status_code=404, detail="Product not found")
    existing = db.scalar(
        select(WishlistItem.id).where(
            WishlistItem.user_id == user.id,
            WishlistItem.product_id == product_id,
        )
    )
    if existing is None:
        db.add(WishlistItem(user_id=user.id, product_id=product_id))
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            if db.scalar(
                select(WishlistItem.id).where(
                    WishlistItem.user_id == user.id,
                    WishlistItem.product_id == product_id,
                )
            ) is None:
                raise
    return product


@router.delete("/wishlist/items/{product_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_wishlist_item(
    product_id: int,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> None:
    _require_customer(user)
    item = db.scalar(
        select(WishlistItem).where(
            WishlistItem.user_id == user.id,
            WishlistItem.product_id == product_id,
        )
    )
    if item is not None:
        db.delete(item)
        db.commit()


@router.post("/reviews", response_model=ProductReviewRead, status_code=status.HTTP_201_CREATED)
def create_product_review(
    payload: ProductReviewWrite,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> ProductReview:
    _require_customer(user)
    purchased_item = db.execute(
        select(OrderItem, Order.status)
        .join(Order, Order.id == OrderItem.order_id)
        .where(
            OrderItem.id == payload.order_item_id,
            Order.user_id == user.id,
        )
    ).first()
    if purchased_item is None:
        raise HTTPException(status_code=404, detail="Purchased item not found")
    order_item, order_status = purchased_item
    if order_status != "delivered":
        raise HTTPException(status_code=409, detail="Reviews are available after delivery")
    existing = db.scalar(
        select(ProductReview.id).where(ProductReview.order_item_id == order_item.id)
    )
    if existing is not None:
        raise HTTPException(status_code=409, detail="This purchase already has a review")
    review = ProductReview(
        user_id=user.id,
        order_item_id=order_item.id,
        product_id=order_item.product_id,
        rating=payload.rating,
        body=payload.body,
        status="pending",
    )
    db.add(review)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        if db.scalar(
            select(ProductReview.id).where(ProductReview.order_item_id == order_item.id)
        ) is not None:
            raise HTTPException(status_code=409, detail="This purchase already has a review") from None
        raise
    db.refresh(review)
    return review


@router.get("/reviews/mine", response_model=list[ProductReviewRead])
def get_my_reviews(
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> list[ProductReview]:
    _require_customer(user)
    return list(
        db.scalars(
            select(ProductReview)
            .where(ProductReview.user_id == user.id)
            .order_by(ProductReview.created_at.desc())
        ).all()
    )


@router.get("/products/{product_id}/reviews", response_model=ProductReviewSummary)
def get_product_reviews(
    product_id: int,
    db: Annotated[Session, Depends(get_db)],
) -> ProductReviewSummary:
    product_exists = db.scalar(
        select(Product.id)
        .join(Product.category)
        .where(
            Product.id == product_id,
            Product.is_active.is_(True),
            Category.is_active.is_(True),
        )
    )
    if product_exists is None:
        raise HTTPException(status_code=404, detail="Product not found")
    average_rating, review_count = db.execute(
        select(func.avg(ProductReview.rating), func.count(ProductReview.id)).where(
            ProductReview.product_id == product_id,
            ProductReview.status == "approved",
        )
    ).one()
    reviews = db.scalars(
        select(ProductReview)
        .where(
            ProductReview.product_id == product_id,
            ProductReview.status == "approved",
        )
        .order_by(ProductReview.created_at.desc(), ProductReview.id.desc())
        .limit(50)
    ).all()
    return ProductReviewSummary(
        average_rating=round(float(average_rating), 1) if average_rating is not None else None,
        review_count=review_count,
        reviews=[
            PublicReviewRead(
                id=review.id,
                rating=review.rating,
                body=review.body,
                created_at=review.created_at,
            )
            for review in reviews
        ],
    )


@router.get("/admin/reviews", response_model=list[ProductReviewRead])
def list_reviews_for_moderation(
    user: Annotated[User, Depends(require_roles("admin"))],
    db: Annotated[Session, Depends(get_db)],
    review_status: Literal["pending", "approved", "rejected"] | None = None,
) -> list[ProductReview]:
    statement = select(ProductReview).order_by(ProductReview.created_at, ProductReview.id)
    if review_status:
        statement = statement.where(ProductReview.status == review_status)
    return list(db.scalars(statement.limit(200)).all())


@router.patch("/admin/reviews/{review_id}", response_model=ProductReviewRead)
def moderate_review(
    review_id: int,
    payload: ReviewModerationWrite,
    user: Annotated[User, Depends(require_roles("admin"))],
    db: Annotated[Session, Depends(get_db)],
) -> ProductReview:
    review = db.get(ProductReview, review_id)
    if review is None:
        raise HTTPException(status_code=404, detail="Review not found")
    review.status = payload.status
    review.moderated_at = datetime.now(timezone.utc)
    review.moderated_by_user_id = user.id
    db.commit()
    db.refresh(review)
    return review


@router.get("/notifications", response_model=list[NotificationRead])
def get_notifications(
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> list[CustomerNotification]:
    _require_customer(user)
    return list(
        db.scalars(
            select(CustomerNotification)
            .where(CustomerNotification.user_id == user.id)
            .order_by(CustomerNotification.created_at.desc(), CustomerNotification.id.desc())
            .limit(100)
        ).all()
    )


@router.patch("/notifications/{notification_id}/read", response_model=NotificationRead)
def mark_notification_read(
    notification_id: int,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> CustomerNotification:
    _require_customer(user)
    notification = db.scalar(
        select(CustomerNotification).where(
            CustomerNotification.id == notification_id,
            CustomerNotification.user_id == user.id,
        )
    )
    if notification is None:
        raise HTTPException(status_code=404, detail="Notification not found")
    if notification.read_at is None:
        notification.read_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(notification)
    return notification


@router.get("/notifications/preferences", response_model=NotificationPreferenceRead)
def get_notification_preferences(
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> NotificationPreferenceRead:
    _require_customer(user)
    preference = db.scalar(
        select(NotificationPreference).where(NotificationPreference.user_id == user.id)
    )
    return NotificationPreferenceRead(
        promotional_offers_enabled=preference.promotional_offers_enabled if preference else False
    )


@router.put("/notifications/preferences", response_model=NotificationPreferenceRead)
def update_notification_preferences(
    payload: NotificationPreferenceRead,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> NotificationPreferenceRead:
    _require_customer(user)
    preference = db.scalar(
        select(NotificationPreference).where(NotificationPreference.user_id == user.id)
    )
    if preference is None:
        preference = NotificationPreference(
            user_id=user.id,
            promotional_offers_enabled=payload.promotional_offers_enabled,
        )
        db.add(preference)
    else:
        preference.promotional_offers_enabled = payload.promotional_offers_enabled
    db.commit()
    return NotificationPreferenceRead(
        promotional_offers_enabled=preference.promotional_offers_enabled
    )


@router.post("/orders/{order_id}/reorder", response_model=ReorderRead)
def reorder(
    order_id: int,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> ReorderRead:
    _require_customer(user)
    order = db.scalar(
        select(Order)
        .options(joinedload(Order.items))
        .where(Order.id == order_id, Order.user_id == user.id)
    )
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")
    unavailable: list[str] = []
    for item in order.items:
        product = db.scalar(
            select(Product)
            .join(Product.category)
            .options(*_product_options())
            .where(
                Product.id == item.product_id,
                Product.is_active.is_(True),
            )
        )
        if product is None:
            unavailable.append(item.product_name)
            continue
        available = product.available_quantity
        if available < 1:
            unavailable.append(product.name)
            continue
        cart_item = db.scalar(
            select(CartItem).where(
                CartItem.user_id == user.id,
                CartItem.product_id == product.id,
            )
        )
        current_quantity = cart_item.quantity if cart_item else 0
        if current_quantity > available:
            unavailable.append(product.name)
            continue
        requested_quantity = current_quantity + item.quantity
        next_quantity = min(requested_quantity, 50, available)
        if next_quantity < requested_quantity and product.name not in unavailable:
            unavailable.append(product.name)
        if next_quantity < 1:
            continue
        if cart_item is None:
            db.add(CartItem(user_id=user.id, product_id=product.id, quantity=next_quantity))
        else:
            cart_item.quantity = next_quantity
    db.commit()
    return ReorderRead(cart=_cart_response(db, user.id), unavailable_products=unavailable)


@router.get("/products/{product_id}/recommendations", response_model=ProductRecommendationsRead)
def get_product_recommendations(
    product_id: int,
    db: Annotated[Session, Depends(get_db)],
) -> ProductRecommendationsRead:
    product = db.scalar(
        select(Product)
        .join(Product.category)
        .where(Product.id == product_id, Product.is_active.is_(True))
    )
    if product is None:
        raise HTTPException(status_code=404, detail="Product not found")
    related = db.scalars(
        select(Product)
        .join(Product.category)
        .join(Inventory, Inventory.product_id == Product.id)
        .options(*_product_options())
        .where(
            Product.category_id == product.category_id,
            Product.id != product.id,
            Product.is_active.is_(True),
            Category.is_active.is_(True),
            Product.variation_group != product.variation_group if product.variation_group else True,
            Inventory.on_hand > Inventory.reserved,
        )
        .order_by(Product.sort_order, Product.name)
        .limit(6)
    ).unique().all()

    delivered_order_ids = (
        select(OrderItem.order_id)
        .join(Order, Order.id == OrderItem.order_id)
        .where(Order.status == "delivered", OrderItem.product_id == product.id)
    )
    co_purchased_ids = db.execute(
        select(
            OrderItem.product_id,
            func.count(func.distinct(OrderItem.order_id)).label("order_count"),
        )
        .join(Order, Order.id == OrderItem.order_id)
        .where(
            Order.status == "delivered",
            OrderItem.order_id.in_(delivered_order_ids),
            OrderItem.product_id != product.id,
        )
        .group_by(OrderItem.product_id)
        .order_by(func.count(func.distinct(OrderItem.order_id)).desc(), OrderItem.product_id)
        .limit(6)
    ).all()
    fbt = _products_in_order(db, [row.product_id for row in co_purchased_ids])
    popular_rows = db.execute(
        select(
            OrderItem.product_id,
            func.sum(OrderItem.quantity).label("units_sold"),
        )
        .join(Order, Order.id == OrderItem.order_id)
        .where(Order.status == "delivered")
        .group_by(OrderItem.product_id)
        .order_by(func.sum(OrderItem.quantity).desc(), OrderItem.product_id)
        .limit(6)
    ).all()
    popular = _products_in_order(db, [row.product_id for row in popular_rows])
    return ProductRecommendationsRead(
        related_products=[ProductRead.model_validate(item, from_attributes=True) for item in related],
        frequently_bought_together=[ProductRead.model_validate(item, from_attributes=True) for item in fbt],
        popular_products=[ProductRead.model_validate(item, from_attributes=True) for item in popular],
    )


def _products_in_order(db: Session, product_ids: list[int]) -> list[Product]:
    if not product_ids:
        return []
    products = db.scalars(
        select(Product)
        .join(Product.category)
        .join(Inventory, Inventory.product_id == Product.id)
        .options(*_product_options())
        .where(
            Product.id.in_(product_ids),
            Product.is_active.is_(True),
            Category.is_active.is_(True),
            Inventory.on_hand > Inventory.reserved,
        )
    ).unique().all()
    by_id = {product.id: product for product in products}
    return [by_id[product_id] for product_id in product_ids if product_id in by_id]
