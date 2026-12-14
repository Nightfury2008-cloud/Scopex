from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.audit import verify_chain
from app.db.session import get_db
from app.models import AuditEvent
from app.schemas import AuditEventOut, AuditVerification

router = APIRouter(prefix="/api/audit", tags=["audit"])


@router.get("", response_model=list[AuditEventOut])
def list_audit_events(
    db: Session = Depends(get_db),
    assessment_id: str | None = Query(default=None),
    action: str | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=1000),
) -> list[AuditEvent]:
    stmt = select(AuditEvent)
    if assessment_id:
        stmt = stmt.where(AuditEvent.assessment_id == assessment_id)
    if action:
        stmt = stmt.where(AuditEvent.action == action)
    stmt = stmt.order_by(AuditEvent.timestamp.desc()).limit(limit)
    return list(db.scalars(stmt).all())


@router.get("/verify", response_model=AuditVerification)
def verify_audit_log(db: Session = Depends(get_db)) -> AuditVerification:
    valid, checked, message, first_invalid_id = verify_chain(db)
    return AuditVerification(
        valid=valid,
        checked=checked,
        message=message,
        first_invalid_id=first_invalid_id,
    )
