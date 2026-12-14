from __future__ import annotations

import platform
import sys

from fastapi import APIRouter, Depends, Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import __version__
from app.config import APP_NAME, TAGLINE, settings
from app.core import audit
from app.core.security import TOKEN_COOKIE, session_token
from app.core.stop import stop_controller
from app.db.session import get_db
from app.evidence.store import find_orphan_blobs, prune_orphan_blobs
from app.models import Assessment, AuditEvent, Evidence, Finding
from app.schemas import (
    AssessmentStatusCount,
    DashboardCounts,
    DashboardOut,
    FindingOut,
    RecentActivity,
    RecentEvidence,
    SessionInfo,
    SystemInfo,
)

router = APIRouter(tags=["system"])

SEVERITIES = ("critical", "high", "medium", "low", "info")
STATUSES = ("open", "in_review", "resolved", "accepted_risk", "false_positive")


@router.get("/api/health")
def health() -> dict:
    return {"status": "ok", "app": APP_NAME, "version": __version__}


@router.get("/api/session", response_model=SessionInfo)
def create_session(response: Response) -> SessionInfo:
    token = session_token()
    response.set_cookie(
        TOKEN_COOKIE,
        token,
        httponly=True,
        samesite="strict",
        secure=False,
        path="/",
    )
    return SessionInfo(
        token=token,
        app=APP_NAME,
        version=__version__,
        loopback_binding=settings.host in {"127.0.0.1", "::1", "localhost"},
    )


@router.get("/api/system/info", response_model=SystemInfo)
def system_info(db: Session = Depends(get_db)) -> SystemInfo:
    db_size = 0
    try:
        db_size = settings.db_path.stat().st_size if settings.db_path.exists() else 0
    except OSError:
        db_size = 0
    blob_count = db.scalar(select(func.count()).select_from(Evidence)) or 0
    evidence_size = db.scalar(select(func.coalesce(func.sum(Evidence.size), 0))) or 0
    return SystemInfo(
        app=APP_NAME,
        version=__version__,
        tagline=TAGLINE,
        host=settings.host,
        port=settings.port,
        data_dir=str(settings.data_dir),
        database_url=settings.database_url,
        database_exists=settings.db_path.exists(),
        database_size=db_size,
        evidence_blob_count=blob_count,
        evidence_total_size=evidence_size,
        python_version=sys.version.split()[0],
        platform=f"{platform.system()} {platform.release()}",
        loopback_binding=settings.host in {"127.0.0.1", "::1", "localhost"},
        max_import_bytes=settings.max_import_bytes,
        check_timeout_seconds=settings.check_timeout_seconds,
        max_concurrency=settings.max_concurrency,
        stop_engaged=stop_controller.engaged,
    )


@router.get("/api/dashboard", response_model=DashboardOut)
def dashboard(db: Session = Depends(get_db)) -> DashboardOut:
    total_assessments = db.scalar(select(func.count()).select_from(Assessment)) or 0
    active_assessments = (
        db.scalar(select(func.count()).select_from(Assessment).where(Assessment.status == "active"))
        or 0
    )
    archived_assessments = (
        db.scalar(
            select(func.count()).select_from(Assessment).where(Assessment.status == "archived")
        )
        or 0
    )
    total_findings = db.scalar(select(func.count()).select_from(Finding)) or 0
    evidence_count = db.scalar(select(func.count()).select_from(Evidence)) or 0
    findings_by_severity = {s: 0 for s in SEVERITIES}
    for severity, count in db.execute(
        select(Finding.severity, func.count()).group_by(Finding.severity)
    ).all():
        findings_by_severity[severity] = count
    findings_by_status = {s: 0 for s in STATUSES}
    for status, count in db.execute(
        select(Finding.status, func.count()).group_by(Finding.status)
    ).all():
        findings_by_status[status] = count

    recent_activity = [
        RecentActivity(
            id=e.id,
            timestamp=e.timestamp,
            action=e.action,
            target_ref=e.target_ref,
            assessment_id=e.assessment_id,
        )
        for e in db.scalars(
            select(AuditEvent).order_by(AuditEvent.timestamp.desc()).limit(10)
        ).all()
    ]
    recent_evidence = [
        RecentEvidence(
            id=e.id,
            summary=e.summary,
            kind=e.kind,
            origin=e.origin,
            assessment_id=e.assessment_id,
            verification_status=e.verification_status,
            created_at=e.created_at,
        )
        for e in db.scalars(select(Evidence).order_by(Evidence.created_at.desc()).limit(6)).all()
    ]
    recent_findings = [
        FindingOut.model_validate(f)
        for f in db.scalars(select(Finding).order_by(Finding.created_at.desc()).limit(5)).all()
    ]
    status_rows = db.execute(
        select(Assessment.status, func.count()).group_by(Assessment.status)
    ).all()
    assessment_status = [
        AssessmentStatusCount(status=status, count=count) for status, count in status_rows
    ]
    counts = DashboardCounts(
        total_assessments=total_assessments,
        active_assessments=active_assessments,
        archived_assessments=archived_assessments,
        total_findings=total_findings,
        findings_by_severity=findings_by_severity,
        evidence_count=evidence_count,
        findings_by_status=findings_by_status,
    )
    return DashboardOut(
        counts=counts,
        recent_activity=recent_activity,
        recent_evidence=recent_evidence,
        recent_findings=recent_findings,
        assessment_status=assessment_status,
        stop_engaged=stop_controller.engaged,
    )


@router.get("/api/stop")
def stop_status() -> dict:
    return {"engaged": stop_controller.engaged}


@router.post("/api/stop")
def engage_stop(db: Session = Depends(get_db)) -> dict:
    from app.runner.engine import runner_engine

    active = runner_engine.stop_all()
    audit.log_event(
        db,
        "global_stop.engaged",
        target_ref="global",
        detail={"active_runs_cancelled": active},
    )
    return {"engaged": True, "active_runs_cancelled": active}


@router.post("/api/stop/clear")
def clear_stop(db: Session = Depends(get_db)) -> dict:
    from app.runner.engine import runner_engine

    runner_engine.clear_stop()
    audit.log_event(db, "global_stop.cleared", target_ref="global")
    return {"engaged": False}


@router.get("/api/system/orphans")
def list_orphan_blobs(db: Session = Depends(get_db)) -> dict:
    orphans = find_orphan_blobs(db)
    return {"count": len(orphans), "paths": orphans}


@router.post("/api/system/orphans/prune")
def prune_orphans(db: Session = Depends(get_db)) -> dict:
    removed = prune_orphan_blobs(db)
    audit.log_event(
        db,
        "maintenance.orphans_pruned",
        target_ref="system",
        detail={"removed": removed},
    )
    return {"removed": removed}
