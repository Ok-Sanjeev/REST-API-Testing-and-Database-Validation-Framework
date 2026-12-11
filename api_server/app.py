"""PostgreSQL-backed REST API server for API testing and DB validation."""

import datetime
import os
import re
from functools import wraps
import jwt
import psycopg2
from psycopg2.extras import RealDictCursor
from flask import Flask, g, jsonify, request
from werkzeug.security import check_password_hash, generate_password_hash


JWT_SECRET = os.getenv("JWT_SECRET", "api-qa-framework-secret-key")
JWT_ALGORITHM = "HS256"


def get_dsn() -> str:
    return os.getenv(
        "DATABASE_URL",
        "postgresql://qa_user:qa_password@localhost:5432/qa_ecommerce",
    )


def create_app() -> Flask:
    app = Flask(__name__)

    def get_db():
        if "db" not in g:
            g.db = psycopg2.connect(get_dsn(), cursor_factory=RealDictCursor)
        return g.db

    @app.teardown_appcontext
    def close_db(exc):
        db = g.pop("db", None)
        if db is not None:
            db.close()

    def serialize_product(row: dict) -> dict:
        return {
            "id": row["id"],
            "sku": row["sku"],
            "name": row["name"],
            "category": row["category"],
            "price": float(row["price"]),
            "stock": row["stock"],
        }

    def require_auth(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            auth_header = request.headers.get("Authorization", "")
            if not auth_header.startswith("Bearer "):
                return jsonify({"error": "Missing or invalid Authorization header"}), 401
            token = auth_header.split(" ", 1)[1].strip()
            try:
                payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
            except jwt.ExpiredSignatureError:
                return jsonify({"error": "Token has expired"}), 401
            except jwt.InvalidTokenError:
                return jsonify({"error": "Invalid token"}), 401
            g.current_user = payload
            return fn(*args, **kwargs)

        return wrapper

    @app.get("/health")
    def health():
        return jsonify({"status": "ok"}), 200

    # --- Authentication Endpoints ---
    @app.post("/api/auth/register")
    def register():
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            return jsonify({"error": "Invalid JSON payload"}), 400

        username = str(data.get("username", "")).strip()
        email = str(data.get("email", "")).strip().lower()
        password = str(data.get("password", ""))
        role = str(data.get("role", "customer")).strip()

        if not username or not email or not password:
            return jsonify({"error": "username, email, and password are required"}), 400
        if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email):
            return jsonify({"error": "Invalid email format"}), 422
        if len(password) < 8:
            return jsonify({"error": "Password must be at least 8 characters"}), 422
        if role not in ("customer", "admin"):
            return jsonify({"error": "Invalid role"}), 422

        db = get_db()
        try:
            with db.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO users (username, email, password_hash, role)
                    VALUES (%s, %s, %s, %s)
                    RETURNING id, username, email, role, created_at
                    """,
                    (username, email, generate_password_hash(password), role),
                )
                user = cur.fetchone()
            db.commit()
        except psycopg2.IntegrityError:
            db.rollback()
            return jsonify({"error": "Username or email already exists"}), 409

        return jsonify({
            "id": user["id"],
            "username": user["username"],
            "email": user["email"],
            "role": user["role"],
        }), 201

    @app.post("/api/auth/login")
    def login():
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            return jsonify({"error": "Invalid JSON payload"}), 400

        email = str(data.get("email", "")).strip().lower()
        password = str(data.get("password", ""))
        if not email or not password:
            return jsonify({"error": "email and password are required"}), 400

        db = get_db()
        with db.cursor() as cur:
            cur.execute("SELECT id, username, email, password_hash, role FROM users WHERE email = %s", (email,))
            user = cur.fetchone()

        if not user or not check_password_hash(user["password_hash"], password):
            return jsonify({"error": "Invalid credentials"}), 401

        exp = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=2)
        token = jwt.encode(
            {"sub": str(user["id"]), "email": user["email"], "role": user["role"], "exp": exp},
            JWT_SECRET,
            algorithm=JWT_ALGORITHM,
        )
        return jsonify({
            "access_token": token,
            "token_type": "Bearer",
            "user": {"id": user["id"], "username": user["username"], "email": user["email"], "role": user["role"]},
        }), 200

    @app.get("/api/auth/me")
    @require_auth
    def me():
        db = get_db()
        with db.cursor() as cur:
            cur.execute(
                "SELECT id, username, email, role, created_at FROM users WHERE id = %s",
                (int(g.current_user["sub"]),),
            )
            user = cur.fetchone()
        if not user:
            return jsonify({"error": "User not found"}), 404
        return jsonify({
            "id": user["id"],
            "username": user["username"],
            "email": user["email"],
            "role": user["role"],
        }), 200

    # --- Products CRUD & Query Parameter Endpoints ---
    @app.get("/api/products")
    def list_products():
        q = request.args.get("q", "").strip()
        category = request.args.get("category", "").strip()
        min_price = request.args.get("min_price")
        max_price = request.args.get("max_price")
        limit_raw = request.args.get("limit", "20")
        offset_raw = request.args.get("offset", "0")

        try:
            limit = int(limit_raw)
            offset = int(offset_raw)
            if limit < 1 or limit > 100 or offset < 0:
                return jsonify({"error": "limit must be 1..100 and offset >= 0"}), 400
            min_p = float(min_price) if min_price is not None else None
            max_p = float(max_price) if max_price is not None else None
        except ValueError:
            return jsonify({"error": "Invalid numeric query parameter"}), 400

        clauses = []
        params = []
        if q:
            clauses.append("LOWER(name) LIKE %s")
            params.append(f"%{q.lower()}%")
        if category:
            clauses.append("category = %s")
            params.append(category)
        if min_p is not None:
            clauses.append("price >= %s")
            params.append(min_p)
        if max_p is not None:
            clauses.append("price <= %s")
            params.append(max_p)

        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        db = get_db()
        with db.cursor() as cur:
            cur.execute(
                f"SELECT id, sku, name, category, price, stock FROM products {where_sql} ORDER BY id LIMIT %s OFFSET %s",
                (*params, limit, offset),
            )
            rows = cur.fetchall()
            cur.execute(f"SELECT COUNT(*) AS total FROM products {where_sql}", params)
            total = cur.fetchone()["total"]

        return jsonify({
            "items": [serialize_product(r) for r in rows],
            "total": total,
            "limit": limit,
            "offset": offset,
        }), 200

    @app.get("/api/products/<int:product_id>")
    def get_product(product_id: int):
        db = get_db()
        with db.cursor() as cur:
            cur.execute("SELECT id, sku, name, category, price, stock FROM products WHERE id = %s", (product_id,))
            row = cur.fetchone()
        if not row:
            return jsonify({"error": "Product not found"}), 404
        return jsonify(serialize_product(row)), 200

    @app.post("/api/products")
    @require_auth
    def create_product():
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            return jsonify({"error": "Invalid JSON payload"}), 400

        required = ("sku", "name", "category", "price", "stock")
        if not all(k in data and data[k] not in ("", None) for k in required):
            return jsonify({"error": "sku, name, category, price, and stock are required"}), 400

        try:
            price = float(data["price"])
            stock = int(data["stock"])
        except (TypeError, ValueError):
            return jsonify({"error": "price must be numeric and stock must be integer"}), 422

        if price < 0 or stock < 0:
            return jsonify({"error": "price and stock must be non-negative"}), 422

        db = get_db()
        try:
            with db.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO products (sku, name, category, price, stock)
                    VALUES (%s, %s, %s, %s, %s)
                    RETURNING id, sku, name, category, price, stock
                    """,
                    (str(data["sku"]).strip(), str(data["name"]).strip(), str(data["category"]).strip(), price, stock),
                )
                row = cur.fetchone()
            db.commit()
        except psycopg2.IntegrityError:
            db.rollback()
            return jsonify({"error": "Product SKU already exists"}), 409

        return jsonify(serialize_product(row)), 201

    @app.put("/api/products/<int:product_id>")
    @require_auth
    def update_product(product_id: int):
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            return jsonify({"error": "Invalid JSON payload"}), 400

        db = get_db()
        with db.cursor() as cur:
            cur.execute("SELECT id, sku, name, category, price, stock FROM products WHERE id = %s", (product_id,))
            existing = cur.fetchone()
            if not existing:
                return jsonify({"error": "Product not found"}), 404

            name = str(data.get("name", existing["name"])).strip()
            category = str(data.get("category", existing["category"])).strip()
            try:
                price = float(data.get("price", existing["price"]))
                stock = int(data.get("stock", existing["stock"]))
            except (TypeError, ValueError):
                return jsonify({"error": "Invalid price or stock type"}), 422

            if price < 0 or stock < 0:
                return jsonify({"error": "price and stock must be non-negative"}), 422

            cur.execute(
                """
                UPDATE products
                SET name = %s, category = %s, price = %s, stock = %s, updated_at = CURRENT_TIMESTAMP
                WHERE id = %s
                RETURNING id, sku, name, category, price, stock
                """,
                (name, category, price, stock, product_id),
            )
            updated = cur.fetchone()
        db.commit()
        return jsonify(serialize_product(updated)), 200

    @app.delete("/api/products/<int:product_id>")
    @require_auth
    def delete_product(product_id: int):
        db = get_db()
        try:
            with db.cursor() as cur:
                cur.execute("DELETE FROM products WHERE id = %s RETURNING id", (product_id,))
                deleted = cur.fetchone()
                if not deleted:
                    return jsonify({"error": "Product not found"}), 404
            db.commit()
        except psycopg2.IntegrityError:
            db.rollback()
            return jsonify({"error": "Cannot delete product referenced by existing orders"}), 409
        return jsonify({"deleted_id": deleted["id"]}), 200

    # --- Orders Endpoints (Transactional DB + Audit Log) ---
    @app.post("/api/orders")
    @require_auth
    def create_order():
        data = request.get_json(silent=True)
        if not isinstance(data, dict) or not isinstance(data.get("items"), list) or not data["items"]:
            return jsonify({"error": "items must be a non-empty list"}), 400

        user_id = int(g.current_user["sub"])
        db = get_db()
        try:
            with db.cursor() as cur:
                total_amount = 0.0
                resolved_items = []

                for item in data["items"]:
                    if not isinstance(item, dict) or "product_id" not in item or "quantity" not in item:
                        return jsonify({"error": "Each item requires product_id and quantity"}), 400
                    try:
                        pid = int(item["product_id"])
                        qty = int(item["quantity"])
                    except (TypeError, ValueError):
                        return jsonify({"error": "product_id and quantity must be integers"}), 422
                    if qty <= 0:
                        return jsonify({"error": "quantity must be greater than 0"}), 422

                    cur.execute("SELECT id, price, stock FROM products WHERE id = %s FOR UPDATE", (pid,))
                    prod = cur.fetchone()
                    if not prod:
                        db.rollback()
                        return jsonify({"error": f"Product {pid} not found"}), 404
                    if prod["stock"] < qty:
                        db.rollback()
                        return jsonify({"error": f"Insufficient stock for product {pid}"}), 409

                    unit_price = float(prod["price"])
                    total_amount += unit_price * qty
                    resolved_items.append((pid, qty, unit_price))

                cur.execute(
                    """
                    INSERT INTO orders (user_id, status, total_amount)
                    VALUES (%s, 'CONFIRMED', %s)
                    RETURNING id, user_id, status, total_amount
                    """,
                    (user_id, round(total_amount, 2)),
                )
                order = cur.fetchone()

                for pid, qty, unit_price in resolved_items:
                    cur.execute(
                        "INSERT INTO order_items (order_id, product_id, quantity, unit_price) VALUES (%s, %s, %s, %s)",
                        (order["id"], pid, qty, unit_price),
                    )
                    cur.execute("UPDATE products SET stock = stock - %s WHERE id = %s", (qty, pid))

                cur.execute(
                    "INSERT INTO audit_logs (entity_type, entity_id, action, details) VALUES ('order', %s, 'CREATED', %s)",
                    (order["id"], f"Order total {order['total_amount']}"),
                )
            db.commit()
        except Exception:
            db.rollback()
            raise

        return jsonify({
            "id": order["id"],
            "user_id": order["user_id"],
            "status": order["status"],
            "total_amount": float(order["total_amount"]),
            "items": [
                {"product_id": pid, "quantity": qty, "unit_price": unit_price}
                for pid, qty, unit_price in resolved_items
            ],
        }), 201

    @app.get("/api/orders/<int:order_id>")
    @require_auth
    def get_order(order_id: int):
        db = get_db()
        with db.cursor() as cur:
            cur.execute("SELECT id, user_id, status, total_amount FROM orders WHERE id = %s", (order_id,))
            order = cur.fetchone()
            if not order:
                return jsonify({"error": "Order not found"}), 404
            if order["user_id"] != int(g.current_user["sub"]) and g.current_user.get("role") != "admin":
                return jsonify({"error": "Forbidden"}), 403
            cur.execute(
                "SELECT product_id, quantity, unit_price FROM order_items WHERE order_id = %s ORDER BY id",
                (order_id,),
            )
            items = cur.fetchall()

        return jsonify({
            "id": order["id"],
            "user_id": order["user_id"],
            "status": order["status"],
            "total_amount": float(order["total_amount"]),
            "items": [
                {"product_id": i["product_id"], "quantity": i["quantity"], "unit_price": float(i["unit_price"])}
                for i in items
            ],
        }), 200

    return app


if __name__ == "__main__":
    create_app().run(host="127.0.0.1", port=5001, debug=False)
