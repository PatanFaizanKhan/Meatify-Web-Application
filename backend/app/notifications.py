from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Coupon, CustomerNotification, NotificationPreference, User


def _as_utc(value: datetime) -> datetime:
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)


def queue_customer_notification(
    db: Session,
    *,
    user_id: int,
    event_key: str,
    event_type: str,
    title: str,
    body: str,
) -> None:
    db.add(CustomerNotification(
        user_id=user_id,
        event_key=event_key,
        event_type=event_type,
        title=title,
        body=body,
    ))


def queue_opted_in_offer_notifications(db: Session, coupon: Coupon) -> None:
    now = datetime.now(timezone.utc)
    if (
        not coupon.is_active
        or (coupon.starts_at is not None and _as_utc(coupon.starts_at) > now)
        or (coupon.expires_at is not None and _as_utc(coupon.expires_at) <= now)
        or (coupon.usage_limit is not None and coupon.usage_count >= coupon.usage_limit)
    ):
        return
    customers = db.scalars(
        select(User.id)
        .join(NotificationPreference, NotificationPreference.user_id == User.id)
        .where(
            User.role == "customer",
            User.is_active.is_(True),
            NotificationPreference.promotional_offers_enabled.is_(True),
        )
    ).all()
    for customer_id in customers:
        queue_customer_notification(
            db,
            user_id=customer_id,
            event_key=f"promotion:coupon:{coupon.id}",
            event_type="promotion",
            title="A new MEATIFY offer is available",
            body=f"{coupon.code}: {coupon.description or 'View current offer details in your account.'}",
        )
