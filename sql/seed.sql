-- Seed data for reproducible API & PostgreSQL validation tests
INSERT INTO products (sku, name, category, price, stock)
VALUES
    ('SKU-KB-001', 'Mechanical Keyboard Pro', 'Electronics', 89.99, 20),
    ('SKU-MS-002', 'Wireless Ergonomic Mouse', 'Electronics', 49.50, 15),
    ('SKU-HB-003', 'USB-C 7-in-1 Hub', 'Accessories', 34.00, 30),
    ('SKU-HD-004', 'Studio Monitor Headphones', 'Audio', 149.99, 8),
    ('SKU-WC-005', '4K Streaming Webcam', 'Electronics', 119.00, 0)
ON CONFLICT (sku) DO NOTHING;
