from __future__ import annotations

from dataclasses import dataclass, field

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models import Assessment, Evidence, Finding

SEVERITY_ORDER = ("critical", "high", "medium", "low", "info")


@dataclass
class ReportModel:
    assessment: Assessment
    authorization: object | None
    scope_rules: list
    findings: list[Finding]
    evidence: list[Evidence]
    severity_counts: dict[str, int] = field(default_factory=dict)
    source_counts: dict[str, int] = field(default_factory=dict)


def build_report_model(db: Session, assessment: Assessment) -> ReportModel:
    findings = list(
        db.scalars(
            select(Finding)
            .where(Finding.assessment_id == assessment.id)
            .options(selectinload(Finding.evidence))
        ).all()
    )
    findings.sort(
        key=lambda f: (
            SEVERITY_ORDER.index(f.severity)
            if f.severity in SEVERITY_ORDER
            else len(SEVERITY_ORDER)
        )
    )
    evidence = list(
        db.scalars(
            select(Evidence)
            .where(Evidence.assessment_id == assessment.id)
            .order_by(Evidence.created_at)
        ).all()
    )
    severity_counts: dict[str, int] = {s: 0 for s in SEVERITY_ORDER}
    source_counts: dict[str, int] = {}
    for finding in findings:
        severity_counts[finding.severity] = severity_counts.get(finding.severity, 0) + 1
        source_counts[finding.source] = source_counts.get(finding.source, 0) + 1
    return ReportModel(
        assessment=assessment,
        authorization=assessment.authorization,
        scope_rules=list(assessment.scope_rules),
        findings=findings,
        evidence=evidence,
        severity_counts=severity_counts,
        source_counts=source_counts,
    )
