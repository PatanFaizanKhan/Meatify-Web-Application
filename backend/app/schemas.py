from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class CategoryRead(BaseModel):
    id: int
    name: str
    slug: str
    description: str
    image_url: str
    image_alt: str
    sort_order: int
    is_active: bool

    model_config = ConfigDict(from_attributes=True)


class SubcategoryRead(BaseModel):
    id: int
    category_id: int
    name: str
    slug: str
    image_url: str
    image_alt: str
    sort_order: int
    is_active: bool

    model_config = ConfigDict(from_attributes=True)


class ProductImageRead(BaseModel):
    id: int
    image_url: str
    alt_text: str
    sort_order: int

    model_config = ConfigDict(from_attributes=True)


class ProductRead(BaseModel):
    id: int
    name: str
    slug: str
    description: str
    image_url: str
    subcategory: str
    subcategory_id: int | None
    subcategory_image_url: str
    subcategory_image_alt: str
    variation_group: str
    price_paise: int = Field(ge=0)
    compare_at_price_paise: int | None = Field(default=None, ge=0)
    unit_label: str
    available_quantity: int = Field(ge=0)
    is_active: bool
    sort_order: int
    category: CategoryRead
    images: list[ProductImageRead] = Field(default_factory=list)

    model_config = ConfigDict(from_attributes=True)


class ProductList(BaseModel):
    items: list[ProductRead]
    total: int


class ProductDetailRead(ProductRead):
    variations: list[ProductRead] = Field(default_factory=list)


class ServiceabilityRead(BaseModel):
    pincode: str
    serviceable: bool
    area: str | None = None
    city: str | None = None
    state: str | None = None
    delivery_fee_paise: int | None = None
    minimum_order_paise: int | None = None
    free_delivery_threshold_paise: int | None = None
    estimated_delivery_minutes: int | None = None


class OfferRead(BaseModel):
    code: str
    description: str
    discount_type: str
    discount_value: int
    max_discount_paise: int | None
    minimum_order_paise: int
    expires_at: datetime | None

    model_config = ConfigDict(from_attributes=True)
