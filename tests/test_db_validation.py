"""PostgreSQL database validation & API-vs-DB reconciliation tests."""

import uuid
import pytest


@pytest.mark.db_validation
def test_product_crud_persists_accurately_in_postgres(auth_client, db_client):
    client, _ = auth_client
    sku = f"SKU-DB-{uuid.uuid4().hex[:6].upper()}"

    create_resp = client.post(
        "/api/products",
        json={"sku": sku, "name": "DB Verified Keyboard", "category": "Electronics", "price": 125.50, "stock": 25},
    )
    assert create_resp.status_code == 201
    api_prod = create_resp.json()

    db_row = db_client.fetch_one("SELECT id, sku, name, category, price, stock FROM products WHERE id = %s", (api_prod["id"],))
    assert db_row is not None
    assert db_row["sku"] == api_prod["sku"]
    assert db_row["name"] == api_prod["name"]
    assert float(db_row["price"]) == api_prod["price"]
    assert db_row["stock"] == api_prod["stock"]

    # Update via API and verify DB record reflects update
    client.put(f"/api/products/{api_prod['id']}", json={"price": 110.00, "stock": 18})
    updated_row = db_client.fetch_one("SELECT price, stock FROM products WHERE id = %s", (api_prod["id"],))
    assert float(updated_row["price"]) == 110.00
    assert updated_row["stock"] == 18

    # Delete via API and verify DB record is removed
    client.delete(f"/api/products/{api_prod['id']}")
    deleted_row = db_client.fetch_one("SELECT id FROM products WHERE id = %s", (api_prod["id"],))
    assert deleted_row is None


@pytest.mark.db_validation
def test_order_transaction_updates_stock_items_and_audit_log(auth_client, db_client):
    client, user = auth_client
    sku = f"SKU-TX-{uuid.uuid4().hex[:6].upper()}"
    prod = client.post(
        "/api/products",
        json={"sku": sku, "name": "Transactional Mouse", "category": "Electronics", "price": 50.00, "stock": 10},
    ).json()

    order_resp = client.post("/api/orders", json={"items": [{"product_id": prod["id"], "quantity": 3}]})
    assert order_resp.status_code == 201
    order = order_resp.json()

    # 1. Verify order row matches API response
    db_order = db_client.fetch_one("SELECT id, user_id, status, total_amount FROM orders WHERE id = %s", (order["id"],))
    assert db_order is not None
    assert db_order["user_id"] == user["id"]
    assert float(db_order["total_amount"]) == order["total_amount"] == 150.00

    # 2. Verify stock was atomically decremented in PostgreSQL (10 - 3 = 7)
    db_prod = db_client.fetch_one("SELECT stock FROM products WHERE id = %s", (prod["id"],))
    assert db_prod["stock"] == 7

    # 3. Verify order_items and audit_logs exist
    db_items = db_client.fetch_all("SELECT product_id, quantity, unit_price FROM order_items WHERE order_id = %s", (order["id"],))
    assert len(db_items) == 1
    assert db_items[0]["quantity"] == 3

    audit = db_client.fetch_one(
        "SELECT action FROM audit_logs WHERE entity_type = 'order' AND entity_id = %s",
        (order["id"],),
    )
    assert audit is not None and audit["action"] == "CREATED"


@pytest.mark.db_validation
def test_failed_order_rolls_back_database_transaction(auth_client, db_client):
    client, _ = auth_client
    sku = f"SKU-RB-{uuid.uuid4().hex[:6].upper()}"
    prod = client.post(
        "/api/products",
        json={"sku": sku, "name": "Rollback Item", "category": "Accessories", "price": 20.00, "stock": 2},
    ).json()

    # Attempt order exceeding stock -> 409 Conflict
    resp = client.post("/api/orders", json={"items": [{"product_id": prod["id"], "quantity": 5}]})
    assert resp.status_code == 409

    # Stock must remain untouched (2)
    db_prod = db_client.fetch_one("SELECT stock FROM products WHERE id = %s", (prod["id"],))
    assert db_prod["stock"] == 2


@pytest.mark.db_validation
def test_database_integrity_and_reconciliation_checks(db_client):
    """Run SQL reconciliation checks to ensure zero order-total mismatches, orphan items, or missing audit logs."""
    mismatches = db_client.fetch_all(
        """
        SELECT o.id
        FROM orders o
        LEFT JOIN order_items oi ON o.id = oi.order_id
        GROUP BY o.id, o.total_amount
        HAVING o.total_amount <> COALESCE(SUM(oi.quantity * oi.unit_price), 0)
        """
    )
    assert mismatches == [], f"Order total mismatches detected: {mismatches}"

    orphans = db_client.fetch_all(
        """
        SELECT oi.id
        FROM order_items oi
        LEFT JOIN orders o ON oi.order_id = o.id
        WHERE o.id IS NULL
        """
    )
    assert orphans == [], f"Orphan order_items detected: {orphans}"

    missing_audits = db_client.fetch_all(
        """
        SELECT o.id
        FROM orders o
        LEFT JOIN audit_logs a ON a.entity_type = 'order' AND a.entity_id = o.id
        WHERE a.id IS NULL
        """
    )
    assert missing_audits == [], f"Orders missing audit_logs: {missing_audits}"
