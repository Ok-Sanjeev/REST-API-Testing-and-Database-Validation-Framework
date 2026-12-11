"""API tests for Orders creation, retrieval, stock checks, and error handling."""

import uuid
import pytest
from schemas.api_schemas import ERROR_SCHEMA, ORDER_SCHEMA
from utils.schema_validator import assert_valid_schema


@pytest.mark.crud
def test_create_and_fetch_order(auth_client):
    client, user = auth_client
    sku = f"SKU-ORD-{uuid.uuid4().hex[:6].upper()}"
    prod = client.post(
        "/api/products",
        json={"sku": sku, "name": "Order Test Monitor", "category": "Electronics", "price": 200.00, "stock": 10},
    ).json()

    order_resp = client.post("/api/orders", json={"items": [{"product_id": prod["id"], "quantity": 2}]})
    assert order_resp.status_code == 201
    order = order_resp.json()
    assert_valid_schema(order, ORDER_SCHEMA)
    assert order["user_id"] == user["id"]
    assert order["total_amount"] == 400.00
    assert order["status"] == "CONFIRMED"

    get_resp = client.get(f"/api/orders/{order['id']}")
    assert get_resp.status_code == 200
    assert_valid_schema(get_resp.json(), ORDER_SCHEMA)


@pytest.mark.error_handling
def test_order_insufficient_stock_returns_409(auth_client):
    client, _ = auth_client
    sku = f"SKU-LOW-{uuid.uuid4().hex[:6].upper()}"
    prod = client.post(
        "/api/products",
        json={"sku": sku, "name": "Low Stock SSD", "category": "Electronics", "price": 99.00, "stock": 1},
    ).json()

    resp = client.post("/api/orders", json={"items": [{"product_id": prod["id"], "quantity": 5}]})
    assert resp.status_code == 409
    assert_valid_schema(resp.json(), ERROR_SCHEMA)


@pytest.mark.error_handling
@pytest.mark.parametrize(
    "payload,expected_status",
    [
        ({}, 400),
        ({"items": []}, 400),
        ({"items": [{"product_id": 1, "quantity": 0}]}, 422),
        ({"items": [{"product_id": 999999, "quantity": 1}]}, 404),
    ],
)
def test_order_invalid_inputs(auth_client, payload, expected_status):
    client, _ = auth_client
    resp = client.post("/api/orders", json=payload)
    assert resp.status_code == expected_status
    assert_valid_schema(resp.json(), ERROR_SCHEMA)
