from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_assessment_or_404, require_active
from app.core import audit
from app.core.scope import ScopeError, _canonical_rule, enforce_scope
from app.db.session import get_db
from app.models import ScopeRule
from app.schemas import ScopeCheckRequest, ScopeCheckResponse, ScopeRuleCreate, ScopeRuleOut

router = APIRouter(prefix="/api/assessments/{assessment_id}/scope", tags=["scope"])


@router.get("", response_model=list[ScopeRuleOut])
def list_scope(assessment_id: str, db: Session = Depends(get_db)) -> list[ScopeRule]:
    get_assessment_or_404(db, assessment_id)
    return list(
        db.scalars(
            select(ScopeRule)
            .where(ScopeRule.assessment_id == assessment_id)
            .order_by(ScopeRule.created_at)
        ).all()
    )


@router.post("", response_model=ScopeRuleOut, status_code=201)
def add_scope_rule(
    assessment_id: str, payload: ScopeRuleCreate, db: Session = Depends(get_db)
) -> ScopeRule:
    assessment = get_assessment_or_404(db, assessment_id)
    require_active(db, assessment)
    try:
        kind, value = _canonical_rule(payload.kind, payload.value)
    except (ScopeError, ValueError) as exc:
        raise HTTPException(status_code=400, detail=f"Invalid scope rule: {exc}") from exc
    duplicate = db.scalars(
        select(ScopeRule).where(
            ScopeRule.assessment_id == assessment_id,
            ScopeRule.kind == kind,
            ScopeRule.value == value,
            ScopeRule.is_excluded == payload.is_excluded,
        )
    ).first()
    if duplicate is not None:
        raise HTTPException(status_code=409, detail="This scope rule already exists")
    rule = ScopeRule(
        assessment_id=assessment_id,
        kind=kind,
        value=value,
        is_excluded=payload.is_excluded,
        note=payload.note.strip(),
    )
    db.add(rule)
    db.commit()
    audit.log_event(
        db,
        "scope.modified",
        assessment_id=assessment_id,
        target_ref=value,
        detail={"action": "add", "kind": kind, "excluded": payload.is_excluded},
    )
    db.refresh(rule)
    return rule


@router.delete("/{rule_id}", status_code=204)
def delete_scope_rule(assessment_id: str, rule_id: str, db: Session = Depends(get_db)) -> None:
    assessment = get_assessment_or_404(db, assessment_id)
    require_active(db, assessment)
    rule = db.get(ScopeRule, rule_id)
    if rule is None or rule.assessment_id != assessment_id:
        raise HTTPException(status_code=404, detail="Scope rule not found")
    value = rule.value
    db.delete(rule)
    db.commit()
    audit.log_event(
        db,
        "scope.modified",
        assessment_id=assessment_id,
        target_ref=value,
        detail={"action": "delete"},
    )


@router.post("/check", response_model=ScopeCheckResponse)
def check_scope(
    assessment_id: str, payload: ScopeCheckRequest, db: Session = Depends(get_db)
) -> ScopeCheckResponse:
    from app.config import settings

    get_assessment_or_404(db, assessment_id)
    try:
        decision = enforce_scope(
            db,
            assessment_id,
            payload.target,
            allow_private_default=settings.allow_private_targets_by_default,
            allow_loopback_default=settings.allow_loopback_targets_by_default,
        )
    except ScopeError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return ScopeCheckResponse(
        target=decision.target,
        in_scope=decision.in_scope,
        reason=decision.reason,
        resolved_ips=decision.resolved_ips,
        matched_rule=decision.matched_rule,
    )
