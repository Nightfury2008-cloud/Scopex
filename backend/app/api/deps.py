from __future__ import annotations

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Assessment, Authorization


def get_assessment_or_404(db: Session, assessment_id: str) -> Assessment:
    assessment = db.get(Assessment, assessment_id)
    if assessment is None:
        raise HTTPException(status_code=404, detail="Assessment not found")
    return assessment


def get_authorization(db: Session, assessment_id: str) -> Authorization | None:
    return db.scalars(
        select(Authorization).where(Authorization.assessment_id == assessment_id)
    ).first()


def require_authorization(db: Session, assessment: Assessment) -> Authorization:
    auth = get_authorization(db, assessment.id)
    if auth is None:
        raise HTTPException(
            status_code=403,
            detail="This assessment has no recorded authorization acknowledgement.",
        )
    return auth


def require_active(db: Session, assessment: Assessment) -> None:
    if assessment.status == "archived":
        raise HTTPException(status_code=409, detail="Assessment is archived.")
    require_authorization(db, assessment)
