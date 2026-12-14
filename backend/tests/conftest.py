from __future__ import annotations

import os
import tempfile

os.environ.setdefault("SCOPEX_DATA_DIR", tempfile.mkdtemp(prefix="scopex-tests-"))
os.environ.pop("SCOPEX_ALLOW_PRIVATE_DEFAULT", None)
os.environ.pop("SCOPEX_ALLOW_LOOPBACK_DEFAULT", None)

import pytest
from app.core.security import TOKEN_HEADER
from app.core.stop import stop_controller
from app.db.session import engine
from app.main import app
from app.models import Base
from fastapi.testclient import TestClient


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture(autouse=True)
def clean_state(request):
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    stop_controller.clear()
    yield


@pytest.fixture
def headers(client: TestClient) -> dict[str, str]:
    client.cookies.clear()
    response = client.get("/api/session")
    assert response.status_code == 200
    return {TOKEN_HEADER: response.json()["token"]}


@pytest.fixture
def assessment(client: TestClient, headers: dict[str, str]) -> dict:
    response = client.post(
        "/api/assessments",
        headers=headers,
        json={
            "name": "Test assessment",
            "description": "Fixture assessment",
            "client_note": "Owned local lab",
            "acknowledged_by": "Test Operator",
            "authorization_note": "I own this local lab and authorize non-invasive checks.",
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def create_assessment(client: TestClient, headers: dict[str, str], name: str = "Test") -> dict:
    response = client.post(
        "/api/assessments",
        headers=headers,
        json={
            "name": name,
            "acknowledged_by": "Operator",
            "authorization_note": "Authorized local lab assessment.",
        },
    )
    assert response.status_code == 201, response.text
    return response.json()
