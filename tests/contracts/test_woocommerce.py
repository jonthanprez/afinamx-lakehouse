"""Unit tests for shared WooCommerce REST API v3 contracts."""

from datetime import UTC, datetime
from decimal import Decimal

import pytest
from pydantic import ValidationError

from src.contracts.woocommerce import (
    BillingAddress,
    CouponLine,
    Customer,
    LineItem,
    Order,
    OrderStatus,
    Product,
    ProductCategory,
    ProductStatus,
    ShippingLine,
    StockStatus,
)


def test_customer_preserves_dirty_fields_and_extra_keys() -> None:
    payload = {
        "id": 10,
        "email": "  Juan.Perez@Example.COM ",
        "first_name": "Juan",
        "last_name": "Pérez",
        "billing": {
            "phone": "+52 (55) 1234-5678",
            "email": "  Juan.Perez@Example.COM ",
        },
        "date_created_gmt": "2026-01-15T10:00:00Z",
        "date_modified_gmt": "2026-01-16T12:30:00Z",
        "meta_data": [{"key": "loyalty_tier", "value": "gold"}],
    }

    customer = Customer.model_validate(payload)

    assert customer.email == "  Juan.Perez@Example.COM "
    assert customer.billing.phone == "+52 (55) 1234-5678"
    assert customer.shipping.country == "MX"
    dumped = customer.model_dump(mode="json")
    assert dumped["meta_data"] == [{"key": "loyalty_tier", "value": "gold"}]


def test_product_handles_empty_price_strings_and_defaults() -> None:
    payload = {
        "id": 42,
        "name": "Playera Variable",
        "sku": "PLY-VAR-001",
        "type": "variable",
        "status": "draft",
        "price": "",
        "regular_price": "",
        "sale_price": "",
        "stock_quantity": None,
        "stock_status": "instock",
        "categories": [{"id": 1, "name": "Ropa", "slug": "ropa"}],
        "date_created_gmt": "2026-01-10T08:00:00Z",
        "date_modified_gmt": "2026-01-10T08:00:00Z",
    }

    product = Product.model_validate(payload)

    assert product.type == "variable"
    assert product.status is ProductStatus.DRAFT
    assert product.stock_status is StockStatus.INSTOCK
    assert product.price is None
    assert product.regular_price is None
    assert product.sale_price is None
    assert product.categories == [ProductCategory(id=1, name="Ropa", slug="ropa")]


def test_order_guest_checkout_taxes_and_decimal_json_serialization() -> None:
    now = datetime(2026, 2, 15, 18, 0, 0, tzinfo=UTC)
    order = Order(
        id=1001,
        customer_id=0,
        status=OrderStatus.COMPLETED,
        currency="MXN",
        prices_include_tax=True,
        discount_total=Decimal("50.00"),
        shipping_total=Decimal("100.00"),
        shipping_tax=Decimal("16.00"),
        total_tax=Decimal("96.00"),
        total=Decimal("696.00"),
        payment_method="stripe",
        payment_method_title="Tarjeta de crédito",
        billing=BillingAddress(
            first_name="Ana",
            email="ana@example.com",
            city="CDMX",
        ),
        line_items=[
            LineItem(
                id=5001,
                product_id=101,
                variation_id=0,
                name="Cafetera",
                sku="CAF-001",
                quantity=1,
                price=Decimal("550.00"),
                subtotal=Decimal("550.00"),
                subtotal_tax=Decimal("88.00"),
                total=Decimal("500.00"),
                total_tax=Decimal("80.00"),
            )
        ],
        coupon_lines=[
            CouponLine(
                id=5002,
                code="QUINCENA50",
                discount=Decimal("50.00"),
                discount_tax=Decimal("8.00"),
            )
        ],
        shipping_lines=[
            ShippingLine(
                id=5003,
                method_id="flat_rate",
                method_title="Envío estándar",
                total=Decimal("100.00"),
                total_tax=Decimal("16.00"),
            )
        ],
        date_created_gmt=now,
        date_modified_gmt=now,
        date_completed_gmt=now,
    )

    as_json = order.model_dump(mode="json")

    assert as_json["customer_id"] == 0
    assert as_json["status"] == "completed"
    assert as_json["total"] == "696.00"
    assert as_json["total_tax"] == "96.00"
    assert as_json["line_items"][0]["total"] == "500.00"
    assert as_json["line_items"][0]["variation_id"] == 0


def test_order_rejects_negative_customer_id_or_invalid_status() -> None:
    now = datetime(2026, 2, 15, 18, 0, 0, tzinfo=UTC)

    with pytest.raises(ValidationError):
        Order(
            id=1,
            customer_id=-1,
            status=OrderStatus.PENDING,
            total=Decimal("100.00"),
            date_created_gmt=now,
            date_modified_gmt=now,
        )

    with pytest.raises(ValidationError):
        Order.model_validate(
            {
                "id": 1,
                "customer_id": 0,
                "status": "unknown_status",
                "total": "100.00",
                "date_created_gmt": now.isoformat(),
                "date_modified_gmt": now.isoformat(),
            }
        )
