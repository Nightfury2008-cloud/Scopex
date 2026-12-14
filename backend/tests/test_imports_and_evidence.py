from __future__ import annotations

from app.db.session import SessionLocal
from app.models import Evidence
from fastapi.testclient import TestClient

NMAP_XML = """<?xml version="1.0"?>
<nmaprun>
  <host>
    <status state="up"/>
    <address addr="127.0.0.1" addrtype="ipv4"/>
    <hostnames><hostname name="lab.local"/></hostnames>
    <ports>
      <port protocol="tcp" portid="8080">
        <state state="open"/>
        <service name="http-proxy" product="Demo" version="1.0"/>
      </port>
    </ports>
  </host>
  <host>
    <status state="up"/>
    <address addr="10.99.99.99" addrtype="ipv4"/>
    <ports>
      <port protocol="tcp" portid="22">
        <state state="open"/>
        <service name="ssh"/>
      </port>
    </ports>
  </host>
</nmaprun>
"""


def test_nmap_xxe_utf16_is_rejected(client: TestClient, headers: dict[str, str], assessment: dict):
    payload = (
        '<?xml version="1.0" encoding="UTF-16"?>'
        '<!DOCTYPE nmaprun [<!ENTITY xxe SYSTEM "file:///etc/passwd">]>'
        "<nmaprun>&xxe;</nmaprun>"
    ).encode("utf-16")

    response = client.post(
        f"/api/assessments/{assessment['id']}/imports/nmap",
        headers=headers,
        files={"file": ("evil.xml", payload, "application/xml")},
    )
    assert response.status_code == 422
    audit = client.get("/api/audit?action=import.rejected", headers=headers)
    assert len(audit.json()) == 1


def test_malformed_and_oversized_imports_are_rejected(
    client: TestClient, headers: dict[str, str], assessment: dict
):
    malformed = client.post(
        f"/api/assessments/{assessment['id']}/imports/nmap",
        headers=headers,
        files={"file": ("bad.xml", b"<nmaprun><host>", "application/xml")},
    )
    assert malformed.status_code == 422

    oversized = client.post(
        f"/api/assessments/{assessment['id']}/imports/sarif",
        headers=headers,
        files={"file": ("big.json", b"{" + b" " * (8 * 1024 * 1024 + 10), "application/json")},
    )
    assert oversized.status_code == 413


def test_nmap_import_filters_scope_and_records_evidence(
    client: TestClient, headers: dict[str, str], assessment: dict
):
    assessment_id = assessment["id"]
    client.post(
        f"/api/assessments/{assessment_id}/scope",
        headers=headers,
        json={"kind": "host", "value": "127.0.0.1"},
    )
    response = client.post(
        f"/api/assessments/{assessment_id}/imports/nmap",
        headers=headers,
        files={"file": ("lab.xml", NMAP_XML.encode(), "application/xml")},
    )
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["created_findings"] == 1
    assert result["scope_filtered"] == 1

    evidence_list = client.get(
        f"/api/evidence?assessment_id={assessment_id}&kind=nmap", headers=headers
    )
    assert len(evidence_list.json()) == 1
    evidence_id = evidence_list.json()[0]["id"]

    detail = client.get(f"/api/evidence/{evidence_id}", headers=headers)
    assert detail.status_code == 200
    assert "<nmaprun" in detail.json()["raw_content"]

    verified = client.post(f"/api/evidence/{evidence_id}/verify", headers=headers)
    assert verified.status_code == 200
    assert verified.json()["verified"] is True

    db = SessionLocal()
    try:
        evidence = db.get(Evidence, evidence_id)
        path = evidence.storage_path
        sha256 = evidence.sha256
    finally:
        db.close()
    with open(path, "ab") as handle:
        handle.write(b"tampered")

    mismatched = client.post(f"/api/evidence/{evidence_id}/verify", headers=headers)
    assert mismatched.status_code == 200
    assert mismatched.json()["verified"] is False
    assert mismatched.json()["expected_sha256"] == sha256
    assert mismatched.json()["actual_sha256"] != sha256

    audit = client.get("/api/audit/verify", headers=headers)
    assert audit.json()["valid"] is True
