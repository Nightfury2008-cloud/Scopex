from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_assessment_or_404, require_authorization
from app.core import audit
from app.db.session import get_db
from app.evidence.store import EvidenceIntegrityError, safe_artifact_path
from app.models import Report
from app.reports.pdf import write_report_artifact
from app.schemas import ReportOut

router = APIRouter(tags=["reports"])


@router.post("/api/assessments/{assessment_id}/reports", response_model=ReportOut, status_code=201)
def generate_report(assessment_id: str, db: Session = Depends(get_db)) -> Report:
    assessment = get_assessment_or_404(db, assessment_id)
    require_authorization(db, assessment)
    evidence, pdf_bytes = write_report_artifact(db, assessment)
    report = Report(
        assessment_id=assessment_id,
        format="pdf",
        sha256=evidence.sha256,
        size=len(pdf_bytes),
        storage_path=evidence.storage_path,
        evidence_id=evidence.id,
    )
    db.add(report)
    db.commit()
    audit.log_event(
        db,
        "report.generated",
        assessment_id=assessment_id,
        target_ref=report.id,
        detail={"sha256": report.sha256, "size": report.size},
        is_demo=assessment.is_demo,
    )
    db.refresh(report)
    return report


@router.get("/api/reports", response_model=list[ReportOut])
def list_all_reports(
    db: Session = Depends(get_db),
    limit: int = Query(default=100, ge=1, le=500),
) -> list[Report]:
    return list(db.scalars(select(Report).order_by(Report.generated_at.desc()).limit(limit)).all())


@router.get("/api/assessments/{assessment_id}/reports", response_model=list[ReportOut])
def list_reports(assessment_id: str, db: Session = Depends(get_db)) -> list[Report]:
    assessment = get_assessment_or_404(db, assessment_id)
    require_authorization(db, assessment)
    return list(
        db.scalars(
            select(Report)
            .where(Report.assessment_id == assessment_id)
            .order_by(Report.generated_at.desc())
        ).all()
    )


@router.get("/api/reports/{report_id}/download")
def download_report(report_id: str, db: Session = Depends(get_db)) -> FileResponse:
    report = db.get(Report, report_id)
    if report is None:
        raise HTTPException(status_code=404, detail="Report not found")
    assessment = get_assessment_or_404(db, report.assessment_id)
    require_authorization(db, assessment)
    try:
        path = safe_artifact_path(report.storage_path)
    except EvidenceIntegrityError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if not path.is_file():
        raise HTTPException(status_code=410, detail="Report artifact is missing")
    audit.log_event(
        db,
        "report.downloaded",
        assessment_id=report.assessment_id,
        target_ref=report.id,
        is_demo=assessment.is_demo,
    )
    return FileResponse(
        path,
        media_type="application/pdf",
        filename=f"scopex-report-{report.id}.pdf",
    )
