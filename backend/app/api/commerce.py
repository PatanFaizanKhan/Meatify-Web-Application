import hashlib
import hmac
import json
import secrets
import base64
from datetime import datetime, timezone
from typing import Annotated, Literal
from urllib.error import HTTPError, URLError
from urllib.request import Request as UrlRequest, urlopen

from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import delete, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.config import get_settings
from app.database import get_db
from app.models import (
    Address,
    CartItem,
    Coupon,
    CouponRedemption,
    Delivery,
    Inventory,
    InventoryTransaction,
    Order,
    OrderItem,
    OrderStatusHistory,
    Payment,
    PaymentTransaction,
    Product,
    ServiceablePincode,
    User,
)
from app.notifications import queue_customer_notification
from app.security import get_current_user
from app.serviceability import (
    delivery_fee_paise as calculate_delivery_fee_paise,
    resolve_service_area,
)

router = APIRouter(tags=["commerce"])


class CartItemWrite(BaseModel):
    quantity: int = Field(ge=1, le=50)


class CartLineRead(BaseModel):
    product_id: int
    name: str
    slug: str
    image_url: str
    unit_label: str
    unit_price_paise: int
    quantity: int
    line_total_paise: int


class CartRead(BaseModel):
    items: list[CartLineRead]
    subtotal_paise: int


class CheckoutRequest(BaseModel):
    address_id: int
    pincode: str = Field(pattern=r"^[0-9]{6}$")
    payment_method: Literal["cod", "razorpay"]
    delivery_slot: str = Field(default="Next available", min_length=1, max_length=80)
    notes: str = Field(default="", max_length=500)
    coupon_code: str | None = Field(default=None, min_length=2, max_length=40)
    idempotency_key: str | None = Field(
        default=None,
        min_length=16,
        max_length=64,
        pattern=r"^[A-Za-z0-9._:-]+$",
    )


class CouponApplyRequest(BaseModel):
    code: str = Field(min_length=2, max_length=40)


class CouponApplyRead(BaseModel):
    code: str
    description: str
    subtotal_paise: int
    discount_paise: int


class OrderItemRead(BaseModel):
    id: int
    product_id: int
    product_name: str
    variant_label: str
    quantity: int
    unit_price_paise: int
    line_total_paise: int

    model_config = ConfigDict(from_attributes=True)


class OrderRead(BaseModel):
    id: int
    order_number: str
    status: str
    payment_method: str
    payment_status: str
    pincode: str
    delivery_recipient_name: str
    delivery_phone: str
    delivery_line1: str
    delivery_line2: str
    delivery_landmark: str
    delivery_area_snapshot: str
    estimated_delivery_minutes: int | None
    subtotal_paise: int
    delivery_fee_paise: int
    discount_paise: int
    total_paise: int
    delivery_slot: str
    created_at: datetime
    items: list[OrderItemRead]

    model_config = ConfigDict(from_attributes=True)


class OrderTimelineEntry(BaseModel):
    status: str
    note: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class CheckoutRead(BaseModel):
    order: OrderRead
    razorpay_order_id: str | None = None
    razorpay_key_id: str | None = None


class PaymentVerifyRequest(BaseModel):
    razorpay_order_id: str = Field(pattern=r"^order_[A-Za-z0-9]+$", max_length=100)
    razorpay_payment_id: str = Field(pattern=r"^pay_[A-Za-z0-9]+$", max_length=100)
    razorpay_signature: str = Field(pattern=r"^[a-f0-9]{64}$")


def _cart_response(db: Session, user_id: int) -> CartRead:
    rows = db.scalars(
        select(CartItem)
        .options(joinedload(CartItem.product))
        .where(CartItem.user_id == user_id)
        .order_by(CartItem.id)
    ).unique().all()
    items = [
        CartLineRead(
            product_id=row.product.id,
            name=row.product.name,
            slug=row.product.slug,
            image_url=row.product.image_url,
            unit_label=row.product.unit_label,
            unit_price_paise=row.product.price_paise,
            quantity=row.quantity,
            line_total_paise=row.product.price_paise * row.quantity,
        )
        for row in rows
    ]
    return CartRead(items=items, subtotal_paise=sum(item.line_total_paise for item in items))


def _coupon_time(value: datetime) -> datetime:
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)


def _validated_coupon(
    db: Session,
    code: str,
    subtotal_paise: int,
    now: datetime | None = None,
) -> tuple[Coupon, int]:
    normalized_code = code.strip().upper()
    coupon = db.scalar(
        select(Coupon).where(Coupon.code == normalized_code).with_for_update()
    )
    current_time = now or datetime.now(timezone.utc)
    if coupon is None or not coupon.is_active:
        raise HTTPException(status_code=422, detail="This coupon is invalid or unavailable")
    if coupon.starts_at is not None and _coupon_time(coupon.starts_at) > current_time:
        raise HTTPException(status_code=422, detail="This coupon is not active yet")
    if coupon.expires_at is not None and _coupon_time(coupon.expires_at) <= current_time:
        raise HTTPException(status_code=422, detail="This coupon has expired")
    if coupon.usage_limit is not None and coupon.usage_count >= coupon.usage_limit:
        raise HTTPException(status_code=409, detail="This coupon has reached its usage limit")
    if subtotal_paise < coupon.minimum_order_paise:
        raise HTTPException(
            status_code=422,
            detail=f"This coupon requires a minimum order of {coupon.minimum_order_paise} paise",
        )
    if coupon.discount_type == "percentage":
        discount_paise = subtotal_paise * coupon.discount_value // 100
        if coupon.max_discount_paise is not None:
            discount_paise = min(discount_paise, coupon.max_discount_paise)
    else:
        discount_paise = coupon.discount_value
    return coupon, min(discount_paise, subtotal_paise)


@router.get("/cart", response_model=CartRead)
def get_cart(
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> CartRead:
    return _cart_response(db, user.id)


@router.delete("/cart", status_code=status.HTTP_204_NO_CONTENT)
def clear_cart(
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> None:
    db.execute(delete(CartItem).where(CartItem.user_id == user.id))
    db.commit()


@router.put("/cart/items/{product_id}", response_model=CartRead)
def put_cart_item(
    product_id: int,
    payload: CartItemWrite,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> CartRead:
    product = db.scalar(select(Product).where(Product.id == product_id, Product.is_active.is_(True)))
    if product is None:
        raise HTTPException(status_code=404, detail="Product is unavailable")
    row = db.scalar(select(CartItem).where(CartItem.user_id == user.id, CartItem.product_id == product_id))
    if row is None:
        db.add(CartItem(user_id=user.id, product_id=product_id, quantity=payload.quantity))
    else:
        row.quantity = payload.quantity
    db.commit()
    return _cart_response(db, user.id)


@router.delete("/cart/items/{product_id}", response_model=CartRead)
def delete_cart_item(
    product_id: int,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> CartRead:
    row = db.scalar(select(CartItem).where(CartItem.user_id == user.id, CartItem.product_id == product_id))
    if row is not None:
        db.delete(row)
        db.commit()
    return _cart_response(db, user.id)


@router.post("/checkout/coupon", response_model=CouponApplyRead)
def apply_checkout_coupon(
    payload: CouponApplyRequest,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> CouponApplyRead:
    if user.role != "customer":
        raise HTTPException(status_code=403, detail="Only customer accounts can apply coupons")
    cart_rows = db.scalars(
        select(CartItem)
        .options(joinedload(CartItem.product))
        .where(CartItem.user_id == user.id)
    ).unique().all()
    if not cart_rows:
        raise HTTPException(status_code=422, detail="Your cart is empty")
    if any(not row.product.is_active for row in cart_rows):
        raise HTTPException(status_code=409, detail="A product in your cart is no longer available")
    subtotal = sum(row.product.price_paise * row.quantity for row in cart_rows)
    coupon, discount_paise = _validated_coupon(db, payload.code, subtotal)
    return CouponApplyRead(
        code=coupon.code,
        description=coupon.description,
        subtotal_paise=subtotal,
        discount_paise=discount_paise,
    )


def _razorpay_credentials() -> tuple[str, str]:
    settings = get_settings()
    if not settings.razorpay_key_id or not settings.razorpay_key_secret:
        raise HTTPException(status_code=503, detail="Online payments are not configured")
    return settings.razorpay_key_id, settings.razorpay_key_secret


def _create_razorpay_order(
    key_id: str,
    key_secret: str,
    amount_paise: int,
    receipt: str,
    user_id: int,
) -> str:
    credentials = base64.b64encode(f"{key_id}:{key_secret}".encode()).decode()
    request = UrlRequest(
        "https://api.razorpay.com/v1/orders",
        data=json.dumps({
            "amount": amount_paise,
            "currency": "INR",
            "receipt": receipt,
            "notes": {"order_number": receipt, "user_id": str(user_id)},
        }).encode(),
        headers={
            "Authorization": f"Basic {credentials}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    try:
        with urlopen(request, timeout=10) as response:
            result = json.loads(response.read())
    except (HTTPError, URLError, TimeoutError, json.JSONDecodeError) as exc:
        raise HTTPException(status_code=502, detail="Payment provider could not create an order") from exc
    if not isinstance(result, dict):
        raise HTTPException(status_code=502, detail="Payment provider returned an invalid order response")
    order_id = result.get("id")
    if not isinstance(order_id, str) or not order_id:
        raise HTTPException(status_code=502, detail="Payment provider returned an invalid order response")
    if result.get("amount") != amount_paise or result.get("currency") != "INR":
        raise HTTPException(status_code=502, detail="Payment provider returned an order with unexpected terms")
    return order_id


def _fetch_razorpay_payment(
    key_id: str,
    key_secret: str,
    payment_id: str,
) -> dict[str, object]:
    credentials = base64.b64encode(f"{key_id}:{key_secret}".encode()).decode()
    request = UrlRequest(
        f"https://api.razorpay.com/v1/payments/{payment_id}",
        headers={"Authorization": f"Basic {credentials}"},
        method="GET",
    )
    try:
        with urlopen(request, timeout=10) as response:
            result = json.loads(response.read())
    except (HTTPError, URLError, TimeoutError, json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise HTTPException(status_code=502, detail="Payment provider could not verify the payment") from exc
    if not isinstance(result, dict):
        raise HTTPException(status_code=502, detail="Payment provider returned an invalid payment response")
    return result


@router.post("/checkout", response_model=CheckoutRead, status_code=status.HTTP_201_CREATED)
def checkout(
    payload: CheckoutRequest,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> CheckoutRead:
    if user.role != "customer":
        raise HTTPException(status_code=403, detail="Only customer accounts can place orders")
    if payload.idempotency_key:
        db.scalar(select(User.id).where(User.id == user.id).with_for_update())
        existing_order = db.scalar(
            select(Order)
            .options(joinedload(Order.items))
            .where(
                Order.user_id == user.id,
                Order.idempotency_key == payload.idempotency_key,
            )
        )
        if existing_order is not None:
            payment = db.scalar(
                select(Payment).where(Payment.order_id == existing_order.id)
            )
            settings = get_settings()
            return CheckoutRead(
                order=existing_order,
                razorpay_order_id=payment.provider_order_id if payment else None,
                razorpay_key_id=(
                    settings.razorpay_key_id
                    if payment and payment.provider == "razorpay"
                    else None
                ),
            )
    settings = get_settings()
    razorpay_credentials = _razorpay_credentials() if payload.payment_method == "razorpay" else None
    address = db.scalar(
        select(Address).where(Address.id == payload.address_id, Address.user_id == user.id)
    )
    if address is None:
        raise HTTPException(status_code=404, detail="Delivery address not found")
    if address.pincode != payload.pincode:
        raise HTTPException(status_code=422, detail="PIN code does not match the delivery address")
    service_area = resolve_service_area(db, payload.pincode)
    if service_area is None or not service_area.is_serviceable:
        raise HTTPException(status_code=422, detail="This PIN code is not serviceable")
    cart_rows = db.scalars(
        select(CartItem)
        .options(joinedload(CartItem.product))
        .where(CartItem.user_id == user.id)
        .order_by(CartItem.id)
    ).unique().all()
    if not cart_rows:
        raise HTTPException(status_code=422, detail="Your cart is empty")
    if any(not row.product.is_active for row in cart_rows):
        raise HTTPException(status_code=409, detail="A product in your cart is no longer available")

    subtotal = sum(row.product.price_paise * row.quantity for row in cart_rows)
    delivery_fee = calculate_delivery_fee_paise(service_area, subtotal)
    coupon = None
    discount_paise = 0
    if payload.coupon_code:
        coupon, discount_paise = _validated_coupon(db, payload.coupon_code, subtotal)
    total = subtotal + delivery_fee - discount_paise
    order_number = f"MF{secrets.token_hex(6).upper()}"
    order = Order(
        order_number=order_number,
        user_id=user.id,
        idempotency_key=payload.idempotency_key,
        address_id=address.id,
        pincode=payload.pincode,
        delivery_recipient_name=address.recipient_name,
        delivery_phone=address.phone,
        delivery_line1=address.line1,
        delivery_line2=address.line2,
        delivery_landmark=address.landmark,
        delivery_area_snapshot=service_area.area,
        estimated_delivery_minutes=service_area.estimated_delivery_minutes,
        status="confirmed",
        payment_method=payload.payment_method,
        payment_status="pending",
        subtotal_paise=subtotal,
        delivery_fee_paise=delivery_fee,
        coupon_id=coupon.id if coupon is not None else None,
        discount_paise=discount_paise,
        total_paise=total,
        delivery_slot=payload.delivery_slot,
        notes=payload.notes,
    )
    db.add(order)
    db.flush()

    for row in cart_rows:
        inventory_id = db.scalar(select(Inventory.id).where(Inventory.product_id == row.product_id))
        if inventory_id is None:
            raise HTTPException(status_code=409, detail=f"{row.product.name} is out of stock")
        result = db.execute(
            update(Inventory)
            .where(Inventory.id == inventory_id, Inventory.on_hand - Inventory.reserved >= row.quantity)
            .values(on_hand=Inventory.on_hand - row.quantity)
        )
        if result.rowcount != 1:
            raise HTTPException(status_code=409, detail=f"Not enough stock for {row.product.name}")
        db.add(InventoryTransaction(
            product_id=row.product_id,
            order_id=order.id,
            quantity_delta=-row.quantity,
            reason="order",
        ))
        db.add(OrderItem(
            order_id=order.id,
            product_id=row.product_id,
            product_name=row.product.name,
            variant_label=row.product.unit_label,
            quantity=row.quantity,
            unit_price_paise=row.product.price_paise,
            line_total_paise=row.product.price_paise * row.quantity,
        ))

    db.add(OrderStatusHistory(order_id=order.id, changed_by_user_id=user.id, status="confirmed"))
    db.add(Delivery(order_id=order.id, status="unassigned"))
    queue_customer_notification(
        db,
        user_id=user.id,
        event_key=f"order:{order.id}:confirmed",
        event_type="order_confirmation",
        title="Order confirmed",
        body=f"Your order {order.order_number} is confirmed.",
    )
    for row in cart_rows:
        db.delete(row)

    if coupon is not None:
        redemption_time = datetime.now(timezone.utc)
        coupon_claim = db.execute(
            update(Coupon)
            .where(
                Coupon.id == coupon.id,
                Coupon.is_active.is_(True),
                or_(Coupon.usage_limit.is_(None), Coupon.usage_count < Coupon.usage_limit),
                or_(Coupon.starts_at.is_(None), Coupon.starts_at <= redemption_time),
                or_(Coupon.expires_at.is_(None), Coupon.expires_at > redemption_time),
            )
            .values(usage_count=Coupon.usage_count + 1)
        )
        if coupon_claim.rowcount != 1:
            raise HTTPException(status_code=409, detail="This coupon is no longer available")
        db.add(CouponRedemption(
            coupon_id=coupon.id,
            user_id=user.id,
            order_id=order.id,
            discount_paise=discount_paise,
        ))

    payment_order_id = None
    if razorpay_credentials is not None:
        payment_order_id = _create_razorpay_order(
            *razorpay_credentials,
            amount_paise=total,
            receipt=order_number,
            user_id=user.id,
        )
        db.add(Payment(
            order_id=order.id,
            provider="razorpay",
            provider_order_id=payment_order_id,
            amount_paise=total,
            status="created",
        ))

    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        if payload.idempotency_key:
            existing_order = db.scalar(
                select(Order)
                .options(joinedload(Order.items))
                .where(
                    Order.user_id == user.id,
                    Order.idempotency_key == payload.idempotency_key,
                )
            )
            if existing_order is not None:
                payment = db.scalar(
                    select(Payment).where(Payment.order_id == existing_order.id)
                )
                return CheckoutRead(
                    order=existing_order,
                    razorpay_order_id=payment.provider_order_id if payment else None,
                    razorpay_key_id=(
                        get_settings().razorpay_key_id
                        if payment and payment.provider == "razorpay"
                        else None
                    ),
                )
        raise HTTPException(status_code=409, detail="Checkout request conflicts with an existing order") from exc
    db.refresh(order)
    return CheckoutRead(
        order=order,
        razorpay_order_id=payment_order_id,
        razorpay_key_id=settings.razorpay_key_id if payment_order_id else None,
    )


@router.post("/payments/verify")
def verify_payment(
    payload: PaymentVerifyRequest,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, str]:
    settings = get_settings()
    if not settings.razorpay_key_secret:
        raise HTTPException(status_code=503, detail="Online payments are not configured")
    if not settings.razorpay_key_id:
        raise HTTPException(status_code=503, detail="Online payments are not configured")
    payment = db.scalar(
        select(Payment)
        .join(Order)
        .where(
            Payment.provider == "razorpay",
            Payment.provider_order_id == payload.razorpay_order_id,
            Order.user_id == user.id,
        )
    )
    if payment is None:
        raise HTTPException(status_code=404, detail="Payment order not found")
    expected = hmac.new(
        settings.razorpay_key_secret.encode(),
        f"{payload.razorpay_order_id}|{payload.razorpay_payment_id}".encode(),
        hashlib.sha256,
    ).hexdigest()
    if not hmac.compare_digest(expected, payload.razorpay_signature):
        raise HTTPException(status_code=400, detail="Payment signature verification failed")
    if payment.status == "captured" and payment.provider_payment_id == payload.razorpay_payment_id:
        return {"status": "captured"}
    if payment.status not in {"created", "failed"}:
        raise HTTPException(status_code=409, detail="Payment is not in a verifiable state")
    order = db.get(Order, payment.order_id)
    if order is None:
        raise HTTPException(status_code=409, detail="Order for payment was not found")
    if order.status != "confirmed" or order.payment_status != "pending":
        raise HTTPException(status_code=409, detail="Order is no longer awaiting payment")
    provider_payment = _fetch_razorpay_payment(
        settings.razorpay_key_id,
        settings.razorpay_key_secret,
        payload.razorpay_payment_id,
    )
    if (
        provider_payment.get("order_id") != payment.provider_order_id
        or provider_payment.get("amount") != payment.amount_paise
        or provider_payment.get("currency") != "INR"
    ):
        raise HTTPException(status_code=409, detail="Payment details do not match the created order")
    if provider_payment.get("status") != "captured":
        raise HTTPException(status_code=409, detail="Payment has not been captured by the provider")

    payment.status = "captured"
    payment.provider_payment_id = payload.razorpay_payment_id
    order.payment_status = "paid"
    db.add(PaymentTransaction(
        payment_id=payment.id,
        event_type="client_verification",
        provider_payment_id=payload.razorpay_payment_id,
        amount_paise=payment.amount_paise,
        status="captured",
    ))
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="Payment was already recorded") from exc
    return {"status": "captured"}


@router.post("/payments/webhook")
async def payment_webhook(
    request: Request,
    db: Annotated[Session, Depends(get_db)],
    signature: Annotated[str | None, Header(alias="X-Razorpay-Signature")] = None,
    event_id: Annotated[str | None, Header(alias="X-Razorpay-Event-Id")] = None,
) -> dict[str, str]:
    secret = get_settings().razorpay_webhook_secret
    if not secret:
        raise HTTPException(status_code=503, detail="Payment webhooks are not configured")
    body = await request.body()
    expected = hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    if not signature or not hmac.compare_digest(expected, signature):
        raise HTTPException(status_code=400, detail="Invalid webhook signature")
    try:
        event = json.loads(body)
    except json.JSONDecodeError as exc:
        raise HTTPException(status_code=400, detail="Invalid webhook body") from exc
    if not isinstance(event, dict):
        raise HTTPException(status_code=400, detail="Invalid webhook body")
    event_type = event.get("event")
    if event_type not in {"payment.captured", "payment.failed"}:
        return {"status": "ok"}
    payload_data = event.get("payload")
    payment_data = payload_data.get("payment") if isinstance(payload_data, dict) else None
    entity = payment_data.get("entity") if isinstance(payment_data, dict) else None
    if not isinstance(entity, dict):
        raise HTTPException(status_code=400, detail="Invalid payment webhook payload")

    provider_order_id = entity.get("order_id")
    provider_payment_id = entity.get("id")
    amount = entity.get("amount")
    currency = entity.get("currency")
    if (
        not isinstance(provider_order_id, str)
        or not provider_order_id.startswith("order_")
        or not isinstance(provider_payment_id, str)
        or not provider_payment_id.startswith("pay_")
        or type(amount) is not int
        or amount <= 0
        or currency != "INR"
    ):
        raise HTTPException(status_code=400, detail="Invalid payment webhook details")

    provider_event_id = event_id or hashlib.sha256(body).hexdigest()
    if len(provider_event_id) > 120:
        raise HTTPException(status_code=400, detail="Invalid payment event identifier")
    if db.scalar(
        select(PaymentTransaction.id).where(
            PaymentTransaction.provider_event_id == provider_event_id
        )
    ) is not None:
        return {"status": "ok"}

    payment = db.scalar(select(Payment).where(Payment.provider_order_id == provider_order_id))
    if payment is None:
        return {"status": "ok"}
    if amount != payment.amount_paise:
        raise HTTPException(status_code=400, detail="Payment amount does not match the order")

    transaction = PaymentTransaction(
        payment_id=payment.id,
        event_type=event_type,
        provider_event_id=provider_event_id,
        provider_payment_id=provider_payment_id,
        amount_paise=amount,
        status="captured" if event_type == "payment.captured" else "failed",
        failure_code=(
            str(entity["error_code"])[:80]
            if event_type == "payment.failed" and entity.get("error_code") is not None
            else None
        ),
    )
    db.add(transaction)
    if event_type == "payment.captured":
        if payment.status in {"created", "failed"}:
            order = db.get(Order, payment.order_id)
            if order is None:
                raise HTTPException(status_code=409, detail="Order for payment was not found")
            payment.status = "captured"
            payment.provider_payment_id = provider_payment_id
            order.payment_status = "paid"
    elif payment.status == "created":
        payment.status = "failed"

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        if db.scalar(
            select(PaymentTransaction.id).where(
                PaymentTransaction.provider_event_id == provider_event_id
            )
        ) is None:
            raise
    return {"status": "ok"}


@router.get("/orders", response_model=list[OrderRead])
def list_orders(
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> list[Order]:
    return list(
        db.scalars(
            select(Order)
            .options(joinedload(Order.items))
            .where(Order.user_id == user.id)
            .order_by(Order.created_at.desc())
        ).unique().all()
    )


@router.get("/orders/{order_id}", response_model=OrderRead)
def get_order(
    order_id: int,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> Order:
    order = db.scalar(
        select(Order)
        .options(joinedload(Order.items))
        .where(Order.id == order_id, Order.user_id == user.id)
    )
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")
    return order


@router.get("/orders/{order_id}/timeline", response_model=list[OrderTimelineEntry])
def order_timeline(
    order_id: int,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> list[OrderStatusHistory]:
    order_id = db.scalar(
        select(Order.id).where(Order.id == order_id, Order.user_id == user.id)
    )
    if order_id is None:
        raise HTTPException(status_code=404, detail="Order not found")
    return list(
        db.scalars(
            select(OrderStatusHistory)
            .where(OrderStatusHistory.order_id == order_id)
            .order_by(OrderStatusHistory.created_at, OrderStatusHistory.id)
        ).all()
    )


@router.post("/orders/{order_id}/cancel", response_model=OrderRead)
def cancel_order(
    order_id: int,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> Order:
    order = db.scalar(
        select(Order)
        .options(joinedload(Order.items))
        .where(Order.id == order_id, Order.user_id == user.id)
    )
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")
    if order.payment_method == "razorpay":
        raise HTTPException(
            status_code=409,
            detail="Online payment orders cannot be cancelled until refund handling is available",
        )
    if order.status != "confirmed" or order.payment_status != "pending":
        raise HTTPException(status_code=409, detail="This order can no longer be cancelled online")
    order.status = "cancelled"
    db.add(OrderStatusHistory(order_id=order.id, changed_by_user_id=user.id, status="cancelled"))
    queue_customer_notification(
        db,
        user_id=order.user_id,
        event_key=f"order:{order.id}:status:cancelled",
        event_type="order_status",
        title="Order cancelled",
        body=f"Your order {order.order_number} has been cancelled.",
    )
    for item in order.items:
        inventory = db.scalar(select(Inventory).where(Inventory.product_id == item.product_id))
        if inventory is not None:
            inventory.on_hand += item.quantity
            db.add(InventoryTransaction(
                product_id=item.product_id,
                order_id=order.id,
                quantity_delta=item.quantity,
                reason="cancellation",
            ))
    delivery = db.scalar(select(Delivery).where(Delivery.order_id == order.id))
    if delivery:
        delivery.status = "cancelled"
    db.commit()
    return order
