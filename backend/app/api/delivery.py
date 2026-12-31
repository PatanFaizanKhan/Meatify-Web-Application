from datetime import datetime, timezone
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.api.commerce import OrderRead
from app.models import Delivery, Order, OrderStatusHistory, User
from app.notifications import queue_customer_notification
from app.security import require_roles

router = APIRouter(prefix="/delivery", tags=["delivery operations"])


class DeliveryStatusWrite(BaseModel):
    status: Literal["accepted", "picked_up", "out_for_delivery", "delivered", "failed"]
    note: str = Field(default="", max_length=300)
    cod_collected: bool = False
    failure_reason: str = Field(default="", max_length=300)


class DeliveryRead(BaseModel):
    id: int
    order_id: int
    partner_user_id: int | None
    status: str
    assigned_at: datetime | None
    delivered_at: datetime | None
    failure_reason: str | None = None
    cod_collected: bool = False
    cod_collected_at: datetime | None = None
    cod_collected_by_user_id: int | None = None
    order: OrderRead

    model_config = ConfigDict(from_attributes=True)


@router.get("/assignments", response_model=list[DeliveryRead])
def assignments(
    partner: Annotated[User, Depends(require_roles("delivery"))],
    db: Annotated[Session, Depends(get_db)],
) -> list[Delivery]:
    return list(
        db.scalars(
            select(Delivery)
            .options(joinedload(Delivery.order).joinedload(Order.items))
            .where(Delivery.partner_user_id == partner.id)
            .order_by(Delivery.assigned_at.desc())
        ).unique().all()
    )


@router.patch("/assignments/{delivery_id}/status", response_model=DeliveryRead)
def update_delivery_status(
    delivery_id: int,
    payload: DeliveryStatusWrite,
    partner: Annotated[User, Depends(require_roles("delivery"))],
    db: Annotated[Session, Depends(get_db)],
) -> Delivery:
    delivery = db.scalar(
        select(Delivery)
        .options(joinedload(Delivery.order))
        .where(Delivery.id == delivery_id, Delivery.partner_user_id == partner.id)
    )
    if delivery is None:
        raise HTTPException(status_code=404, detail="Assigned delivery not found")
    transitions = {
        ("assigned", "accepted"),
        ("accepted", "picked_up"),
        ("picked_up", "out_for_delivery"),
        ("out_for_delivery", "delivered"),
        ("out_for_delivery", "failed"),
    }
    if (delivery.status, payload.status) not in transitions:
        raise HTTPException(status_code=409, detail="Invalid delivery status transition")
    if payload.status == "picked_up" and delivery.order.status != "ready_for_pickup":
        raise HTTPException(status_code=409, detail="Order is not ready for pickup")
    if payload.status == "out_for_delivery" and delivery.order.status != "picked_up":
        raise HTTPException(status_code=409, detail="Order must be picked up before going out for delivery")
    if payload.status in {"delivered", "failed"} and delivery.order.status != "out_for_delivery":
        raise HTTPException(status_code=409, detail="Order must be out for delivery before completion")
    if payload.status == "delivered" and delivery.order.payment_method == "razorpay" and delivery.order.payment_status != "paid":
        raise HTTPException(status_code=409, detail="Online payment must be captured before delivery completion")
    if payload.status == "failed" and not payload.failure_reason.strip():
        raise HTTPException(status_code=422, detail="A failure reason is required")
    if payload.status == "delivered" and delivery.order.payment_method == "cod":
        if delivery.cod_collected:
            raise HTTPException(status_code=409, detail="COD payment has already been confirmed")
        if not payload.cod_collected:
            raise HTTPException(status_code=422, detail="Confirm that the COD payment was collected")
        if delivery.order.payment_status == "paid":
            raise HTTPException(status_code=409, detail="Payment is already recorded as paid")
    delivery.status = payload.status
    if payload.status != "accepted":
        delivery.order.status = payload.status
    if payload.status == "delivered":
        delivery.delivered_at = datetime.now(timezone.utc)
        if delivery.order.payment_method == "cod":
            delivery.cod_collected = True
            delivery.cod_collected_at = datetime.now(timezone.utc)
            delivery.cod_collected_by_user_id = partner.id
            delivery.order.payment_status = "paid"
    if payload.status == "failed":
        delivery.failure_reason = payload.failure_reason.strip()
        delivery.order.status = "cancelled"
    db.add(OrderStatusHistory(
        order_id=delivery.order_id,
        changed_by_user_id=partner.id,
        status=payload.status,
        note=payload.note,
    ))
    event_type = "delivery_update" if payload.status in {
        "picked_up",
        "out_for_delivery",
        "delivered",
        "failed",
    } else "order_status"
    queue_customer_notification(
        db,
        user_id=delivery.order.user_id,
        event_key=f"delivery:{delivery.id}:{payload.status}",
        event_type=event_type,
        title=f"Delivery {payload.status.replace('_', ' ')}",
        body=f"Delivery update for order {delivery.order.order_number}: {payload.status.replace('_', ' ')}.",
    )
    db.commit()
    db.refresh(delivery)
    return delivery
