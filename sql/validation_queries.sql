-- PostgreSQL Data Integrity & API-vs-DB Reconciliation Queries

-- 1. Detect order total mismatches (orders.total_amount vs SUM(order_items.quantity * unit_price))
SELECT
    o.id AS order_id,
    o.total_amount AS recorded_total,
    COALESCE(SUM(oi.quantity * oi.unit_price), 0) AS calculated_total,
    (o.total_amount - COALESCE(SUM(oi.quantity * oi.unit_price), 0)) AS discrepancy
FROM orders o
LEFT JOIN order_items oi ON o.id = oi.order_id
GROUP BY o.id, o.total_amount
HAVING o.total_amount <> COALESCE(SUM(oi.quantity * oi.unit_price), 0);

-- 2. Detect orphan order_items referencing missing orders or products
SELECT oi.id, oi.order_id, oi.product_id
FROM order_items oi
LEFT JOIN orders o ON oi.order_id = o.id
LEFT JOIN products p ON oi.product_id = p.id
WHERE o.id IS NULL OR p.id IS NULL;

-- 3. Verify every order has a corresponding audit_log transaction entry
SELECT o.id AS order_id, o.status, o.created_at
FROM orders o
LEFT JOIN audit_logs a ON a.entity_type = 'order' AND a.entity_id = o.id
WHERE a.id IS NULL;

-- 4. Check for negative stock or invalid prices
SELECT id, sku, name, price, stock
FROM products
WHERE stock < 0 OR price < 0;

-- 5. Reconcile user order counts and total spend
SELECT
    u.id AS user_id,
    u.email,
    COUNT(o.id) AS total_orders,
    COALESCE(SUM(CASE WHEN o.status <> 'CANCELLED' THEN o.total_amount ELSE 0 END), 0) AS net_spend
FROM users u
LEFT JOIN orders o ON u.id = o.user_id
GROUP BY u.id, u.email
ORDER BY u.id;
