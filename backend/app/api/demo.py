from __future__ import annotations

from datetime import UTC, datetime

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import audit
from app.db.session import get_db
from app.evidence.store import create_json_evidence
from app.models import Assessment, Authorization, Evidence, Finding, ScopeRule
from app.runner.base import FindingDraft
from app.schemas import FindingOut

router = APIRouter(prefix="/api/demo", tags=["demo"])

DEMO_PREFIX = "DEMO — Fictional Lab"
DEMO_TAG = "[DEMO]"


def _demo_exists(db: Session) -> Assessment | None:
    return db.scalars(
        select(Assessment).where(Assessment.is_demo.is_(True)).order_by(Assessment.created_at)
    ).first()


@router.get("/status")
def demo_status(db: Session = Depends(get_db)) -> dict:
    assessment = _demo_exists(db)
    if assessment is None:
        return {"loaded": False}
    evidence_count = len(assessment.evidence)
    finding_count = len(assessment.findings)
    return {
        "loaded": True,
        "assessment_id": assessment.id,
        "name": assessment.name,
        "evidence_count": evidence_count,
        "finding_count": finding_count,
    }


@router.post("/load")
def load_demo(db: Session = Depends(get_db)) -> dict:
    existing = _demo_exists(db)
    if existing is not None:
        return {
            "loaded": True,
            "already_present": True,
            "assessment_id": existing.id,
        }

    now = datetime.now(UTC)
    assessment = Assessment(
        name=f"{DEMO_PREFIX} — Web & Network Baseline",
        description=(
            "FICTIONAL SAMPLE ASSESSMENT. This assessment contains fabricated demo data to "
            "illustrate the SCOPEX workflow. It is NOT a real security assessment and none of "
            "its observations describe real systems."
        ),
        client_note="Demo target: fictional internal lab (127.0.0.1).",
        status="active",
        is_demo=True,
    )
    db.add(assessment)
    db.flush()
    db.add(
        Authorization(
            assessment_id=assessment.id,
            acknowledged_by="DEMO DATA — NOT AN AUTHORIZATION",
            authorization_note=(
                "This acknowledgement is fabricated for demonstration only. It does not "
                "authorize any real assessment."
            ),
        )
    )
    db.add(
        ScopeRule(
            assessment_id=assessment.id,
            kind="host",
            value="127.0.0.1",
            is_excluded=False,
            note="Fictional demo scope",
        )
    )
    db.flush()

    web_evidence = create_json_evidence(
        db,
        assessment_id=assessment.id,
        kind="check",
        origin="demo",
        source="web.security_headers (fictional)",
        summary="6 expected headers checked, 3 present (FICTIONAL DEMO)",
        target="http://127.0.0.1:8080",
        content={
            "demo": True,
            "note": "Fabricated observation for demonstration. Do not treat as real.",
            "status_code": 200,
            "headers_present": {
                "strict-transport-security": False,
                "content-security-policy": False,
                "x-content-type-options": True,
                "x-frame-options": True,
                "referrer-policy": True,
                "permissions-policy": False,
            },
        },
        is_demo=True,
    )
    net_evidence = create_json_evidence(
        db,
        assessment_id=assessment.id,
        kind="nmap",
        origin="demo",
        source="Imported file: fictional-lab-scan.xml (DEMO)",
        summary="Nmap demo import: 1 host, 3 open ports (FICTIONAL DEMO)",
        content={
            "demo": True,
            "note": "Fabricated import for demonstration.",
            "hosts": [
                {
                    "address": "127.0.0.1",
                    "hostnames": ["demo.local"],
                    "ports": [
                        {
                            "port": 22,
                            "protocol": "tcp",
                            "state": "open",
                            "service": {"name": "ssh"},
                        },
                        {
                            "port": 80,
                            "protocol": "tcp",
                            "state": "open",
                            "service": {"name": "http"},
                        },
                        {
                            "port": 8080,
                            "protocol": "tcp",
                            "state": "open",
                            "service": {"name": "http-proxy"},
                        },
                    ],
                }
            ],
        },
        is_demo=True,
    )
    local_evidence = create_json_evidence(
        db,
        assessment_id=assessment.id,
        kind="check",
        origin="demo",
        source="local.host_audit (fictional)",
        summary="Linux read-only baseline; 2 checks run, 1 unavailable (FICTIONAL DEMO)",
        content={
            "demo": True,
            "note": "Fabricated observation for demonstration.",
            "operating_system": "Linux",
            "checks_run": ["os_release", "ssh_config_readable"],
            "ssh_password_authentication": "yes",
        },
        is_demo=True,
    )

    drafts = [
        (
            web_evidence,
            FindingDraft(
                title=f"{DEMO_TAG} Missing Content-Security-Policy header",
                category="Web configuration",
                severity="medium",
                confidence="likely",
                classification="potential",
                description=(
                    "FICTIONAL DEMO: The demo web service did not set a "
                    "Content-Security-Policy header. This is fabricated sample data."
                ),
                remediation="Set a restrictive Content-Security-Policy header.",
                target="http://127.0.0.1:8080",
                dedupe_key="demo-csp-0001",
            ),
        ),
        (
            web_evidence,
            FindingDraft(
                title=f"{DEMO_TAG} HSTS header not configured",
                category="Web configuration",
                severity="high",
                confidence="likely",
                classification="potential",
                description=(
                    "FICTIONAL DEMO: Strict-Transport-Security was absent. Fabricated for "
                    "the SCOPEX demo workflow; not a real finding."
                ),
                remediation="Enable HSTS with a suitable max-age after validating HTTPS.",
                target="http://127.0.0.1:8080",
                dedupe_key="demo-hsts-0002",
            ),
        ),
        (
            net_evidence,
            FindingDraft(
                title=f"{DEMO_TAG} Open TCP port 8080 (http-proxy)",
                category="Imported network observation",
                severity="low",
                confidence="confirmed",
                classification="observation",
                description=(
                    "FICTIONAL DEMO: A demo import reported port 8080 open. This is an "
                    "imported observation, not a verified vulnerability."
                ),
                remediation="Confirm the proxy is intended to be exposed and access-controlled.",
                target="127.0.0.1",
                dedupe_key="demo-port-8080-0003",
            ),
        ),
        (
            local_evidence,
            FindingDraft(
                title=f"{DEMO_TAG} SSH password authentication enabled",
                category="Local configuration",
                severity="medium",
                confidence="likely",
                classification="potential",
                description=(
                    "FICTIONAL DEMO: sshd_config enabled PasswordAuthentication. Fabricated "
                    "sample data for the demonstration workflow."
                ),
                remediation="Disable PasswordAuthentication and use key-based authentication.",
                target="local",
                dedupe_key="demo-ssh-pw-0004",
            ),
        ),
    ]
    finding_ids: list[str] = []
    for evidence, draft in drafts:
        finding = Finding(
            assessment_id=assessment.id,
            title=draft.title,
            category=draft.category,
            severity=draft.severity,
            confidence=draft.confidence,
            classification=draft.classification,
            status="open",
            description=draft.description,
            remediation=draft.remediation,
            affected_target=draft.target,
            dedupe_key=draft.dedupe_key,
            source="demo",
            is_demo=True,
            evidence=[evidence],
        )
        db.add(finding)
        finding_ids.append(finding.id)
    db.flush()

    db.commit()
    audit.log_event(
        db,
        "demo.loaded",
        assessment_id=assessment.id,
        target_ref=assessment.name,
        detail={"demo": True, "display_time": now.isoformat()},
        is_demo=True,
    )
    return {
        "loaded": True,
        "already_present": False,
        "assessment_id": assessment.id,
        "finding_count": len(finding_ids),
        "evidence_count": 3,
    }


@router.delete("/remove")
def remove_demo(db: Session = Depends(get_db)) -> dict:
    demo_assessments = list(
        db.scalars(select(Assessment).where(Assessment.is_demo.is_(True))).all()
    )
    if not demo_assessments:
        return {"removed": 0}
    ids = [a.id for a in demo_assessments]
    for assessment in demo_assessments:
        db.delete(assessment)
    db.commit()
    audit.log_event(
        db,
        "demo.removed",
        target_ref="demo",
        detail={"assessment_ids": ids},
        is_demo=True,
    )
    return {"removed": len(ids), "assessment_ids": ids}


def demo_findings_out(db: Session) -> list[FindingOut]:
    assessment = _demo_exists(db)
    if assessment is None:
        return []
    return [FindingOut.model_validate(f) for f in assessment.findings]


def demo_evidence_ids(db: Session) -> list[str]:
    return list(db.scalars(select(Evidence.id).where(Evidence.is_demo.is_(True))).all())
