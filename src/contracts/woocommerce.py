"""Shared Pydantic v2 contracts mirroring WooCommerce REST API v3 payloads.

These models are shared by both the local simulator (producer) and the ingestion
client (consumer). They intentionally use ``extra="allow"`` and avoid cleansing
business fields (such as emails or phone numbers) or enforcing strict business
invariants so raw payloads pass through to the Bronze layer intact; cleansing
and deduplication happen in Silver, while synthetic data invariants are enforced
by the simulator engine and its test suite.
"""

from datetime import datetime
from decimal import Decimal
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, field_validator


class WooCommerceModel(BaseModel):
    """Base contract allowing unknown fields for Bronze schema evolution."""

    model_config = ConfigDict(extra="allow")


class ProductStatus(StrEnum):
    """WooCommerce product lifecycle statuses."""

    PUBLISH = "publish"
    DRAFT = "draft"
    PENDING = "pending"
    PRIVATE = "private"
    TRASH = "trash"


class StockStatus(StrEnum):
    """WooCommerce inventory availability statuses."""

    INSTOCK = "instock"
    OUTOFSTOCK = "outofstock"
    ONBACKORDER = "onbackorder"


class OrderStatus(StrEnum):
    """WooCommerce order lifecycle statuses."""

    PENDING = "pending"
    PROCESSING = "processing"
    ON_HOLD = "on-hold"
    COMPLETED = "completed"
    CANCELLED = "cancelled"
    REFUNDED = "refunded"
    FAILED = "failed"


class ShippingAddress(WooCommerceModel):
    """Shipping address embedded in customers and orders."""

    first_name: str = ""
    last_name: str = ""
    address_1: str = ""
    address_2: str = ""
    city: str = ""
    state: str = ""
    postcode: str = ""
    country: str = "MX"


class BillingAddress(ShippingAddress):
    """Billing address extending shipping fields with contact info."""

    email: str = ""
    phone: str = ""


class ProductCategory(WooCommerceModel):
    """Category reference embedded in a WooCommerce product."""

    id: int = Field(ge=1)
    name: str
    slug: str


class Customer(WooCommerceModel):
    """WooCommerce REST API v3 customer resource (``/wp-json/wc/v3/customers``)."""

    id: int = Field(ge=1)
    email: str
    first_name: str = ""
    last_name: str = ""
    username: str = ""
    billing: BillingAddress = Field(default_factory=BillingAddress)
    shipping: ShippingAddress = Field(default_factory=ShippingAddress)
    date_created_gmt: datetime
    date_modified_gmt: datetime


class Product(WooCommerceModel):
    """WooCommerce REST API v3 product resource (``/wp-json/wc/v3/products``)."""

    id: int = Field(ge=1)
    name: str
    sku: str
    type: str = "simple"
    status: ProductStatus = ProductStatus.PUBLISH
    price: Decimal | None = Field(default=None, ge=Decimal("0"))
    regular_price: Decimal | None = Field(default=None, ge=Decimal("0"))
    sale_price: Decimal | None = Field(default=None, ge=Decimal("0"))
    manage_stock: bool = True
    stock_quantity: int | None = Field(default=None, ge=0)
    stock_status: StockStatus = StockStatus.INSTOCK
    categories: list[ProductCategory] = Field(default_factory=list)
    date_created_gmt: datetime
    date_modified_gmt: datetime

    @field_validator("price", "regular_price", "sale_price", mode="before")
    @classmethod
    def _empty_str_to_none(cls, value: object) -> object:
        """WooCommerce returns empty strings for unset prices (e.g. draft/variable)."""
        if value == "":
            return None
        return value


class LineItem(WooCommerceModel):
    """Single item within an order, preserving the unit price at purchase time."""

    id: int = Field(ge=1)
    product_id: int = Field(ge=1)
    variation_id: int = Field(default=0, ge=0)
    name: str
    sku: str = ""
    quantity: int = Field(ge=1)
    price: Decimal = Field(ge=Decimal("0"))
    subtotal: Decimal = Field(ge=Decimal("0"))
    subtotal_tax: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0"))
    total: Decimal = Field(ge=Decimal("0"))
    total_tax: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0"))


class CouponLine(WooCommerceModel):
    """Discount coupon applied to an order."""

    id: int = Field(ge=1)
    code: str
    discount: Decimal = Field(ge=Decimal("0"))
    discount_tax: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0"))


class ShippingLine(WooCommerceModel):
    """Shipping charge applied to an order."""

    id: int = Field(ge=1)
    method_id: str
    method_title: str
    total: Decimal = Field(ge=Decimal("0"))
    total_tax: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0"))


class Order(WooCommerceModel):
    """WooCommerce REST API v3 order resource (``/wp-json/wc/v3/orders``)."""

    id: int = Field(ge=1)
    customer_id: int = Field(ge=0)  # 0 = guest checkout
    status: OrderStatus
    currency: str = "MXN"
    prices_include_tax: bool = True
    discount_total: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0"))
    shipping_total: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0"))
    shipping_tax: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0"))
    total_tax: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0"))
    total: Decimal = Field(ge=Decimal("0"))
    payment_method: str = ""
    payment_method_title: str = ""
    billing: BillingAddress = Field(default_factory=BillingAddress)
    shipping: ShippingAddress = Field(default_factory=ShippingAddress)
    line_items: list[LineItem] = Field(default_factory=list)
    coupon_lines: list[CouponLine] = Field(default_factory=list)
    shipping_lines: list[ShippingLine] = Field(default_factory=list)
    date_created_gmt: datetime
    date_modified_gmt: datetime
    date_completed_gmt: datetime | None = None
