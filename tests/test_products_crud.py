"""API tests for Products CRUD, query parameters, JSON schemas, and error handling."""

import uuid
import pytest
from schemas.api_schemas import ERROR_SCHEMA, PRODUCT_LIST_SCHEMA, PRODUCT_SCHEMA
from utils.schema_validator import assert_valid_schema


@pytest.mark.crud
def test_list_products_with_query_params(api_client):
    resp = api_client.get("/api/products", params={"category": "Electronics", "min_price": 40, "max_price": 100, "limit": 10})
    assert resp.status_code == 200
    body = resp.json()
    assert_valid_schema(body, PRODUCT_LIST_SCHEMA)
    assert all(item["category"] == "Electronics" and 40 <= item["price"] <= 100 for item in body["items"])


@pytest.mark.crud
def test_products_full_crud_lifecycle(auth_client):
    client, _ = auth_client
    sku = f"SKU-TEST-{uuid.uuid4().hex[:6].upper()}"

    # Create
    create_resp = client.post(
        "/api/products",
        json={"sku": sku, "name": "QA Test Microphone", "category": "Audio", "price": 79.99, "stock": 12},
    )
    assert create_resp.status_code == 201
    created = create_resp.json()
    assert_valid_schema(created, PRODUCT_SCHEMA)
    pid = created["id"]

    # Read
    get_resp = client.get(f"/api/products/{pid}")
    assert get_resp.status_code == 200
    assert get_resp.json()["sku"] == sku

    # Update
    put_resp = client.put(f"/api/products/{pid}", json={"price": 69.99, "stock": 15})
    assert put_resp.status_code == 200
    assert put_resp.json()["price"] == 69.99
    assert put_resp.json()["stock"] == 15

    # Delete
    del_resp = client.delete(f"/api/products/{pid}")
    assert del_resp.status_code == 200
    assert del_resp.json()["deleted_id"] == pid

    # Verify 404 after delete
    after_del = client.get(f"/api/products/{pid}")
    assert after_del.status_code == 404
    assert_valid_schema(after_del.json(), ERROR_SCHEMA)


@pytest.mark.error_handling
@pytest.mark.parametrize(
    "params",
    [
        {"limit": 0},
        {"limit": 101},
        {"offset": -1},
        {"min_price": "not_a_number"},
    ],
)
def test_list_products_invalid_query_params(api_client, params):
    resp = api_client.get("/api/products", params=params)
    assert resp.status_code == 400
    assert_valid_schema(resp.json(), ERROR_SCHEMA)


@pytest.mark.error_handling
def test_create_product_negative_price_returns_422(auth_client):
    client, _ = auth_client
    resp = client.post(
        "/api/products",
        json={"sku": f"SKU-BAD-{uuid.uuid4().hex[:4]}", "name": "Bad Item", "category": "Audio", "price": -5.0, "stock": 5},
    )
    assert resp.status_code == 422
    assert_valid_schema(resp.json(), ERROR_SCHEMA)
