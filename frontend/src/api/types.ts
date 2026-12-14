export type Severity = 'critical' | 'high' | 'medium' | 'low' | 'info'
export type Confidence = 'confirmed' | 'likely' | 'possible'
export type Classification = 'observation' | 'potential' | 'verified'
export type FindingStatus = 'open' | 'in_review' | 'resolved' | 'accepted_risk' | 'false_positive'
export type AssessmentStatus = 'draft' | 'active' | 'archived'
export type RunStatus = 'queued' | 'running' | 'completed' | 'failed' | 'stopped'

export interface Authorization {
  id: string
  acknowledged_by: string
  authorization_note: string
  acknowledged_at: string
}

export interface Assessment {
  id: string
  name: string
  description: string
  client_note: string
  status: AssessmentStatus
  is_demo: boolean
  created_at: string
  updated_at: string
}

export interface AssessmentDetail extends Assessment {
  authorization: Authorization | null
  scope_rules: ScopeRule[]
  finding_counts: Record<Severity, number>
  evidence_count: number
}

export interface ScopeRule {
  id: string
  kind: 'host' | 'cidr' | 'url'
  value: string
  is_excluded: boolean
  note: string
  created_at: string
}

export interface ScopeCheck {
  target: string
  in_scope: boolean
  reason: string
  resolved_ips: string[]
  matched_rule: string | null
}

export interface CheckInfo {
  id: string
  name: string
  category: string
  description: string
  target_kinds: string[]
  network_access: boolean
}

export interface Run {
  id: string
  assessment_id: string
  status: RunStatus
  error: string
  started_at: string | null
  finished_at: string | null
  created_at: string
  config_json: string
}

export interface RunProgress {
  total: number
  completed: number
  failed: number
  refused: number
  percent: number
  active: boolean
}

export interface CheckResult {
  id: string
  check_id: string
  check_name: string
  target: string
  status: string
  summary: string
  error: string
  evidence_id: string | null
  duration_ms: number
}

export interface RunDetail extends Run {
  results: CheckResult[]
  progress: RunProgress
}

export interface Evidence {
  id: string
  assessment_id: string
  run_id: string | null
  check_id: string | null
  kind: string
  origin: string
  source: string
  target: string
  summary: string
  sha256: string
  size: number
  content_type: string
  verification_status: string
  metadata_json: string
  is_demo: boolean
  created_at: string
}

export interface EvidenceDetail extends Evidence {
  raw_content: string | null
  related_finding_ids: string[]
}

export interface Finding {
  id: string
  assessment_id: string
  title: string
  category: string
  severity: Severity
  confidence: Confidence
  classification: Classification
  status: FindingStatus
  description: string
  remediation: string
  notes: string
  affected_target: string
  dedupe_key: string
  source: string
  is_demo: boolean
  created_at: string
  updated_at: string
  evidence_ids: string[]
}

export interface ImportRecord {
  id: string
  assessment_id: string
  evidence_id: string | null
  import_kind: string
  filename: string
  summary: string
  findings_created: number
  duplicates_skipped: number
  scope_filtered: number
  is_demo: boolean
  created_at: string
}

export interface ImportResult {
  import_kind: string
  evidence_id: string
  created_findings: number
  skipped_duplicates: number
  scope_filtered: number
  summary: string
  details: Record<string, unknown>
}

export interface Report {
  id: string
  assessment_id: string
  format: string
  sha256: string
  size: number
  storage_path: string
  evidence_id: string | null
  generated_at: string
}

export interface VerificationResult {
  evidence_id: string
  status: string
  expected_sha256: string
  actual_sha256: string
  verified: boolean
  message: string
}

export interface AuditEvent {
  id: string
  timestamp: string
  actor: string
  action: string
  assessment_id: string | null
  target_ref: string
  detail_json: string
  prev_hash: string
  event_hash: string
}

export interface AuditVerification {
  valid: boolean
  checked: number
  message: string
  first_invalid_id: string | null
}

export interface DashboardCounts {
  total_assessments: number
  active_assessments: number
  archived_assessments: number
  total_findings: number
  findings_by_severity: Record<Severity, number>
  evidence_count: number
  findings_by_status: Record<FindingStatus, number>
}

export interface RecentActivity {
  id: string
  timestamp: string
  action: string
  target_ref: string
  assessment_id: string | null
}

export interface RecentEvidence {
  id: string
  summary: string
  kind: string
  origin: string
  assessment_id: string
  verification_status: string
  created_at: string
}

export interface AssessmentStatusCount {
  status: string
  count: number
}

export interface Dashboard {
  counts: DashboardCounts
  recent_activity: RecentActivity[]
  recent_evidence: RecentEvidence[]
  recent_findings: Finding[]
  assessment_status: AssessmentStatusCount[]
  stop_engaged: boolean
}

export interface SystemInfo {
  app: string
  version: string
  tagline: string
  host: string
  port: number
  data_dir: string
  database_url: string
  database_exists: boolean
  database_size: number
  evidence_blob_count: number
  evidence_total_size: number
  python_version: string
  platform: string
  loopback_binding: boolean
  max_import_bytes: number
  check_timeout_seconds: number
  max_concurrency: number
  stop_engaged: boolean
}

export interface SessionInfo {
  token: string
  app: string
  version: string
  loopback_binding: boolean
}

export interface DemoStatus {
  loaded: boolean
  assessment_id?: string
  name?: string
  evidence_count?: number
  finding_count?: number
}

export interface OrphanReport {
  count: number
  paths: string[]
}
