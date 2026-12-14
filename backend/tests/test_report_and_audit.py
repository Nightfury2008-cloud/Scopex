from __future__ import annotations

from app.db.session import SessionLocal
from app.models import AuditEvent
from fastapi.testclient import TestClient
from sqlalchemy import select


def test_pdf_report_handles_markup_and_hashes_artifact(client: TestClient, headers: dict[str, str]):
    assessment = client.post(
        "/api/assessments",
        headers=headers,
        json={
            "name": "Lab <script>alert(1)</script> & Co",
            "acknowledged_by": "Owner",
            "authorization_note": "Authorized local lab assessment.",
        },
    )
    assert assessment.status_code == 201
    assessment_id = assessment.json()["id"]

    finding = client.post(
        f"/api/assessments/{assessment_id}/findings",
        headers=headers,
        json={
            "title": "Header <b>missing</b> & risky",
            "severity": "high",
            "description": "<script>alert(1)</script> & observed",
            "remediation": "Use <safe> settings & review.",
        },
    )
    assert finding.status_code == 201

    report = client.post(f"/api/assessments/{assessment_id}/reports", headers=headers)
    assert report.status_code == 201, report.text
    report_id = report.json()["id"]
    assert report.json()["size"] > 1000

    download = client.get(f"/api/reports/{report_id}/download", headers=headers)
    assert download.status_code == 200
    assert download.content.startswith(b"%PDF")

    evidence = client.get(
        f"/api/evidence?assessment_id={assessment_id}&kind=report", headers=headers
    )
    assert len(evidence.json()) == 1
    verification = client.get("/api/audit/verify", headers=headers)
    assert verification.json()["valid"] is True


def test_audit_hash_chain_detects_tampering(
    client: TestClient, headers: dict[str, str], assessment: dict
):
    verification = client.get("/api/audit/verify", headers=headers)
    assert verification.json()["valid"] is True

    db = SessionLocal()
    try:
        event = db.scalars(select(AuditEvent).order_by(AuditEvent.timestamp.asc())).first()
        assert event is not None
        event.detail_json = '{"tampered": true}'
        db.commit()
    finally:
        db.close()

    broken = client.get("/api/audit/verify", headers=headers)
    payload = broken.json()
    assert payload["valid"] is False
    assert payload["first_invalid_id"]
