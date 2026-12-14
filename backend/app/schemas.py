from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

SEVERITIES = ("critical", "high", "medium", "low", "info")
CONFIDENCES = ("confirmed", "likely", "possible")
CLASSIFICATIONS = ("observation", "potential", "verified")
FINDING_STATUSES = ("open", "in_review", "resolved", "accepted_risk", "false_positive")
ASSESSMENT_STATUSES = ("draft", "active", "archived")


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# ---- Assessment ----
class AssessmentCreate(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    description: str = ""
    client_note: str = ""
    acknowledged_by: str = Field(min_length=2, max_length=200)
    authorization_note: str = Field(min_length=3, max_length=2000)


class AssessmentUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=200)
    description: str | None = None
    client_note: str | None = None
    status: str | None = None


class AuthorizationCreate(BaseModel):
    acknowledged_by: str = Field(min_length=2, max_length=200)
    authorization_note: str = Field(min_length=3, max_length=2000)


class AuthorizationOut(ORMModel):
    id: str
    acknowledged_by: str
    authorization_note: str
    acknowledged_at: datetime


class AssessmentOut(ORMModel):
    id: str
    name: str
    description: str
    client_note: str
    status: str
    is_demo: bool
    created_at: datetime
    updated_at: datetime


class AssessmentDetail(AssessmentOut):
    authorization: AuthorizationOut | None = None
    scope_rules: list[ScopeRuleOut] = []
    finding_counts: dict[str, int] = {}
    evidence_count: int = 0


# ---- Scope ----
class ScopeRuleCreate(BaseModel):
    kind: str = Field(pattern="^(host|cidr|url)$")
    value: str = Field(min_length=1, max_length=500)
    is_excluded: bool = False
    note: str = ""


class ScopeRuleOut(ORMModel):
    id: str
    kind: str
    value: str
    is_excluded: bool
    note: str
    created_at: datetime


class ScopeCheckRequest(BaseModel):
    target: str = Field(min_length=1, max_length=500)


class ScopeCheckResponse(BaseModel):
    target: str
    in_scope: bool
    reason: str
    resolved_ips: list[str] = []
    matched_rule: str | None = None


# ---- Runs ----
class RunCreate(BaseModel):
    checks: list[str] = Field(min_length=1)
    targets: list[str] = []
    params: dict[str, Any] = {}


class CheckResultOut(ORMModel):
    id: str
    check_id: str
    check_name: str
    target: str
    status: str
    summary: str
    error: str
    evidence_id: str | None
    duration_ms: int


class RunOut(ORMModel):
    id: str
    assessment_id: str
    status: str
    error: str
    started_at: datetime | None
    finished_at: datetime | None
    created_at: datetime
    config_json: str


class RunProgress(BaseModel):
    total: int = 0
    completed: int = 0
    failed: int = 0
    refused: int = 0
    percent: int = 0
    active: bool = False


class RunDetail(RunOut):
    results: list[CheckResultOut] = []
    progress: RunProgress = RunProgress()


class CheckInfo(BaseModel):
    id: str
    name: str
    category: str
    description: str
    target_kinds: list[str]
    network_access: bool


# ---- Evidence ----
class EvidenceOut(ORMModel):
    id: str
    assessment_id: str
    run_id: str | None
    check_id: str | None
    kind: str
    origin: str
    source: str
    target: str
    summary: str
    sha256: str
    size: int
    content_type: str
    verification_status: str
    metadata_json: str
    is_demo: bool
    created_at: datetime


class EvidenceDetail(EvidenceOut):
    raw_content: str | None = None
    related_finding_ids: list[str] = []


class VerificationResult(BaseModel):
    evidence_id: str
    status: str
    expected_sha256: str
    actual_sha256: str
    verified: bool
    message: str


# ---- Findings ----
class FindingCreate(BaseModel):
    title: str = Field(min_length=2, max_length=300)
    category: str = ""
    severity: str = Field(default="info", pattern="^(critical|high|medium|low|info)$")
    confidence: str = Field(default="possible", pattern="^(confirmed|likely|possible)$")
    classification: str = Field(default="potential", pattern="^(observation|potential|verified)$")
    status: str = Field(
        default="open", pattern="^(open|in_review|resolved|accepted_risk|false_positive)$"
    )
    description: str = ""
    remediation: str = ""
    notes: str = ""
    affected_target: str = ""
    evidence_ids: list[str] = []


class FindingUpdate(BaseModel):
    title: str | None = None
    category: str | None = None
    severity: str | None = Field(default=None, pattern="^(critical|high|medium|low|info)$")
    confidence: str | None = Field(default=None, pattern="^(confirmed|likely|possible)$")
    classification: str | None = Field(default=None, pattern="^(observation|potential|verified)$")
    status: str | None = Field(
        default=None,
        pattern="^(open|in_review|resolved|accepted_risk|false_positive)$",
    )
    description: str | None = None
    remediation: str | None = None
    notes: str | None = None
    affected_target: str | None = None
    evidence_ids: list[str] | None = None


class FindingOut(ORMModel):
    id: str
    assessment_id: str
    title: str
    category: str
    severity: str
    confidence: str
    classification: str
    status: str
    description: str
    remediation: str
    notes: str
    affected_target: str
    dedupe_key: str
    source: str
    is_demo: bool
    created_at: datetime
    updated_at: datetime
    evidence_ids: list[str] = []


# ---- Imports ----
class ImportResult(BaseModel):
    import_kind: str
    evidence_id: str
    created_findings: int
    skipped_duplicates: int
    scope_filtered: int = 0
    summary: str
    details: dict[str, Any] = {}


class ImportOut(ORMModel):
    id: str
    assessment_id: str
    evidence_id: str | None
    import_kind: str
    filename: str
    summary: str
    findings_created: int
    duplicates_skipped: int
    scope_filtered: int
    is_demo: bool
    created_at: datetime


# ---- Reports ----
class ReportOut(ORMModel):
    id: str
    assessment_id: str
    format: str
    sha256: str
    size: int
    storage_path: str
    evidence_id: str | None
    generated_at: datetime


# ---- Audit ----
class AuditEventOut(ORMModel):
    id: str
    timestamp: datetime
    actor: str
    action: str
    assessment_id: str | None
    target_ref: str
    detail_json: str
    prev_hash: str
    event_hash: str


class AuditVerification(BaseModel):
    valid: bool
    checked: int
    message: str
    first_invalid_id: str | None = None


# ---- Dashboard / System ----
class DashboardCounts(BaseModel):
    total_assessments: int
    active_assessments: int
    archived_assessments: int
    total_findings: int
    findings_by_severity: dict[str, int]
    evidence_count: int
    findings_by_status: dict[str, int]


class RecentActivity(BaseModel):
    id: str
    timestamp: datetime
    action: str
    target_ref: str
    assessment_id: str | None


class RecentEvidence(BaseModel):
    id: str
    summary: str
    kind: str
    origin: str
    assessment_id: str
    verification_status: str
    created_at: datetime


class AssessmentStatusCount(BaseModel):
    status: str
    count: int


class DashboardOut(BaseModel):
    counts: DashboardCounts
    recent_activity: list[RecentActivity]
    recent_evidence: list[RecentEvidence]
    recent_findings: list[FindingOut]
    assessment_status: list[AssessmentStatusCount]
    stop_engaged: bool


class SessionInfo(BaseModel):
    token: str
    app: str
    version: str
    loopback_binding: bool


class SystemInfo(BaseModel):
    app: str
    version: str
    tagline: str
    host: str
    port: int
    data_dir: str
    database_url: str
    database_exists: bool
    database_size: int
    evidence_blob_count: int
    evidence_total_size: int
    python_version: str
    platform: str
    loopback_binding: bool
    max_import_bytes: int
    check_timeout_seconds: float
    max_concurrency: int
    stop_engaged: bool
