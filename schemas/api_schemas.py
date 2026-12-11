"""JSON Schema definitions for Auth, Products, Orders, and Error payloads."""

USER_SCHEMA = {
    "type": "object",
    "required": ["id", "username", "email", "role"],
    "properties": {
        "id": {"type": "integer"},
        "username": {"type": "string"},
        "email": {"type": "string"},
        "role": {"type": "string", "enum": ["customer", "admin"]},
    },
    "additionalProperties": False,
}

LOGIN_SCHEMA = {
    "type": "object",
    "required": ["access_token", "token_type", "user"],
    "properties": {
        "access_token": {"type": "string", "minLength": 10},
        "token_type": {"type": "string", "const": "Bearer"},
        "user": USER_SCHEMA,
    },
    "additionalProperties": False,
}

PRODUCT_SCHEMA = {
    "type": "object",
    "required": ["id", "sku", "name", "category", "price", "stock"],
    "properties": {
        "id": {"type": "integer"},
        "sku": {"type": "string"},
        "name": {"type": "string"},
        "category": {"type": "string"},
        "price": {"type": "number", "minimum": 0},
        "stock": {"type": "integer", "minimum": 0},
    },
    "additionalProperties": False,
}

PRODUCT_LIST_SCHEMA = {
    "type": "object",
    "required": ["items", "total", "limit", "offset"],
    "properties": {
        "items": {"type": "array", "items": PRODUCT_SCHEMA},
        "total": {"type": "integer", "minimum": 0},
        "limit": {"type": "integer", "minimum": 1},
        "offset": {"type": "integer", "minimum": 0},
    },
    "additionalProperties": False,
}

ORDER_SCHEMA = {
    "type": "object",
    "required": ["id", "user_id", "status", "total_amount", "items"],
    "properties": {
        "id": {"type": "integer"},
        "user_id": {"type": "integer"},
        "status": {"type": "string", "enum": ["PENDING", "CONFIRMED", "CANCELLED"]},
        "total_amount": {"type": "number", "minimum": 0},
        "items": {
            "type": "array",
            "items": {
                "type": "object",
                "required": ["product_id", "quantity", "unit_price"],
                "properties": {
                    "product_id": {"type": "integer"},
                    "quantity": {"type": "integer", "minimum": 1},
                    "unit_price": {"type": "number", "minimum": 0},
                },
            },
        },
    },
    "additionalProperties": False,
}

ERROR_SCHEMA = {
    "type": "object",
    "required": ["error"],
    "properties": {"error": {"type": "string", "minLength": 1}},
    "additionalProperties": False,
}
