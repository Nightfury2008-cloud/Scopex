from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.api.deps import get_assessment_or_404, get_authorization, require_authorization
from app.core import audit
from app.db.session import get_db
from app.models import Assessment, Authorization, Evidence, Finding
from app.schemas import (
    ASSESSMENT_STATUSES,
    AssessmentCreate,
    AssessmentDetail,
    AssessmentOut,
    AssessmentUpdate,
    AuthorizationCreate,
    AuthorizationOut,
)

router = APIRouter(prefix="/api/assessments", tags=["assessments"])


def _detail(db: Session, assessment: Assessment) -> AssessmentDetail:
    counts = {s: 0 for s in ("critical", "high", "medium", "low", "info")}
    rows = db.execute(
        select(Finding.severity, func.count())
        .where(Finding.assessment_id == assessment.id)
        .group_by(Finding.severity)
    ).all()
    for severity, count in rows:
        counts[severity] = count
    evidence_count = db.scalar(
        select(func.count()).select_from(Evidence).where(Evidence.assessment_id == assessment.id)
    )
    auth = get_authorization(db, assessment.id)
    detail = AssessmentDetail.model_validate(assessment)
    detail.authorization = AuthorizationOut.model_validate(auth) if auth else None
    detail.finding_counts = counts
    detail.evidence_count = evidence_count or 0
    return detail


@router.get("", response_model=list[AssessmentOut])
def list_assessments(
    db: Session = Depends(get_db),
    status: str | None = Query(default=None),
    search: str | None = Query(default=None),
    include_demo: bool = Query(default=True),
) -> list[Assessment]:
    stmt = select(Assessment)
    if status:
        if status not in ASSESSMENT_STATUSES:
            raise HTTPException(status_code=400, detail="Invalid status filter")
        stmt = stmt.where(Assessment.status == status)
    if search:
        like = f"%{search.lower()}%"
        stmt = stmt.where(
            or_(
                func.lower(Assessment.name).like(like),
                func.lower(Assessment.description).like(like),
                func.lower(Assessment.client_note).like(like),
            )
        )
    if not include_demo:
        stmt = stmt.where(Assessment.is_demo.is_(False))
    stmt = stmt.order_by(Assessment.created_at.desc())
    return list(db.scalars(stmt).all())


@router.post("", response_model=AssessmentDetail, status_code=201)
def create_assessment(payload: AssessmentCreate, db: Session = Depends(get_db)) -> AssessmentDetail:
    assessment = Assessment(
        name=payload.name.strip(),
        description=payload.description.strip(),
        client_note=payload.client_note.strip(),
        status="active",
    )
    db.add(assessment)
    db.flush()
    authorization = Authorization(
        assessment_id=assessment.id,
        acknowledged_by=payload.acknowledged_by.strip(),
        authorization_note=payload.authorization_note.strip(),
    )
    db.add(authorization)
    db.commit()
    audit.log_event(
        db,
        "assessment.created",
        assessment_id=assessment.id,
        target_ref=assessment.name,
        detail={"name": assessment.name},
    )
    audit.log_event(
        db,
        "authorization.acknowledged",
        assessment_id=assessment.id,
        target_ref=assessment.name,
        detail={"acknowledged_by": authorization.acknowledged_by},
    )
    db.refresh(assessment)
    return _detail(db, assessment)


@router.get("/{assessment_id}", response_model=AssessmentDetail)
def get_assessment(assessment_id: str, db: Session = Depends(get_db)) -> AssessmentDetail:
    assessment = get_assessment_or_404(db, assessment_id)
    return _detail(db, assessment)


@router.patch("/{assessment_id}", response_model=AssessmentDetail)
def update_assessment(
    assessment_id: str, payload: AssessmentUpdate, db: Session = Depends(get_db)
) -> AssessmentDetail:
    assessment = get_assessment_or_404(db, assessment_id)
    require_authorization(db, assessment)
    data = payload.model_dump(exclude_unset=True)
    if "status" in data and data["status"] not in ASSESSMENT_STATUSES:
        raise HTTPException(status_code=400, detail="Invalid status")
    for key, value in data.items():
        setattr(assessment, key, value)
    db.commit()
    audit.log_event(
        db,
        "assessment.updated",
        assessment_id=assessment.id,
        target_ref=assessment.name,
        detail={"fields": list(data.keys())},
    )
    db.refresh(assessment)
    return _detail(db, assessment)


@router.post("/{assessment_id}/archive", response_model=AssessmentDetail)
def archive_assessment(assessment_id: str, db: Session = Depends(get_db)) -> AssessmentDetail:
    assessment = get_assessment_or_404(db, assessment_id)
    require_authorization(db, assessment)
    assessment.status = "archived"
    db.commit()
    audit.log_event(
        db,
        "assessment.archived",
        assessment_id=assessment.id,
        target_ref=assessment.name,
    )
    db.refresh(assessment)
    return _detail(db, assessment)


@router.post("/{assessment_id}/authorize", response_model=AuthorizationOut)
def acknowledge_authorization(
    assessment_id: str, payload: AuthorizationCreate, db: Session = Depends(get_db)
) -> Authorization:
    assessment = get_assessment_or_404(db, assessment_id)
    auth = get_authorization(db, assessment.id)
    if auth is None:
        auth = Authorization(
            assessment_id=assessment.id,
            acknowledged_by=payload.acknowledged_by.strip(),
            authorization_note=payload.authorization_note.strip(),
        )
        db.add(auth)
    else:
        auth.acknowledged_by = payload.acknowledged_by.strip()
        auth.authorization_note = payload.authorization_note.strip()
    db.commit()
    audit.log_event(
        db,
        "authorization.acknowledged",
        assessment_id=assessment.id,
        target_ref=assessment.name,
        detail={"acknowledged_by": auth.acknowledged_by},
    )
    db.refresh(auth)
    return auth
