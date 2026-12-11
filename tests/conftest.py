"""Pytest fixtures for PostgreSQL initialization, live API server, and authenticated client."""

import os
import threading
import uuid
import pytest
from werkzeug.serving import make_server

from api_server.app import create_app, get_dsn
from utils.api_client import APIClient
from utils.db_client import PostgresClient


@pytest.fixture(scope="session")
def db_client():
    """Initialize PostgreSQL schema and seed data for the test session."""
    client = PostgresClient(get_dsn())
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    client.execute_file(os.path.join(base_dir, "sql", "schema.sql"))
    client.execute_file(os.path.join(base_dir, "sql", "seed.sql"))
    return client


@pytest.fixture(scope="session")
def api_url(db_client):
    """Start the Flask REST API server on an ephemeral local port."""
    app = create_app()
    server = make_server("127.0.0.1", 0, app)
    port = server.server_port
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{port}"
    server.shutdown()


@pytest.fixture(scope="function")
def api_client(api_url):
    return APIClient(api_url)


@pytest.fixture(scope="function")
def auth_client(api_url):
    """Register and log in a fresh user, returning an authenticated APIClient."""
    client = APIClient(api_url)
    suffix = uuid.uuid4().hex[:8]
    email = f"qa_{suffix}@example.com"
    password = "ApiUser123!"
    reg = client.post("/api/auth/register", json={"username": f"qa_{suffix}", "email": email, "password": password})
    assert reg.status_code == 201

    login = client.post("/api/auth/login", json={"email": email, "password": password})
    assert login.status_code == 200
    token = login.json()["access_token"]
    client.set_token(token)
    return client, login.json()["user"]
