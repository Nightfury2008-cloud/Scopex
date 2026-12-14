from __future__ import annotations

import json

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_assessment_or_404, require_active, require_authorization
from app.config import settings
from app.core import audit
from app.core.scope import ScopeError, enforce_scope, parse_target
from app.core.stop import stop_controller
from app.db.session import get_db
from app.models import Run
from app.runner.engine import runner_engine
from app.runner.registry import UnknownCheckError, all_checks, get_check
from app.schemas import CheckInfo, RunCreate, RunDetail, RunOut, RunProgress

router = APIRouter(tags=["runs"])


def _kind(target: str) -> str:
    try:
        return "url" if parse_target(target).is_url else "host"
    except ScopeError as exc:
        raise HTTPException(status_code=400, detail=f"Invalid target: {exc}") from exc


def _progress(run: Run) -> RunProgress:
    try:
        config = json.loads(run.config_json or "{}")
        check_ids = config.get("checks", [])
        targets = config.get("targets", [])
    except (ValueError, TypeError):
        check_ids, targets = [], []
    total = 0
    for check_id in check_ids:
        try:
            check = get_check(check_id)
        except UnknownCheckError:
            continue
        if "local" in check.target_kinds:
            total += 1
        else:
            total += sum(1 for target in targets if _kind_safe(target) in check.target_kinds)
    completed = len(run.results)
    failed = sum(1 for item in run.results if item.status in {"error", "timeout", "failed"})
    refused = sum(1 for item in run.results if item.status == "refused")
    percent = int((completed / total) * 100) if total else (100 if run.status == "completed" else 0)
    return RunProgress(
        total=total,
        completed=completed,
        failed=failed,
        refused=refused,
        percent=min(percent, 100),
        active=runner_engine.is_active(run.id),
    )


def _kind_safe(target: str) -> str:
    try:
        return "url" if parse_target(target).is_url else "host"
    except ScopeError:
        return ""


@router.get("/api/checks", response_model=list[CheckInfo])
def list_checks() -> list[CheckInfo]:
    return [
        CheckInfo(
            id=check.id,
            name=check.name,
            category=check.category,
            description=check.description,
            target_kinds=list(check.target_kinds),
            network_access=check.network_access,
        )
        for check in all_checks()
    ]


@router.post("/api/assessments/{assessment_id}/runs", response_model=RunOut, status_code=201)
async def create_run(assessment_id: str, payload: RunCreate, db: Session = Depends(get_db)) -> Run:
    assessment = get_assessment_or_404(db, assessment_id)
    require_active(db, assessment)
    if stop_controller.engaged:
        raise HTTPException(
            status_code=409,
            detail="Global stop is engaged. Clear it before starting new runs.",
        )

    checks = []
    for check_id in payload.checks:
        try:
            checks.append(get_check(check_id))
        except UnknownCheckError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
    if not checks:
        raise HTTPException(status_code=400, detail="No valid checks selected.")

    targets = [t.strip() for t in payload.targets if t.strip()]
    target_kinds = {target: _kind(target) for target in targets}
    for check in checks:
        if "local" in check.target_kinds:
            continue
        if not any(kind in check.target_kinds for kind in target_kinds.values()):
            raise HTTPException(
                status_code=400,
                detail=f"Check '{check.id}' requires a target of kind: {', '.join(check.target_kinds)}.",
            )
    if targets and not any(
        kind in check.target_kinds
        for kind in target_kinds.values()
        for check in checks
        if "local" not in check.target_kinds
    ):
        raise HTTPException(status_code=400, detail="No selected check accepts these target kinds.")

    for target in targets:
        try:
            decision = enforce_scope(
                db,
                assessment_id,
                target,
                allow_private_default=settings.allow_private_targets_by_default,
                allow_loopback_default=settings.allow_loopback_targets_by_default,
            )
        except ScopeError as exc:
            raise HTTPException(status_code=400, detail=f"Invalid target: {exc}") from exc
        if not decision.in_scope:
            audit.log_event(
                db,
                "run.scope_refused",
                assessment_id=assessment_id,
                target_ref=target,
                detail={"reason": decision.reason},
                is_demo=assessment.is_demo,
            )
            raise HTTPException(
                status_code=403, detail=f"Target '{target}' is out of scope: {decision.reason}"
            )

    config = {
        "checks": [c.id for c in checks],
        "targets": targets,
        "params": payload.params,
    }
    run = Run(
        assessment_id=assessment_id,
        status="queued",
        config_json=json.dumps(config, sort_keys=True),
    )
    db.add(run)
    db.flush()
    audit.log_event(
        db,
        "run.created",
        assessment_id=assessment_id,
        target_ref=run.id,
        detail=config,
        is_demo=assessment.is_demo,
        commit=False,
    )
    db.commit()
    db.refresh(run)
    runner_engine.launch(run.id, targets)
    return run


@router.get("/api/runs", response_model=list[RunOut])
def list_all_runs(
    db: Session = Depends(get_db),
    limit: int = Query(default=100, ge=1, le=500),
) -> list[Run]:
    return list(db.scalars(select(Run).order_by(Run.created_at.desc()).limit(limit)).all())


@router.get("/api/assessments/{assessment_id}/runs", response_model=list[RunOut])
def list_runs(
    assessment_id: str,
    db: Session = Depends(get_db),
    limit: int = Query(default=50, ge=1, le=200),
) -> list[Run]:
    get_assessment_or_404(db, assessment_id)
    return list(
        db.scalars(
            select(Run)
            .where(Run.assessment_id == assessment_id)
            .order_by(Run.created_at.desc())
            .limit(limit)
        ).all()
    )


@router.get("/api/runs/{run_id}", response_model=RunDetail)
def get_run(run_id: str, db: Session = Depends(get_db)) -> RunDetail:
    run = db.get(Run, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Run not found")
    detail = RunDetail.model_validate(run)
    detail.results = sorted(run.results, key=lambda r: r.created_at)
    detail.progress = _progress(run)
    return detail


@router.post("/api/runs/{run_id}/stop", response_model=RunOut)
def stop_run(run_id: str, db: Session = Depends(get_db)) -> Run:
    run = db.get(Run, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Run not found")
    assessment = get_assessment_or_404(db, run.assessment_id)
    require_authorization(db, assessment)
    runner_engine.cancel_run(run_id)
    if run.status in {"queued", "running"}:
        from datetime import UTC, datetime

        run.status = "stopped"
        run.finished_at = datetime.now(UTC)
    audit.log_event(
        db,
        "run.cancelled",
        assessment_id=run.assessment_id,
        target_ref=run_id,
        is_demo=assessment.is_demo,
        commit=False,
    )
    db.commit()
    db.refresh(run)
    return run
