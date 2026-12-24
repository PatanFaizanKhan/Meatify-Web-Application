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
from app.security import require_roles

router = APIRouter(prefix="/delivery", tags=["delivery operations"])


class DeliveryStatusWrite(BaseModel):
    status: Literal["accepted", "out_for_delivery", "delivered"]
    note: str = Field(default="", max_length=300)


class DeliveryRead(BaseModel):
    id: int
    order_id: int
    partner_user_id: int | None
    status: str
    assigned_at: datetime | None
    delivered_at: datetime | None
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
        ("ready_for_pickup", "accepted"),
        ("accepted", "out_for_delivery"),
        ("assigned", "out_for_delivery"),
        ("ready_for_pickup", "out_for_delivery"),
        ("out_for_delivery", "delivered"),
    }
    if (delivery.status, payload.status) not in transitions:
        raise HTTPException(status_code=409, detail="Invalid delivery status transition")
    if payload.status == "out_for_delivery" and delivery.order.status != "ready_for_pickup":
        raise HTTPException(status_code=409, detail="Order is not ready for pickup")
    if payload.status == "delivered" and delivery.order.payment_method == "razorpay" and delivery.order.payment_status != "paid":
        raise HTTPException(status_code=409, detail="Online payment must be captured before delivery completion")
    delivery.status = payload.status
    if payload.status != "accepted":
        delivery.order.status = payload.status
    if payload.status == "delivered":
        delivery.delivered_at = datetime.now(timezone.utc)
        if delivery.order.payment_method == "cod":
            delivery.order.payment_status = "paid"
    db.add(OrderStatusHistory(
        order_id=delivery.order_id,
        changed_by_user_id=partner.id,
        status=payload.status,
        note=payload.note,
    ))
    db.commit()
    db.refresh(delivery)
    return delivery
