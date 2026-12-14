from __future__ import annotations

import time

from fastapi.testclient import TestClient


def test_scope_defaults_and_exclusions(
    client: TestClient, headers: dict[str, str], assessment: dict
):
    assessment_id = assessment["id"]

    private = client.post(
        f"/api/assessments/{assessment_id}/scope/check",
        headers=headers,
        json={"target": "10.20.30.40"},
    )
    assert private.status_code == 200
    assert private.json()["in_scope"] is False

    loopback = client.post(
        f"/api/assessments/{assessment_id}/scope/check",
        headers=headers,
        json={"target": "127.0.0.1"},
    )
    assert loopback.json()["in_scope"] is True

    client.post(
        f"/api/assessments/{assessment_id}/scope",
        headers=headers,
        json={"kind": "host", "value": "10.20.30.40"},
    )
    included = client.post(
        f"/api/assessments/{assessment_id}/scope/check",
        headers=headers,
        json={"target": "10.20.30.40"},
    )
    assert included.json()["in_scope"] is True

    client.post(
        f"/api/assessments/{assessment_id}/scope",
        headers=headers,
        json={"kind": "cidr", "value": "10.20.30.0/24", "is_excluded": True},
    )
    excluded = client.post(
        f"/api/assessments/{assessment_id}/scope/check",
        headers=headers,
        json={"target": "10.20.30.40"},
    )
    assert excluded.json()["in_scope"] is False
    assert "exclusion" in excluded.json()["reason"].lower()


def test_out_of_scope_run_is_refused_and_audited(
    client: TestClient, headers: dict[str, str], assessment: dict
):
    response = client.post(
        f"/api/assessments/{assessment['id']}/runs",
        headers=headers,
        json={"checks": ["web.security_headers"], "targets": ["http://10.20.30.40"]},
    )
    assert response.status_code == 403

    audit = client.get("/api/audit?action=run.scope_refused", headers=headers)
    assert audit.status_code == 200
    assert len(audit.json()) == 1
    verification = client.get("/api/audit/verify", headers=headers)
    assert verification.json()["valid"] is True


def test_global_stop_blocks_new_runs(client: TestClient, headers: dict[str, str], assessment: dict):
    engage = client.post("/api/stop", headers=headers)
    assert engage.status_code == 200
    assert engage.json()["engaged"] is True

    blocked = client.post(
        f"/api/assessments/{assessment['id']}/runs",
        headers=headers,
        json={"checks": ["local.host_audit"], "targets": []},
    )
    assert blocked.status_code == 409

    cleared = client.post("/api/stop/clear", headers=headers)
    assert cleared.status_code == 200
    assert cleared.json()["engaged"] is False


def test_local_run_completes_with_evidence(
    client: TestClient, headers: dict[str, str], assessment: dict
):
    created = client.post(
        f"/api/assessments/{assessment['id']}/runs",
        headers=headers,
        json={"checks": ["local.host_audit"], "targets": []},
    )
    assert created.status_code == 201, created.text
    run_id = created.json()["id"]

    detail = None
    for _ in range(80):
        response = client.get(f"/api/runs/{run_id}", headers=headers)
        assert response.status_code == 200
        detail = response.json()
        if detail["status"] not in {"queued", "running"}:
            break
        time.sleep(0.1)

    assert detail is not None
    assert detail["status"] == "completed", detail
    assert len(detail["results"]) == 1
    assert detail["results"][0]["status"] == "ok"
    assert detail["results"][0]["evidence_id"]

    evidence = client.get(f"/api/evidence?assessment_id={assessment['id']}", headers=headers)
    assert evidence.status_code == 200
    assert any(item["kind"] == "check" for item in evidence.json())

    verification = client.get("/api/audit/verify", headers=headers)
    assert verification.json()["valid"] is True
