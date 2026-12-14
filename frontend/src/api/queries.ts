import {
  useMutation,
  useQuery,
  useQueryClient,
  type UseMutationResult,
} from '@tanstack/react-query'
import { api } from './client'
import type {
  Assessment,
  AssessmentDetail,
  AuditEvent,
  AuditVerification,
  CheckInfo,
  DemoStatus,
  Dashboard,
  Evidence,
  EvidenceDetail,
  Finding,
  FindingStatus,
  ImportRecord,
  ImportResult,
  OrphanReport,
  Report,
  Run,
  RunDetail,
  ScopeCheck,
  ScopeRule,
  SessionInfo,
  Severity,
  SystemInfo,
  VerificationResult,
} from './types'

export const qk = {
  session: ['session'] as const,
  dashboard: ['dashboard'] as const,
  assessments: ['assessments'] as const,
  assessment: (id: string) => ['assessment', id] as const,
  scope: (id: string) => ['scope', id] as const,
  checks: ['checks'] as const,
  runs: (id: string) => ['runs', id] as const,
  allRuns: ['runs', 'all'] as const,
  run: (id: string) => ['run', id] as const,
  findings: (params: FindingQuery = {}) => ['findings', params] as const,
  findingsAll: ['findings'] as const,
  evidence: (params: EvidenceQuery = {}) => ['evidence', params] as const,
  evidenceAll: ['evidence'] as const,
  evidenceItem: (id: string) => ['evidence', 'item', id] as const,
  reports: (id: string) => ['reports', id] as const,
  allReports: ['reports', 'all'] as const,
  imports: (id: string) => ['imports', id] as const,
  audit: (params: AuditQuery = {}) => ['audit', params] as const,
  auditAll: ['audit'] as const,
  auditVerify: ['audit', 'verify'] as const,
  system: ['system'] as const,
  demo: ['demo'] as const,
  orphans: ['orphans'] as const,
}

export interface FindingQuery {
  assessment_id?: string
  severity?: Severity | ''
  status?: FindingStatus | ''
  search?: string
  include_demo?: boolean
}

export interface EvidenceQuery {
  assessment_id?: string
  kind?: string
  origin?: string
  verification_status?: string
  search?: string
}

export interface AuditQuery {
  assessment_id?: string
  action?: string
}

function queryString(values: object): string {
  const params = new URLSearchParams()
  for (const [key, value] of Object.entries(values)) {
    if (value === undefined || value === null || value === '' || value === false) continue
    params.set(key, String(value))
  }
  const text = params.toString()
  return text ? `?${text}` : ''
}

export function useSession() {
  return useQuery({
    queryKey: qk.session,
    queryFn: () => api.get<SessionInfo>('/api/session'),
    staleTime: Infinity,
    retry: 1,
  })
}

export function useDashboard() {
  return useQuery({
    queryKey: qk.dashboard,
    queryFn: () => api.get<Dashboard>('/api/dashboard'),
    refetchInterval: 10_000,
  })
}

export function useAssessments() {
  return useQuery({
    queryKey: qk.assessments,
    queryFn: () => api.get<Assessment[]>('/api/assessments'),
  })
}

export function useAssessment(id: string | undefined) {
  return useQuery({
    queryKey: qk.assessment(id ?? ''),
    queryFn: () => api.get<AssessmentDetail>(`/api/assessments/${id}`),
    enabled: Boolean(id),
    refetchInterval: 15_000,
  })
}

export function useScopeRules(id: string | undefined) {
  return useQuery({
    queryKey: qk.scope(id ?? ''),
    queryFn: () => api.get<ScopeRule[]>(`/api/assessments/${id}/scope`),
    enabled: Boolean(id),
  })
}

export function useChecks() {
  return useQuery({
    queryKey: qk.checks,
    queryFn: () => api.get<CheckInfo[]>('/api/checks'),
    staleTime: Infinity,
  })
}

export function useRuns(assessmentId: string | undefined) {
  return useQuery({
    queryKey: qk.runs(assessmentId ?? ''),
    queryFn: () => api.get<Run[]>(`/api/assessments/${assessmentId}/runs`),
    enabled: Boolean(assessmentId),
    refetchInterval: (query) => {
      const data = query.state.data as Run[] | undefined
      return data?.some((run) => run.status === 'queued' || run.status === 'running')
        ? 2_000
        : false
    },
  })
}

export function useAllRuns() {
  return useQuery({
    queryKey: qk.allRuns,
    queryFn: () => api.get<Run[]>('/api/runs'),
    refetchInterval: (query) => {
      const data = query.state.data as Run[] | undefined
      return data?.some((run) => run.status === 'queued' || run.status === 'running')
        ? 2_000
        : false
    },
  })
}

export function useRun(runId: string | undefined) {
  return useQuery({
    queryKey: qk.run(runId ?? ''),
    queryFn: () => api.get<RunDetail>(`/api/runs/${runId}`),
    enabled: Boolean(runId),
    refetchInterval: (query) => {
      const data = query.state.data as RunDetail | undefined
      return data?.status === 'queued' || data?.status === 'running' ? 1_500 : false
    },
  })
}

export function useFindings(params: FindingQuery = {}) {
  return useQuery({
    queryKey: qk.findings(params),
    queryFn: () => api.get<Finding[]>(`/api/findings${queryString(params)}`),
  })
}

export function useEvidence(params: EvidenceQuery = {}) {
  return useQuery({
    queryKey: qk.evidence(params),
    queryFn: () => api.get<Evidence[]>(`/api/evidence${queryString(params)}`),
  })
}

export function useEvidenceItem(id: string | null) {
  return useQuery({
    queryKey: qk.evidenceItem(id ?? ''),
    queryFn: () => api.get<EvidenceDetail>(`/api/evidence/${id}`),
    enabled: Boolean(id),
  })
}

export function useReports(assessmentId: string | undefined) {
  return useQuery({
    queryKey: qk.reports(assessmentId ?? ''),
    queryFn: () => api.get<Report[]>(`/api/assessments/${assessmentId}/reports`),
    enabled: Boolean(assessmentId),
  })
}

export function useAllReports() {
  return useQuery({
    queryKey: qk.allReports,
    queryFn: () => api.get<Report[]>('/api/reports'),
  })
}

export function useImports(assessmentId: string | undefined) {
  return useQuery({
    queryKey: qk.imports(assessmentId ?? ''),
    queryFn: () => api.get<ImportRecord[]>(`/api/assessments/${assessmentId}/imports`),
    enabled: Boolean(assessmentId),
  })
}

export function useAudit(params: AuditQuery = {}) {
  return useQuery({
    queryKey: qk.audit(params),
    queryFn: () => api.get<AuditEvent[]>(`/api/audit${queryString({ ...params, limit: 300 })}`),
  })
}

export function useAuditVerification(enabled = true) {
  return useQuery({
    queryKey: qk.auditVerify,
    queryFn: () => api.get<AuditVerification>('/api/audit/verify'),
    enabled,
  })
}

export function useSystemInfo() {
  return useQuery({
    queryKey: qk.system,
    queryFn: () => api.get<SystemInfo>('/api/system/info'),
    refetchInterval: 15_000,
  })
}

export function useDemoStatus() {
  return useQuery({
    queryKey: qk.demo,
    queryFn: () => api.get<DemoStatus>('/api/demo/status'),
  })
}

export function useOrphans() {
  return useQuery({
    queryKey: qk.orphans,
    queryFn: () => api.get<OrphanReport>('/api/system/orphans'),
  })
}

function useInvalidate(keys: ReadonlyArray<readonly unknown[]>) {
  const client = useQueryClient()
  return () => {
    for (const key of keys) {
      void client.invalidateQueries({ queryKey: key })
    }
  }
}

export function useCreateAssessment(): UseMutationResult<
  AssessmentDetail,
  Error,
  {
    name: string
    description: string
    client_note: string
    acknowledged_by: string
    authorization_note: string
  }
> {
  const invalidate = useInvalidate([qk.assessments, qk.dashboard])
  return useMutation({
    mutationFn: (payload) => api.post<AssessmentDetail>('/api/assessments', payload),
    onSuccess: invalidate,
  })
}

export function useUpdateAssessment() {
  const invalidate = useInvalidate([qk.assessments, qk.dashboard])
  const client = useQueryClient()
  return useMutation({
    mutationFn: ({ id, payload }: { id: string; payload: Record<string, unknown> }) =>
      api.patch<AssessmentDetail>(`/api/assessments/${id}`, payload),
    onSuccess: (_data, variables) => {
      invalidate()
      void client.invalidateQueries({ queryKey: qk.assessment(variables.id) })
    },
  })
}

export function useArchiveAssessment() {
  const client = useQueryClient()
  return useMutation({
    mutationFn: (id: string) => api.post<AssessmentDetail>(`/api/assessments/${id}/archive`),
    onSuccess: (_data, id) => {
      void client.invalidateQueries({ queryKey: qk.assessment(id) })
      void client.invalidateQueries({ queryKey: qk.assessments })
      void client.invalidateQueries({ queryKey: qk.dashboard })
    },
  })
}

export function useAddScopeRule(assessmentId: string) {
  const client = useQueryClient()
  return useMutation({
    mutationFn: (payload: { kind: string; value: string; is_excluded: boolean; note: string }) =>
      api.post<ScopeRule>(`/api/assessments/${assessmentId}/scope`, payload),
    onSuccess: () => {
      void client.invalidateQueries({ queryKey: qk.scope(assessmentId) })
      void client.invalidateQueries({ queryKey: qk.assessment(assessmentId) })
      void client.invalidateQueries({ queryKey: qk.auditAll })
    },
  })
}

export function useDeleteScopeRule(assessmentId: string) {
  const client = useQueryClient()
  return useMutation({
    mutationFn: (ruleId: string) =>
      api.delete<void>(`/api/assessments/${assessmentId}/scope/${ruleId}`),
    onSuccess: () => {
      void client.invalidateQueries({ queryKey: qk.scope(assessmentId) })
      void client.invalidateQueries({ queryKey: qk.assessment(assessmentId) })
    },
  })
}

export function useCheckScope(assessmentId: string) {
  return useMutation({
    mutationFn: (target: string) =>
      api.post<ScopeCheck>(`/api/assessments/${assessmentId}/scope/check`, { target }),
  })
}

export function useStartRun(assessmentId: string) {
  const client = useQueryClient()
  return useMutation({
    mutationFn: (payload: {
      checks: string[]
      targets: string[]
      params: Record<string, unknown>
    }) => api.post<Run>(`/api/assessments/${assessmentId}/runs`, payload),
    onSuccess: () => {
      void client.invalidateQueries({ queryKey: qk.runs(assessmentId) })
      void client.invalidateQueries({ queryKey: qk.allRuns })
      void client.invalidateQueries({ queryKey: qk.dashboard })
    },
  })
}

export function useStopRun() {
  const client = useQueryClient()
  return useMutation({
    mutationFn: (runId: string) => api.post<Run>(`/api/runs/${runId}/stop`),
    onSuccess: (run) => {
      void client.invalidateQueries({ queryKey: qk.run(run.id) })
      void client.invalidateQueries({ queryKey: qk.runs(run.assessment_id) })
      void client.invalidateQueries({ queryKey: qk.allRuns })
    },
  })
}

export function useUpdateFinding() {
  const client = useQueryClient()
  return useMutation({
    mutationFn: ({ id, payload }: { id: string; payload: Record<string, unknown> }) =>
      api.patch<Finding>(`/api/findings/${id}`, payload),
    onSuccess: () => {
      void client.invalidateQueries({ queryKey: qk.findingsAll })
      void client.invalidateQueries({ queryKey: qk.dashboard })
    },
  })
}

export function useDeleteFinding() {
  const client = useQueryClient()
  return useMutation({
    mutationFn: (id: string) => api.delete<void>(`/api/findings/${id}`),
    onSuccess: () => {
      void client.invalidateQueries({ queryKey: qk.findingsAll })
      void client.invalidateQueries({ queryKey: qk.dashboard })
    },
  })
}

export function useVerifyEvidence() {
  const client = useQueryClient()
  return useMutation({
    mutationFn: (evidenceId: string) =>
      api.post<VerificationResult>(`/api/evidence/${evidenceId}/verify`),
    onSuccess: (result) => {
      void client.invalidateQueries({ queryKey: qk.evidenceAll })
      void client.invalidateQueries({ queryKey: qk.evidenceItem(result.evidence_id) })
      void client.invalidateQueries({ queryKey: qk.auditAll })
    },
  })
}

export function useGenerateReport(assessmentId: string) {
  const client = useQueryClient()
  return useMutation({
    mutationFn: () => api.post<Report>(`/api/assessments/${assessmentId}/reports`),
    onSuccess: () => {
      void client.invalidateQueries({ queryKey: qk.reports(assessmentId) })
      void client.invalidateQueries({ queryKey: qk.allReports })
      void client.invalidateQueries({ queryKey: qk.assessment(assessmentId) })
      void client.invalidateQueries({ queryKey: qk.evidenceAll })
    },
  })
}

export function useImportFile(assessmentId: string) {
  const client = useQueryClient()
  return useMutation({
    mutationFn: ({ kind, file }: { kind: 'nmap' | 'sarif'; file: File }) =>
      api.upload<ImportResult>(`/api/assessments/${assessmentId}/imports/${kind}`, file),
    onSuccess: () => {
      void client.invalidateQueries({ queryKey: qk.imports(assessmentId) })
      void client.invalidateQueries({ queryKey: qk.findingsAll })
      void client.invalidateQueries({ queryKey: qk.evidenceAll })
      void client.invalidateQueries({ queryKey: qk.assessment(assessmentId) })
      void client.invalidateQueries({ queryKey: qk.dashboard })
    },
  })
}

export function useLoadDemo() {
  const client = useQueryClient()
  return useMutation({
    mutationFn: () => api.post<Record<string, unknown>>('/api/demo/load'),
    onSuccess: () => {
      void client.invalidateQueries()
    },
  })
}

export function useRemoveDemo() {
  const client = useQueryClient()
  return useMutation({
    mutationFn: () => api.delete<Record<string, unknown>>('/api/demo/remove'),
    onSuccess: () => {
      void client.invalidateQueries()
    },
  })
}

export function useStopAll() {
  const client = useQueryClient()
  return useMutation({
    mutationFn: () => api.post<{ engaged: boolean; active_runs_cancelled: number }>('/api/stop'),
    onSuccess: () => {
      void client.invalidateQueries({ queryKey: qk.system })
      void client.invalidateQueries({ queryKey: qk.dashboard })
      void client.invalidateQueries({ queryKey: qk.allRuns })
      void client.invalidateQueries({ queryKey: qk.auditAll })
    },
  })
}

export function useClearStop() {
  const client = useQueryClient()
  return useMutation({
    mutationFn: () => api.post<{ engaged: boolean }>('/api/stop/clear'),
    onSuccess: () => {
      void client.invalidateQueries({ queryKey: qk.system })
      void client.invalidateQueries({ queryKey: qk.dashboard })
    },
  })
}

export function usePruneOrphans() {
  const client = useQueryClient()
  return useMutation({
    mutationFn: () => api.post<{ removed: number }>('/api/system/orphans/prune'),
    onSuccess: () => {
      void client.invalidateQueries({ queryKey: qk.orphans })
      void client.invalidateQueries({ queryKey: qk.system })
    },
  })
}
