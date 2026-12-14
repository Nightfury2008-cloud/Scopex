from __future__ import annotations

from app.core.security import TOKEN_HEADER
from app.db.session import SessionLocal
from app.models import Assessment, Finding
from fastapi.testclient import TestClient


def test_session_token_required(client: TestClient):
    client.cookies.clear()
    response = client.get("/api/system/info")
    assert response.status_code == 403
    assert response.json()["code"] == "session_token_required"

    session = client.get("/api/session")
    assert session.status_code == 200
    token = session.json()["token"]
    assert client.get("/api/system/info", headers={TOKEN_HEADER: token}).status_code == 200


def test_host_and_origin_are_validated(client: TestClient, headers: dict[str, str]):
    assert client.get("/api/health", headers={"Host": "evil.example"}).status_code == 400
    response = client.get(
        "/api/system/info",
        headers={**headers, "Origin": "http://evil.example"},
    )
    assert response.status_code == 403


def test_authorization_is_required_for_target_operations(
    client: TestClient, headers: dict[str, str]
):
    db = SessionLocal()
    try:
        assessment = Assessment(name="No auth", status="active")
        db.add(assessment)
        db.commit()
        assessment_id = assessment.id
    finally:
        db.close()

    response = client.post(
        f"/api/assessments/{assessment_id}/scope",
        headers=headers,
        json={"kind": "host", "value": "127.0.0.1"},
    )
    assert response.status_code == 403

    response = client.post(
        f"/api/assessments/{assessment_id}/runs",
        headers=headers,
        json={"checks": ["local.host_audit"], "targets": []},
    )
    assert response.status_code == 403


def test_finding_mutation_requires_authorization(client: TestClient, headers: dict[str, str]):
    db = SessionLocal()
    try:
        assessment = Assessment(name="No auth", status="active")
        db.add(assessment)
        db.flush()
        finding = Finding(
            assessment_id=assessment.id,
            title="Sensitive",
            dedupe_key="no-auth-finding",
            source="manual",
        )
        db.add(finding)
        db.commit()
        finding_id = finding.id
    finally:
        db.close()

    response = client.patch(
        f"/api/findings/{finding_id}",
        headers=headers,
        json={"status": "resolved"},
    )
    assert response.status_code == 403
