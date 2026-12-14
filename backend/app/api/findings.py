from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.api.deps import get_assessment_or_404, require_authorization
from app.core import audit
from app.db.session import get_db
from app.findings.derive import compute_dedupe_key, finding_exists
from app.models import Evidence, Finding
from app.schemas import FindingCreate, FindingOut, FindingUpdate

router = APIRouter(tags=["findings"])

SEVERITY_RANK = {"critical": 0, "high": 1, "medium": 2, "low": 3, "info": 4}


def _serialize(finding: Finding) -> FindingOut:
    out = FindingOut.model_validate(finding)
    out.evidence_ids = [e.id for e in finding.evidence]
    return out


@router.get("/api/findings", response_model=list[FindingOut])
def list_findings(
    db: Session = Depends(get_db),
    assessment_id: str | None = Query(default=None),
    severity: str | None = Query(default=None),
    status: str | None = Query(default=None),
    classification: str | None = Query(default=None),
    search: str | None = Query(default=None),
    include_demo: bool = Query(default=True),
) -> list[FindingOut]:
    if assessment_id:
        assessment = get_assessment_or_404(db, assessment_id)
        require_authorization(db, assessment)
    stmt = select(Finding).options(selectinload(Finding.evidence))
    if assessment_id:
        stmt = stmt.where(Finding.assessment_id == assessment_id)
    if severity:
        stmt = stmt.where(Finding.severity == severity)
    if status:
        stmt = stmt.where(Finding.status == status)
    if classification:
        stmt = stmt.where(Finding.classification == classification)
    if search:
        like = f"%{search.lower()}%"
        stmt = stmt.where(
            or_(
                func.lower(Finding.title).like(like),
                func.lower(Finding.description).like(like),
                func.lower(Finding.affected_target).like(like),
            )
        )
    if not include_demo:
        stmt = stmt.where(Finding.is_demo.is_(False))
    findings = list(db.scalars(stmt).all())
    findings.sort(
        key=lambda f: (
            SEVERITY_RANK.get(f.severity, 9),
            {"confirmed": 0, "likely": 1, "possible": 2}.get(f.confidence, 3),
            f.created_at,
        )
    )
    return [_serialize(f) for f in findings]


@router.post(
    "/api/assessments/{assessment_id}/findings", response_model=FindingOut, status_code=201
)
def create_finding(
    assessment_id: str, payload: FindingCreate, db: Session = Depends(get_db)
) -> FindingOut:
    assessment = get_assessment_or_404(db, assessment_id)
    require_authorization(db, assessment)
    dedupe_key = compute_dedupe_key("manual", payload.affected_target, payload.title)
    existing = finding_exists(db, assessment_id, dedupe_key)
    if existing is not None:
        raise HTTPException(
            status_code=409,
            detail={
                "message": "A matching finding already exists.",
                "existing_id": existing.id,
            },
        )
    evidence_items = _resolve_evidence(db, assessment_id, payload.evidence_ids)
    finding = Finding(
        assessment_id=assessment_id,
        title=payload.title.strip(),
        category=payload.category.strip(),
        severity=payload.severity,
        confidence=payload.confidence,
        classification=payload.classification,
        status=payload.status,
        description=payload.description,
        remediation=payload.remediation,
        notes=payload.notes,
        affected_target=payload.affected_target.strip(),
        dedupe_key=dedupe_key,
        source="manual",
        is_demo=assessment.is_demo,
        evidence=evidence_items,
    )
    db.add(finding)
    db.commit()
    audit.log_event(
        db,
        "finding.created",
        assessment_id=assessment_id,
        target_ref=finding.id,
        detail={"title": finding.title, "severity": finding.severity},
        is_demo=assessment.is_demo,
    )
    db.refresh(finding)
    return _serialize(finding)


@router.get("/api/findings/{finding_id}", response_model=FindingOut)
def get_finding(finding_id: str, db: Session = Depends(get_db)) -> FindingOut:
    finding = db.scalars(
        select(Finding).where(Finding.id == finding_id).options(selectinload(Finding.evidence))
    ).first()
    if finding is None:
        raise HTTPException(status_code=404, detail="Finding not found")
    return _serialize(finding)


@router.patch("/api/findings/{finding_id}", response_model=FindingOut)
def update_finding(
    finding_id: str, payload: FindingUpdate, db: Session = Depends(get_db)
) -> FindingOut:
    finding = db.scalars(
        select(Finding).where(Finding.id == finding_id).options(selectinload(Finding.evidence))
    ).first()
    if finding is None:
        raise HTTPException(status_code=404, detail="Finding not found")
    assessment = get_assessment_or_404(db, finding.assessment_id)
    require_authorization(db, assessment)
    data = payload.model_dump(exclude_unset=True)
    evidence_ids = data.pop("evidence_ids", None)
    for key, value in data.items():
        setattr(finding, key, value)
    if evidence_ids is not None:
        finding.evidence = _resolve_evidence(db, finding.assessment_id, evidence_ids)
    db.commit()
    audit.log_event(
        db,
        "finding.updated",
        assessment_id=finding.assessment_id,
        target_ref=finding.id,
        detail={"fields": list(data.keys())},
        is_demo=finding.is_demo,
    )
    db.refresh(finding)
    return _serialize(finding)


@router.delete("/api/findings/{finding_id}", status_code=204)
def delete_finding(finding_id: str, db: Session = Depends(get_db)) -> None:
    finding = db.get(Finding, finding_id)
    if finding is None:
        raise HTTPException(status_code=404, detail="Finding not found")
    assessment = get_assessment_or_404(db, finding.assessment_id)
    require_authorization(db, assessment)
    assessment_id = finding.assessment_id
    is_demo = finding.is_demo
    title = finding.title
    db.delete(finding)
    db.commit()
    audit.log_event(
        db,
        "finding.deleted",
        assessment_id=assessment_id,
        target_ref=finding_id,
        detail={"title": title},
        is_demo=is_demo,
    )


def _resolve_evidence(db: Session, assessment_id: str, evidence_ids: list[str]) -> list[Evidence]:
    if not evidence_ids:
        return []
    items = list(db.scalars(select(Evidence).where(Evidence.id.in_(evidence_ids))).all())
    found_ids = {e.id for e in items}
    missing = set(evidence_ids) - found_ids
    if missing:
        raise HTTPException(status_code=400, detail=f"Unknown evidence ids: {sorted(missing)}")
    for item in items:
        if item.assessment_id != assessment_id:
            raise HTTPException(
                status_code=400,
                detail="Evidence does not belong to this assessment.",
            )
    return items
