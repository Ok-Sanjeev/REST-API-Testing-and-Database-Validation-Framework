"""JSON Schema validation helpers for REST API responses."""

from jsonschema import validate


def assert_valid_schema(payload: dict, schema: dict) -> None:
    """Validate response JSON against a JSON Schema definition."""
    validate(instance=payload, schema=schema)
