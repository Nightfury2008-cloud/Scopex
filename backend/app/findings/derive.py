from __future__ import annotations

import hashlib
import re

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Evidence, Finding
from app.runner.base import FindingDraft


def normalize_text(value: str) -> str:
    return re.sub(r"\s+", " ", value.strip().lower())


def compute_dedupe_key(source: str, target: str, title: str) -> str:
    basis = f"{normalize_text(source)}|{normalize_text(target)}|{normalize_text(title)}"
    return hashlib.sha256(basis.encode()).hexdigest()[:32]


def finding_exists(db: Session, assessment_id: str, dedupe_key: str) -> Finding | None:
    return db.scalars(
        select(Finding).where(
            Finding.assessment_id == assessment_id, Finding.dedupe_key == dedupe_key
        )
    ).first()


def persist_findings(
    db: Session,
    *,
    assessment_id: str,
    drafts: list[FindingDraft],
    evidence: Evidence | None,
    is_demo: bool = False,
    source: str = "check",
) -> tuple[int, int]:
    created = 0
    skipped = 0
    for draft in drafts:
        existing = finding_exists(db, assessment_id, draft.dedupe_key)
        if existing is not None:
            if evidence is not None and evidence not in existing.evidence:
                existing.evidence.append(evidence)
            skipped += 1
            continue
        finding = Finding(
            assessment_id=assessment_id,
            title=draft.title[:300],
            category=draft.category,
            severity=draft.severity,
            confidence=draft.confidence,
            classification=draft.classification,
            status="open",
            description=draft.description,
            remediation=draft.remediation,
            affected_target=draft.target[:500],
            dedupe_key=draft.dedupe_key,
            source=source,
            is_demo=is_demo,
        )
        if evidence is not None:
            finding.evidence.append(evidence)
        db.add(finding)
        created += 1
    db.flush()
    return created, skipped
