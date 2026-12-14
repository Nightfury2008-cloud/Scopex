from __future__ import annotations

import json

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_assessment_or_404, require_active
from app.config import settings
from app.core import audit
from app.core.scope import ScopeError, enforce_scope, is_network_target
from app.db.session import get_db
from app.evidence.store import create_evidence
from app.findings.derive import persist_findings
from app.models import ImportRecord
from app.runner.base import FindingDraft
from app.runner.importers.nmap_xml import ImportError_, parse_nmap_xml
from app.runner.importers.sarif import SarifImportError, parse_sarif
from app.schemas import ImportOut, ImportResult

router = APIRouter(prefix="/api/assessments/{assessment_id}/imports", tags=["imports"])


@router.get("", response_model=list[ImportOut])
def list_imports(assessment_id: str, db: Session = Depends(get_db)) -> list[ImportRecord]:
    get_assessment_or_404(db, assessment_id)
    return list(
        db.scalars(
            select(ImportRecord)
            .where(ImportRecord.assessment_id == assessment_id)
            .order_by(ImportRecord.created_at.desc())
        ).all()
    )


def _reconcile_scope(
    db: Session, assessment_id: str, drafts: list[FindingDraft]
) -> tuple[list[FindingDraft], int]:
    kept: list[FindingDraft] = []
    filtered = 0
    for draft in drafts:
        if is_network_target(draft.target):
            try:
                decision = enforce_scope(
                    db,
                    assessment_id,
                    draft.target,
                    allow_private_default=settings.allow_private_targets_by_default,
                    allow_loopback_default=settings.allow_loopback_targets_by_default,
                )
            except ScopeError:
                filtered += 1
                continue
            if not decision.in_scope:
                filtered += 1
                continue
        kept.append(draft)
    return kept, filtered


@router.post("/{import_kind}", response_model=ImportResult)
async def import_file(
    assessment_id: str,
    import_kind: str,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
) -> ImportResult:
    assessment = get_assessment_or_404(db, assessment_id)
    require_active(db, assessment)
    if import_kind not in {"nmap", "sarif"}:
        raise HTTPException(status_code=400, detail="Unsupported import kind")

    data = await file.read(settings.max_import_bytes + 1)
    if len(data) > settings.max_import_bytes:
        raise HTTPException(
            status_code=413,
            detail=f"File exceeds the {settings.max_import_bytes} byte import limit.",
        )

    filename = (file.filename or "upload").replace("\x00", "")[:200]

    try:
        if import_kind == "nmap":
            parsed = parse_nmap_xml(data)
            content_type = "application/xml"
        else:
            parsed = parse_sarif(data)
            content_type = "application/json"
    except (ImportError_, SarifImportError) as exc:
        audit.log_event(
            db,
            "import.rejected",
            assessment_id=assessment_id,
            target_ref=filename,
            detail={"kind": import_kind, "error": str(exc)[:1000]},
            is_demo=assessment.is_demo,
        )
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    drafts, scope_filtered = _reconcile_scope(db, assessment_id, parsed.findings)
    evidence = create_evidence(
        db,
        assessment_id=assessment_id,
        kind=import_kind,
        origin="import",
        source=f"Imported file: {filename}",
        summary=parsed.summary,
        content=data,
        content_type=content_type,
        target="",
        metadata={
            "filename": filename,
            "import_kind": import_kind,
            "scope_filtered": scope_filtered,
        },
        is_demo=assessment.is_demo,
    )
    created, skipped = persist_findings(
        db,
        assessment_id=assessment_id,
        drafts=drafts,
        evidence=evidence,
        is_demo=assessment.is_demo,
        source="import",
    )
    record = ImportRecord(
        assessment_id=assessment_id,
        evidence_id=evidence.id,
        import_kind=import_kind,
        filename=filename,
        summary=parsed.summary,
        normalized_json=json.dumps(parsed.normalized, default=str, sort_keys=True),
        findings_created=created,
        duplicates_skipped=skipped,
        scope_filtered=scope_filtered,
        is_demo=assessment.is_demo,
    )
    db.add(record)
    audit.log_event(
        db,
        "import.completed",
        assessment_id=assessment_id,
        target_ref=evidence.id,
        detail={
            "kind": import_kind,
            "filename": filename,
            "findings_created": created,
            "duplicates_skipped": skipped,
            "scope_filtered": scope_filtered,
        },
        is_demo=assessment.is_demo,
        commit=False,
    )
    db.commit()
    return ImportResult(
        import_kind=import_kind,
        evidence_id=evidence.id,
        created_findings=created,
        skipped_duplicates=skipped,
        scope_filtered=scope_filtered,
        summary=parsed.summary,
        details={
            "filename": filename,
            "total_observations": len(parsed.findings),
            "accepted_observations": len(drafts),
            "import_record_id": record.id,
        },
    )
