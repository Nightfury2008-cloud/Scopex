from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import FileResponse
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.api.deps import get_assessment_or_404, require_authorization
from app.core import audit
from app.db.session import get_db
from app.evidence.store import EvidenceIntegrityError, safe_artifact_path, verify_blob
from app.models import Evidence
from app.schemas import EvidenceDetail, EvidenceOut, VerificationResult

router = APIRouter(prefix="/api/evidence", tags=["evidence"])


@router.get("", response_model=list[EvidenceOut])
def list_evidence(
    db: Session = Depends(get_db),
    assessment_id: str | None = Query(default=None),
    kind: str | None = Query(default=None),
    origin: str | None = Query(default=None),
    verification_status: str | None = Query(default=None),
    search: str | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
) -> list[Evidence]:
    if assessment_id:
        assessment = get_assessment_or_404(db, assessment_id)
        require_authorization(db, assessment)
    stmt = select(Evidence)
    if assessment_id:
        stmt = stmt.where(Evidence.assessment_id == assessment_id)
    if kind:
        stmt = stmt.where(Evidence.kind == kind)
    if origin:
        stmt = stmt.where(Evidence.origin == origin)
    if verification_status:
        stmt = stmt.where(Evidence.verification_status == verification_status)
    if search:
        like = f"%{search.lower()}%"
        stmt = stmt.where(
            or_(
                func.lower(Evidence.summary).like(like),
                func.lower(Evidence.target).like(like),
                func.lower(Evidence.source).like(like),
                func.lower(Evidence.sha256).like(like),
            )
        )
    stmt = stmt.order_by(Evidence.created_at.desc()).limit(limit)
    return list(db.scalars(stmt).all())


@router.get("/{evidence_id}", response_model=EvidenceDetail)
def get_evidence(evidence_id: str, db: Session = Depends(get_db)) -> EvidenceDetail:
    evidence = db.scalars(
        select(Evidence).where(Evidence.id == evidence_id).options(selectinload(Evidence.findings))
    ).first()
    if evidence is None:
        raise HTTPException(status_code=404, detail="Evidence not found")
    assessment = get_assessment_or_404(db, evidence.assessment_id)
    require_authorization(db, assessment)
    detail = EvidenceDetail.model_validate(evidence)
    detail.related_finding_ids = [f.id for f in evidence.findings]
    if evidence.content_type in {"application/json", "text/plain", "application/xml"}:
        try:
            with safe_artifact_path(evidence.storage_path).open("rb") as handle:
                detail.raw_content = handle.read(512 * 1024).decode("utf-8", "replace")
        except (OSError, EvidenceIntegrityError):
            detail.raw_content = None
    return detail


@router.post("/{evidence_id}/verify", response_model=VerificationResult)
def verify_evidence(evidence_id: str, db: Session = Depends(get_db)) -> VerificationResult:
    evidence = db.get(Evidence, evidence_id)
    if evidence is None:
        raise HTTPException(status_code=404, detail="Evidence not found")
    assessment = get_assessment_or_404(db, evidence.assessment_id)
    require_authorization(db, assessment)
    ok, actual, message = verify_blob(evidence.sha256, evidence.storage_path)
    evidence.verification_status = "verified" if ok else "mismatch"
    audit.log_event(
        db,
        "evidence.verified",
        assessment_id=evidence.assessment_id,
        target_ref=evidence.id,
        detail={"verified": ok, "sha256": evidence.sha256, "actual_sha256": actual},
        is_demo=evidence.is_demo,
        commit=False,
    )
    db.commit()
    return VerificationResult(
        evidence_id=evidence.id,
        status=evidence.verification_status,
        expected_sha256=evidence.sha256,
        actual_sha256=actual,
        verified=ok,
        message=message,
    )


@router.get("/{evidence_id}/download")
def download_evidence(evidence_id: str, db: Session = Depends(get_db)) -> FileResponse:
    evidence = db.get(Evidence, evidence_id)
    if evidence is None:
        raise HTTPException(status_code=404, detail="Evidence not found")
    assessment = get_assessment_or_404(db, evidence.assessment_id)
    require_authorization(db, assessment)
    try:
        path = safe_artifact_path(evidence.storage_path)
    except EvidenceIntegrityError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if not path.is_file():
        raise HTTPException(status_code=410, detail="Evidence blob is missing")
    filename = f"{evidence.id}-{evidence.kind}"
    if evidence.content_type == "application/pdf":
        filename += ".pdf"
    elif evidence.content_type == "application/json":
        filename += ".json"
    elif evidence.content_type == "application/xml":
        filename += ".xml"
    else:
        filename += ".bin"
    audit.log_event(
        db,
        "evidence.downloaded",
        assessment_id=evidence.assessment_id,
        target_ref=evidence.id,
        is_demo=evidence.is_demo,
    )
    return FileResponse(
        path,
        media_type=evidence.content_type,
        filename=filename,
    )
