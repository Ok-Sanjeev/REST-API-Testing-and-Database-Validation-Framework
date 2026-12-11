# REST API Testing and Database Validation Framework

[![REST API & PostgreSQL Validation CI](https://github.com/Ok-Sanjeev/REST-API-Testing-and-Database-Validation-Framework/actions/workflows/ci.yml/badge.svg)](https://github.com/Ok-Sanjeev/REST-API-Testing-and-Database-Validation-Framework/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/Python-3.12-blue)
![Pytest](https://img.shields.io/badge/Pytest-8.3-orange)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-336791)
![Postman](https://img.shields.io/badge/Postman-Newman-FF6C37)

An end-to-end **REST API & PostgreSQL Database Validation Framework** built with **Python**, **Pytest**, **Postman**, and **PostgreSQL**. It validates API functionality, strict JSON Schema compliance, HTTP status codes, error handling, and backend database integrity across API transactions.

---

## Architecture & How It Works

1. **PostgreSQL-Backed REST API (`api_server/app.py` & `sql/schema.sql`):**
   - A Flask REST API connected to PostgreSQL 16 (`users`, `products`, `orders`, `order_items`, `audit_logs`) with JWT Bearer authentication, CRUD endpoints, query filtering/pagination, and atomic order transactions.
2. **Postman Collection & Newman Execution (`postman/`):**
   - Complete Postman v2.1 collection (`ecommerce_api_collection.json`) and environment (`environment.json`) with automated `pm.test()` assertions for authentication, CRUD, query parameters, and negative error scenarios (`400`, `401`, `404`, `422`).
3. **Python & Pytest API Validation (`tests/` & `schemas/`):**
   - Reusable `APIClient` (`utils/api_client.py`) and `jsonschema` validator (`utils/schema_validator.py`) verify response payloads, field types, status codes, and business rules.
4. **PostgreSQL Record & Integrity Validation (`tests/test_db_validation.py` & `sql/validation_queries.sql`):**
   - `PostgresClient` (`utils/db_client.py`) queries PostgreSQL directly after API calls to verify record persistence, atomic inventory deduction, rollback on failed orders (`409 Conflict`), audit log creation, and zero API-vs-DB discrepancies.
5. **CI/CD Pipeline (`.github/workflows/ci.yml`):**
   - Spins up a live `postgres:16-alpine` service container, runs the full Pytest API + DB validation suite, and executes the Postman collection via Newman.

---

## Validation Coverage

| Layer | File(s) | What Is Verified |
|---|---|---|
| **Postman / Newman** | `postman/ecommerce_api_collection.json` | Auth (`201`, `200`, `401`), Products CRUD + query filters, error handling (`400`, `404`, `422`) |
| **Auth API (Pytest)** | `tests/test_auth_api.py` | Registration, JWT login, `/api/auth/me`, duplicate email (`409`), invalid tokens (`401`) |
| **Products CRUD (Pytest)** | `tests/test_products_crud.py` | Create/Read/Update/Delete, `min_price`/`max_price`/`category`/`limit`/`offset`, JSON Schema checks |
| **Orders API (Pytest)** | `tests/test_orders_api.py` | Order creation, total calculation, insufficient stock (`409`), invalid payloads (`400`, `404`, `422`) |
| **PostgreSQL Validation** | `tests/test_db_validation.py`, `sql/validation_queries.sql` | API-vs-DB field parity, atomic stock decrement, failed-order rollback, orphan/mismatch checks |

---

## Project Structure

```text
├── .github/workflows/ci.yml        # CI pipeline with PostgreSQL 16 + Pytest + Newman
├── api_server/
│   └── app.py                      # PostgreSQL-backed REST API server
├── postman/
│   ├── ecommerce_api_collection.json
│   └── environment.json
├── schemas/
│   └── api_schemas.py              # JSON Schema definitions (User, Login, Product, Order, Error)
├── sql/
│   ├── schema.sql                  # PostgreSQL DDL with constraints & foreign keys
│   ├── seed.sql                    # Initial product seed data
│   └── validation_queries.sql      # Standalone SQL reconciliation & integrity queries
├── tests/
│   ├── conftest.py                 # DB initialization, API server, and auth fixtures
│   ├── test_auth_api.py
│   ├── test_products_crud.py
│   ├── test_orders_api.py
│   └── test_db_validation.py
├── utils/
│   ├── api_client.py               # requests.Session wrapper
│   ├── db_client.py                # psycopg2 query helper
│   └── schema_validator.py         # jsonschema assertion helper
├── docker-compose.yml              # Local PostgreSQL 16 container
├── pytest.ini
└── requirements.txt
```

---

## Running Locally

```bash
# 1. Start PostgreSQL 16
docker compose up -d

# 2. Create and activate virtual environment
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt

# 3. Run Pytest API & PostgreSQL validation suite
pytest --html=reports/api_db_report.html --self-contained-html

# 4. (Optional) Run Postman collection via Newman
python -m api_server.app
newman run postman/ecommerce_api_collection.json -e postman/environment.json
```
