"""API tests for Authentication (register, login, /me, invalid inputs, token errors)."""

import uuid
import pytest
from schemas.api_schemas import ERROR_SCHEMA, LOGIN_SCHEMA, USER_SCHEMA
from utils.schema_validator import assert_valid_schema


@pytest.mark.auth
def test_register_login_and_profile(api_client):
    suffix = uuid.uuid4().hex[:8]
    email = f"auth_{suffix}@example.com"
    reg = api_client.post(
        "/api/auth/register",
        json={"username": f"user_{suffix}", "email": email, "password": "SecurePass1!"},
    )
    assert reg.status_code == 201
    assert_valid_schema(reg.json(), USER_SCHEMA)

    login = api_client.post("/api/auth/login", json={"email": email, "password": "SecurePass1!"})
    assert login.status_code == 200
    assert_valid_schema(login.json(), LOGIN_SCHEMA)

    api_client.set_token(login.json()["access_token"])
    me = api_client.get("/api/auth/me")
    assert me.status_code == 200
    assert me.json()["email"] == email


@pytest.mark.auth
@pytest.mark.error_handling
@pytest.mark.parametrize(
    "payload,expected_status",
    [
        ({"username": "", "email": "x@y.com", "password": "Password1!"}, 400),
        ({"username": "abc", "email": "not-an-email", "password": "Password1!"}, 422),
        ({"username": "abc", "email": "valid@y.com", "password": "short"}, 422),
    ],
)
def test_register_invalid_inputs(api_client, payload, expected_status):
    resp = api_client.post("/api/auth/register", json=payload)
    assert resp.status_code == expected_status
    assert_valid_schema(resp.json(), ERROR_SCHEMA)


@pytest.mark.auth
@pytest.mark.error_handling
def test_duplicate_registration_returns_409(api_client):
    suffix = uuid.uuid4().hex[:8]
    payload = {"username": f"dup_{suffix}", "email": f"dup_{suffix}@example.com", "password": "Password1!"}
    assert api_client.post("/api/auth/register", json=payload).status_code == 201
    dup = api_client.post("/api/auth/register", json=payload)
    assert dup.status_code == 409
    assert_valid_schema(dup.json(), ERROR_SCHEMA)


@pytest.mark.auth
@pytest.mark.error_handling
def test_protected_endpoint_without_or_invalid_token_returns_401(api_client):
    unauth = api_client.get("/api/auth/me")
    assert unauth.status_code == 401
    assert_valid_schema(unauth.json(), ERROR_SCHEMA)

    api_client.set_token("invalid.jwt.token")
    bad = api_client.get("/api/auth/me")
    assert bad.status_code == 401
    assert_valid_schema(bad.json(), ERROR_SCHEMA)
