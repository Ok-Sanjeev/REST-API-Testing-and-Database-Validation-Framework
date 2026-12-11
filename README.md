# REST API Testing and Database Validation Framework

End-to-end REST API and PostgreSQL database validation framework built with **Python**, **Pytest**, **Postman**, and **PostgreSQL**.

## Key Features
- **Postman Collection & Environment (`postman/`):** Covers authentication, CRUD operations, query parameters, HTTP status codes (`200`, `201`, `400`, `401`, `404`, `409`, `422`), invalid inputs, and automated `pm.test()` assertions.
- **Python & Pytest API Validation (`tests/` & `schemas/`):** Verifies API responses, strict JSON Schema compliance (`jsonschema`), status codes, and business logic.
- **PostgreSQL Backend Validation (`sql/` & `tests/test_db_validation.py`):** Validates persisted database records, atomic stock & audit-log transactions, rollback behavior on failed orders, and SQL reconciliation queries (`sql/validation_queries.sql`) to detect API-vs-DB inconsistencies.

## Quick Start
```bash
# 1. Start PostgreSQL
docker compose up -d

# 2. Install Python dependencies
python -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate
pip install -r requirements.txt

# 3. Run Pytest API & PostgreSQL validation suite
pytest --html=reports/api_db_report.html --self-contained-html

# 4. (Optional) Run Postman collection via Newman
python -m api_server.app
newman run postman/ecommerce_api_collection.json -e postman/environment.json
```
