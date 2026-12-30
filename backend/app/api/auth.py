import hashlib
import logging
import re
import secrets
import smtplib
import ssl
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.models import Address, Order, PasswordResetToken, User
from app.security import (
    create_access_token,
    get_current_user,
    get_password_change_user,
    hash_password,
    verify_password,
)

router = APIRouter(prefix="/auth", tags=["authentication"])
logger = logging.getLogger(__name__)


class RegisterRequest(BaseModel):
    email: EmailStr
    phone: str = Field(pattern=r"^\+?[0-9]{10,15}$")
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(min_length=2, max_length=120)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        return value.strip().lower()

    @field_validator("phone", mode="before")
    @classmethod
    def normalize_phone(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value

    @field_validator("password")
    @classmethod
    def validate_password_complexity(cls, value: str) -> str:
        if (
            not re.search(r"[A-Z]", value)
            or not re.search(r"[0-9]", value)
            or not re.search(r"[^A-Za-z0-9]", value)
        ):
            raise ValueError(
                "Password must contain at least one uppercase letter, one numeric character, and one special character"
            )
        return value


class LoginRequest(BaseModel):
    email: EmailStr | None = None
    phone: str | None = Field(default=None, pattern=r"^\+?[0-9]{10,15}$")
    password: str = Field(min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr | None) -> EmailStr | None:
        return value.strip().lower() if value is not None else None

    @field_validator("phone", mode="before")
    @classmethod
    def normalize_phone(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value

    @model_validator(mode="after")
    def require_one_login_identifier(self) -> "LoginRequest":
        if (self.email is None) == (self.phone is None):
            raise ValueError("Provide either an email address or phone number")
        return self


class StaffLoginRequest(BaseModel):
    phone: str = Field(pattern=r"^\+?[0-9]{10,15}$")
    password: str = Field(min_length=1, max_length=128)

    @field_validator("phone", mode="before")
    @classmethod
    def normalize_phone(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value


class PasswordChangeRequest(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=8, max_length=128)

    @field_validator("new_password")
    @classmethod
    def validate_password_complexity(cls, value: str) -> str:
        if (
            not re.search(r"[A-Z]", value)
            or not re.search(r"[0-9]", value)
            or not re.search(r"[^A-Za-z0-9]", value)
        ):
            raise ValueError(
                "Password must contain at least one uppercase letter, one numeric character, and one special character"
            )
        return value


class PasswordResetRequest(BaseModel):
    email: EmailStr

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        return value.strip().lower()


class PasswordResetConfirm(BaseModel):
    token: str = Field(min_length=20, max_length=200)
    new_password: str = Field(min_length=8, max_length=128)

    @field_validator("new_password")
    @classmethod
    def validate_password_complexity(cls, value: str) -> str:
        if (
            not re.search(r"[A-Z]", value)
            or not re.search(r"[0-9]", value)
            or not re.search(r"[^A-Za-z0-9]", value)
        ):
            raise ValueError(
                "Password must contain at least one uppercase letter, one numeric character, and one special character"
            )
        return value


class ProfileUpdate(BaseModel):
    full_name: str = Field(min_length=2, max_length=120)

    @field_validator("full_name")
    @classmethod
    def normalize_full_name(cls, value: str) -> str:
        normalized = value.strip()
        if len(normalized) < 2:
            raise ValueError("Full name must contain at least 2 non-whitespace characters")
        return normalized


class UserRead(BaseModel):
    id: int
    email: EmailStr
    full_name: str
    phone: str | None
    role: str
    is_active: bool = True
    must_change_password: bool = False

    model_config = ConfigDict(from_attributes=True)


class TokenRead(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserRead


class AddressCreate(BaseModel):
    label: str = Field(default="Home", min_length=1, max_length=40)
    recipient_name: str = Field(min_length=2, max_length=120)
    phone: str = Field(pattern=r"^\+?[0-9]{10,15}$")
    line1: str = Field(min_length=3, max_length=240)
    line2: str = Field(default="", max_length=240)
    landmark: str = Field(default="", max_length=160)
    pincode: str = Field(pattern=r"^[0-9]{6}$")


class AddressRead(AddressCreate):
    id: int

    model_config = ConfigDict(from_attributes=True)


@router.post("/register", response_model=TokenRead, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, db: Annotated[Session, Depends(get_db)]) -> TokenRead:
    if db.scalar(select(User.id).where(User.email == payload.email)):
        raise HTTPException(status_code=409, detail="An account with this email already exists")
    if db.scalar(select(User.id).where(User.phone == payload.phone)):
        raise HTTPException(status_code=409, detail="An account with this phone number already exists")
    user = User(
        email=payload.email,
        phone=payload.phone,
        password_hash=hash_password(payload.password),
        full_name=payload.full_name.strip(),
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return TokenRead(access_token=create_access_token(user), user=user)


@router.post("/login", response_model=TokenRead)
def login(payload: LoginRequest, db: Annotated[Session, Depends(get_db)]) -> TokenRead:
    if payload.phone is not None:
        user = db.scalar(
            select(User).where(
                User.phone == payload.phone,
                User.role == "customer",
                User.is_active.is_(True),
            )
        )
    else:
        user = db.scalar(
            select(User).where(
                User.email == payload.email,
                User.role == "customer",
                User.is_active.is_(True),
            )
        )
    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Login identifier or password is incorrect")
    return TokenRead(access_token=create_access_token(user), user=user)


def _login_staff(
    payload: StaffLoginRequest,
    role: str,
    db: Session,
) -> TokenRead:
    user = db.scalar(
        select(User).where(
            User.phone == payload.phone,
            User.role == role,
            User.is_active.is_(True),
        )
    )
    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Phone number or password is incorrect")
    return TokenRead(access_token=create_access_token(user), user=user)


@router.post("/admin/login", response_model=TokenRead)
def admin_login(
    payload: StaffLoginRequest,
    db: Annotated[Session, Depends(get_db)],
) -> TokenRead:
    return _login_staff(payload, "admin", db)


@router.post("/delivery/login", response_model=TokenRead)
def delivery_login(
    payload: StaffLoginRequest,
    db: Annotated[Session, Depends(get_db)],
) -> TokenRead:
    return _login_staff(payload, "delivery", db)


def _send_password_reset_email(recipient: str, reset_url: str) -> None:
    settings = get_settings()
    if not settings.smtp_host or not settings.smtp_from_email:
        raise HTTPException(
            status_code=503,
            detail="Password recovery email is not configured",
        )
    message = EmailMessage()
    message["Subject"] = "Reset your MEATIFY password"
    message["From"] = settings.smtp_from_email
    message["To"] = recipient
    message.set_content(
        "A password reset was requested for your MEATIFY account.\n\n"
        f"Use this link within 30 minutes to set a new password:\n{reset_url}\n\n"
        "If you did not request this, you can ignore this email."
    )
    try:
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=10) as smtp:
            smtp.ehlo()
            smtp.starttls(context=ssl.create_default_context())
            smtp.ehlo()
            if settings.smtp_username:
                smtp.login(settings.smtp_username, settings.smtp_password)
            smtp.send_message(message)
    except (OSError, smtplib.SMTPException) as exc:
        raise HTTPException(
            status_code=502,
            detail="Password recovery email could not be sent",
        ) from exc


@router.post("/password/reset/request", status_code=status.HTTP_202_ACCEPTED)
def request_password_reset(
    payload: PasswordResetRequest,
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, str]:
    settings = get_settings()
    if not settings.smtp_host or not settings.smtp_from_email:
        raise HTTPException(
            status_code=503,
            detail="Password recovery email is not configured",
        )
    user = db.scalar(
        select(User).where(
            User.email == payload.email,
            User.role.in_(["customer", "admin", "delivery"]),
            User.is_active.is_(True),
        )
    )
    if user is not None:
        now = datetime.now(timezone.utc)
        token = secrets.token_urlsafe(32)
        db.execute(
            update(PasswordResetToken)
            .where(
                PasswordResetToken.user_id == user.id,
                PasswordResetToken.used_at.is_(None),
            )
            .values(used_at=now)
        )
        db.add(
            PasswordResetToken(
                user_id=user.id,
                token_hash=hashlib.sha256(token.encode()).hexdigest(),
                expires_at=now + timedelta(minutes=30),
            )
        )
        db.commit()
        reset_url = (
            f"{settings.public_storefront_url.rstrip('/')}/reset-password"
            f"?token={token}"
        )
        try:
            _send_password_reset_email(user.email, reset_url)
        except HTTPException as error:
            logger.error(
                "Account password recovery email delivery failed (%s)",
                type(error).__name__,
            )
    return {
        "message": "If an active account matches that email, password reset instructions will be sent."
    }


@router.post("/password/reset/confirm", response_model=TokenRead)
def confirm_password_reset(
    payload: PasswordResetConfirm,
    db: Annotated[Session, Depends(get_db)],
) -> TokenRead:
    now = datetime.now(timezone.utc)
    token_hash = hashlib.sha256(payload.token.encode()).hexdigest()
    reset_token = db.scalar(
        select(PasswordResetToken).where(
            PasswordResetToken.token_hash == token_hash,
            PasswordResetToken.used_at.is_(None),
            PasswordResetToken.expires_at > now,
        )
    )
    if reset_token is None:
        raise HTTPException(status_code=400, detail="Password reset link is invalid or expired")
    user = db.scalar(
        select(User).where(
            User.id == reset_token.user_id,
            User.role.in_(["customer", "admin", "delivery"]),
            User.is_active.is_(True),
        )
    )
    if user is None:
        raise HTTPException(status_code=400, detail="Password reset link is invalid or expired")
    consumed = db.execute(
        update(PasswordResetToken)
        .where(
            PasswordResetToken.id == reset_token.id,
            PasswordResetToken.used_at.is_(None),
            PasswordResetToken.expires_at > now,
        )
        .values(used_at=now)
        .execution_options(synchronize_session=False)
    )
    if consumed.rowcount != 1:
        db.rollback()
        raise HTTPException(status_code=400, detail="Password reset link is invalid or expired")
    user.password_hash = hash_password(payload.new_password)
    user.must_change_password = False
    user.token_version += 1
    db.commit()
    db.refresh(user)
    return TokenRead(access_token=create_access_token(user), user=user)


@router.post("/password/change", response_model=TokenRead)
def change_password(
    payload: PasswordChangeRequest,
    user: Annotated[User, Depends(get_password_change_user)],
    db: Annotated[Session, Depends(get_db)],
) -> TokenRead:
    if not verify_password(payload.current_password, user.password_hash):
        raise HTTPException(status_code=401, detail="Current password is incorrect")
    user.password_hash = hash_password(payload.new_password)
    user.must_change_password = False
    user.token_version += 1
    db.commit()
    db.refresh(user)
    return TokenRead(access_token=create_access_token(user), user=user)


@router.get("/me", response_model=UserRead)
def get_profile(user: Annotated[User, Depends(get_current_user)]) -> User:
    return user


@router.patch("/me", response_model=UserRead)
def update_profile(
    payload: ProfileUpdate,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> User:
    if user.role != "customer":
        raise HTTPException(status_code=403, detail="Only customer profiles can be edited here")
    user.full_name = payload.full_name
    db.commit()
    db.refresh(user)
    return user


@router.get("/addresses", response_model=list[AddressRead])
def list_addresses(
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> list[Address]:
    return list(db.scalars(select(Address).where(Address.user_id == user.id).order_by(Address.id)).all())


@router.post("/addresses", response_model=AddressRead, status_code=status.HTTP_201_CREATED)
def create_address(
    payload: AddressCreate,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> Address:
    address = Address(user_id=user.id, **payload.model_dump())
    db.add(address)
    db.commit()
    db.refresh(address)
    return address


@router.patch("/addresses/{address_id}", response_model=AddressRead)
def update_address(
    address_id: int,
    payload: AddressCreate,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> Address:
    address = db.scalar(
        select(Address).where(Address.id == address_id, Address.user_id == user.id)
    )
    if address is None:
        raise HTTPException(status_code=404, detail="Address not found")
    for field, value in payload.model_dump().items():
        setattr(address, field, value)
    db.commit()
    db.refresh(address)
    return address


@router.delete("/addresses/{address_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_address(
    address_id: int,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> None:
    address = db.scalar(select(Address).where(Address.id == address_id, Address.user_id == user.id))
    if address is None:
        raise HTTPException(status_code=404, detail="Address not found")
    if db.scalar(select(Order.id).where(Order.address_id == address.id).limit(1)) is not None:
        raise HTTPException(status_code=409, detail="This address is linked to an order and cannot be removed")
    db.delete(address)
    db.commit()
