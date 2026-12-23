from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import ServiceablePincode


def resolve_service_area(db: Session, pincode: str) -> ServiceablePincode | None:
    return db.scalar(select(ServiceablePincode).where(ServiceablePincode.pincode == pincode))


def delivery_fee_paise(area: ServiceablePincode, subtotal_paise: int) -> int:
    threshold = area.free_delivery_threshold_paise
    if threshold is not None and subtotal_paise >= threshold:
        return 0
    return area.delivery_fee_paise
