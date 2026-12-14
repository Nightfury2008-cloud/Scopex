import { useMemo, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import {
  useAddScopeRule,
  useArchiveAssessment,
  useAssessment,
  useCheckScope,
  useChecks,
  useDeleteScopeRule,
  useGenerateReport,
  useImports,
  useImportFile,
  useReports,
  useRuns,
  useScopeRules,
  useStartRun,
  useStopRun,
} from '../api/queries'
import { api } from '../api/client'
import type { CheckInfo, ScopeCheck, ScopeRule } from '../api/types'
import { PageHeader } from '../components/PageHeader'
import { EmptyState, ErrorNotice, LoadingBlock } from '../components/States'
import { SeverityChip, StatusChip } from '../components/Chip'
import { ConfirmDialog } from '../components/ConfirmDialog'
import { Field } from '../components/Field'
import { Icon } from '../components/Icon'
import { useUiStore } from '../store/ui'
import { formatBytes, formatDate, titleCase, truncateHash } from '../lib/format'
import { FindingsView } from './FindingsView'
import { EvidenceView } from './EvidenceView'

type Tab = 'overview' | 'scope' | 'runs' | 'findings' | 'evidence' | 'imports' | 'reports'

const tabs: Array<{ id: Tab; label: string }> = [
  { id: 'overview', label: 'Overview' },
  { id: 'scope', label: 'Scope' },
  { id: 'runs', label: 'Runs' },
  { id: 'findings', label: 'Findings' },
  { id: 'evidence', label: 'Evidence' },
  { id: 'imports', label: 'Imports' },
  { id: 'reports', label: 'Reports' },
]

export function AssessmentPage() {
  const { assessmentId } = useParams<{ assessmentId: string }>()
  const assessment = useAssessment(assessmentId)
  const [tab, setTab] = useState<Tab>('overview')

  if (assessment.isLoading) return <LoadingBlock label="Loading assessment" />
  if (assessment.error) {
    return <ErrorNotice message={assessment.error.message} title="Assessment unavailable" />
  }
  if (!assessment.data) return null
  const data = assessment.data

  return (
    <div className="stack">
      <PageHeader
        eyebrow={
          <span className="crumb">
            <Link to="/assessments">Assessments</Link> / {data.status}
          </span>
        }
        title={data.name}
        description={data.description || 'No description recorded.'}
        actions={
          <div className="inline-actions">
            {data.is_demo ? <span className="chip status-warning">DEMO DATA</span> : null}
            <StatusChip status={data.status} />
          </div>
        }
      />

      <nav className="tab-bar" aria-label="Assessment sections">
        {tabs.map((item) => (
          <button
            type="button"
            key={item.id}
            className={tab === item.id ? 'tab active' : 'tab'}
            aria-current={tab === item.id ? 'page' : undefined}
            onClick={() => setTab(item.id)}
          >
            {item.label}
          </button>
        ))}
      </nav>

      {tab === 'overview' ? <Overview assessmentId={data.id} /> : null}
      {tab === 'scope' ? <ScopePanel assessmentId={data.id} /> : null}
      {tab === 'runs' ? <RunsPanel assessmentId={data.id} /> : null}
      {tab === 'findings' ? <FindingsView assessmentId={data.id} /> : null}
      {tab === 'evidence' ? <EvidenceView assessmentId={data.id} /> : null}
      {tab === 'imports' ? <ImportsPanel assessmentId={data.id} /> : null}
      {tab === 'reports' ? <ReportsPanel assessmentId={data.id} /> : null}
    </div>
  )
}

function Overview({ assessmentId }: { assessmentId: string }) {
  const assessment = useAssessment(assessmentId)
  const archive = useArchiveAssessment()
  const pushToast = useUiStore((state) => state.pushToast)
  const [confirmArchive, setConfirmArchive] = useState(false)
  if (!assessment.data) return null
  const data = assessment.data
  const auth = data.authorization
  const totalFindings = Object.values(data.finding_counts).reduce((sum, value) => sum + value, 0)

  return (
    <div className="stack">
      <section className="panel-grid two">
        <div className="panel">
          <div className="panel-head">
            <h2>Authorization</h2>
            <span className="chip status-success">
              <Icon name="lock" size={12} /> Recorded
            </span>
          </div>
          {auth ? (
            <div className="auth-block">
              <p>
                Acknowledged by <strong>{auth.acknowledged_by}</strong> on{' '}
                {formatDate(auth.acknowledged_at)}.
              </p>
              <blockquote>{auth.authorization_note}</blockquote>
            </div>
          ) : (
            <ErrorNotice
              title="No authorization recorded"
              message="Operations that touch targets are blocked until authorization is acknowledged."
            />
          )}
          <div className="panel-actions">
            <Link className="button subtle" to={`/assessments/${assessmentId}`}>
              <Icon name="shield" /> Review scope
            </Link>
          </div>
        </div>

        <div className="panel">
          <div className="panel-head">
            <h2>Findings & evidence</h2>
          </div>
          <div className="metric-row">
            <div className="metric">
              <span className="metric-value">{totalFindings}</span>
              <span className="metric-label">findings</span>
            </div>
            <div className="metric">
              <span className="metric-value">{data.evidence_count}</span>
              <span className="metric-label">evidence</span>
            </div>
            <div className="metric">
              <span className="metric-value">{data.scope_rules.length}</span>
              <span className="metric-label">scope rules</span>
            </div>
          </div>
          <div className="status-strip">
            {(['critical', 'high', 'medium', 'low', 'info'] as const).map((severity) => (
              <span key={severity} className="status-pill">
                <SeverityChip severity={severity} />
                <span className="tabular">{data.finding_counts[severity] ?? 0}</span>
              </span>
            ))}
          </div>
        </div>
      </section>

      <section className="panel-grid two">
        <div className="panel">
          <div className="panel-head">
            <h2>Scope summary</h2>
          </div>
          {data.scope_rules.length === 0 ? (
            <p className="muted">
              No explicit rules. The backend allows loopback lab targets by default and refuses
              private/public targets unless configured.
            </p>
          ) : (
            <ul className="scope-summary">
              {data.scope_rules.map((rule) => (
                <li key={rule.id}>
                  <span className={`kind-tag ${rule.is_excluded ? 'excluded' : ''}`}>
                    {rule.kind}
                  </span>
                  <code className="inline-code">{rule.value}</code>
                  <span className="muted">{rule.is_excluded ? 'excluded' : 'included'}</span>
                </li>
              ))}
            </ul>
          )}
        </div>
        <div className="panel">
          <div className="panel-head">
            <h2>Assessment controls</h2>
          </div>
          <p className="muted">
            Archiving preserves all evidence and audit history. Delete is intentionally not exposed:
            provenance matters more than tidiness.
          </p>
          <div className="inline-actions">
            <button
              type="button"
              className="button danger-outline"
              onClick={() => setConfirmArchive(true)}
              disabled={data.status === 'archived'}
            >
              <Icon name="shield" /> Archive assessment
            </button>
          </div>
        </div>
      </section>

      <ConfirmDialog
        open={confirmArchive}
        title="Archive this assessment?"
        confirmLabel="Archive"
        danger
        busy={archive.isPending}
        onCancel={() => setConfirmArchive(false)}
        onConfirm={() =>
          archive.mutate(assessmentId, {
            onSuccess: () => {
              setConfirmArchive(false)
              pushToast('success', 'Assessment archived. Evidence and audit history retained.')
            },
            onError: (error) => pushToast('error', error.message),
          })
        }
      >
        <p>Archived assessments cannot start new runs. Existing findings and evidence remain.</p>
      </ConfirmDialog>
    </div>
  )
}

function ScopePanel({ assessmentId }: { assessmentId: string }) {
  const rules = useScopeRules(assessmentId)
  const add = useAddScopeRule(assessmentId)
  const remove = useDeleteScopeRule(assessmentId)
  const check = useCheckScope(assessmentId)
  const pushToast = useUiStore((state) => state.pushToast)
  const [form, setForm] = useState({ kind: 'host', value: '', is_excluded: false, note: '' })
  const [checkTarget, setCheckTarget] = useState('')
  const [toDelete, setToDelete] = useState<ScopeRule | null>(null)

  return (
    <div className="stack">
      <section className="panel">
        <div className="panel-head">
          <h2>Authoritative scope</h2>
          <span className="muted">Exclusions always win. Scope is enforced server-side.</span>
        </div>
        <form
          className="form-grid three"
          onSubmit={(event) => {
            event.preventDefault()
            add.mutate(form, {
              onSuccess: (rule) => {
                pushToast('success', `Scope rule added: ${rule.kind}:${rule.value}`)
                setForm({ ...form, value: '', note: '' })
              },
              onError: (error) => pushToast('error', error.message),
            })
          }}
        >
          <Field label="Rule kind">
            <select
              value={form.kind}
              onChange={(event) => setForm({ ...form, kind: event.target.value })}
            >
              <option value="host">Host</option>
              <option value="cidr">CIDR</option>
              <option value="url">URL</option>
            </select>
          </Field>
          <Field label="Value" hint="Examples: 127.0.0.1, 10.0.0.0/24, https://lab.local:8443">
            <input
              required
              value={form.value}
              onChange={(event) => setForm({ ...form, value: event.target.value })}
              placeholder="127.0.0.1"
            />
          </Field>
          <Field label="Note">
            <input
              value={form.note}
              onChange={(event) => setForm({ ...form, note: event.target.value })}
              placeholder="Optional rationale"
            />
          </Field>
          <label className="checkbox-field">
            <input
              type="checkbox"
              checked={form.is_excluded}
              onChange={(event) => setForm({ ...form, is_excluded: event.target.checked })}
            />
            <span>Exclusion rule</span>
          </label>
          <button type="submit" className="button primary" disabled={add.isPending}>
            <Icon name="plus" /> {add.isPending ? 'Adding…' : 'Add scope rule'}
          </button>
        </form>
      </section>

      <section className="panel-grid two">
        <div className="panel">
          <div className="panel-head">
            <h2>Rules</h2>
          </div>
          {rules.isLoading ? <LoadingBlock label="Loading scope" /> : null}
          {rules.error ? <ErrorNotice message={rules.error.message} /> : null}
          {rules.data && rules.data.length === 0 ? (
            <EmptyState icon="target" title="No explicit rules">
              Empty inclusion scope falls back to loopback-only lab targets by default. Add a rule
              to widen or narrow the scope deliberately.
            </EmptyState>
          ) : null}
          {rules.data && rules.data.length > 0 ? (
            <ul className="rule-list">
              {rules.data.map((rule) => (
                <li key={rule.id} className={rule.is_excluded ? 'excluded' : ''}>
                  <span className="kind-tag">{rule.kind}</span>
                  <code className="inline-code">{rule.value}</code>
                  <span className="muted">
                    {rule.note || (rule.is_excluded ? 'Excluded' : 'Included')}
                  </span>
                  <button
                    type="button"
                    className="icon-button"
                    onClick={() => setToDelete(rule)}
                    aria-label={`Delete scope rule ${rule.value}`}
                  >
                    <Icon name="trash" size={14} />
                  </button>
                </li>
              ))}
            </ul>
          ) : null}
        </div>

        <div className="panel">
          <div className="panel-head">
            <h2>Scope check</h2>
            <span className="muted">Ask the backend before running anything.</span>
          </div>
          <form
            className="inline-form"
            onSubmit={(event) => {
              event.preventDefault()
              check.mutate(checkTarget, {
                onSuccess: (result) =>
                  pushToast(
                    result.in_scope ? 'success' : 'error',
                    result.in_scope
                      ? `In scope: ${result.reason}`
                      : `Out of scope: ${result.reason}`,
                  ),
                onError: (error) => pushToast('error', error.message),
              })
            }}
          >
            <input
              value={checkTarget}
              onChange={(event) => setCheckTarget(event.target.value)}
              placeholder="http://127.0.0.1:8080 or 127.0.0.1"
              aria-label="Target to check"
              required
            />
            <button type="submit" className="button subtle" disabled={check.isPending}>
              {check.isPending ? 'Checking…' : 'Check scope'}
            </button>
          </form>
          {check.data ? <ScopeResult result={check.data} /> : null}
        </div>
      </section>

      <ConfirmDialog
        open={Boolean(toDelete)}
        title="Delete scope rule?"
        confirmLabel="Delete rule"
        danger
        busy={remove.isPending}
        onCancel={() => setToDelete(null)}
        onConfirm={() => {
          if (!toDelete) return
          remove.mutate(toDelete.id, {
            onSuccess: () => {
              pushToast('success', 'Scope rule deleted.')
              setToDelete(null)
            },
            onError: (error) => pushToast('error', error.message),
          })
        }}
      >
        <p>
          Removing{' '}
          <code className="inline-code">
            {toDelete?.kind}:{toDelete?.value}
          </code>{' '}
          may make previously in-scope targets unavailable. The change is audited.
        </p>
      </ConfirmDialog>
    </div>
  )
}

function ScopeResult({ result }: { result: ScopeCheck }) {
  return (
    <div className={`scope-result ${result.in_scope ? 'in' : 'out'}`}>
      <div>
        <strong>{result.in_scope ? 'In scope' : 'Out of scope'}</strong>
        <p>{result.reason}</p>
      </div>
      {result.resolved_ips.length > 0 ? (
        <div className="scope-ips">
          <span className="field-label">Resolved IPs</span>
          {result.resolved_ips.map((ip) => (
            <code className="inline-code" key={ip}>
              {ip}
            </code>
          ))}
        </div>
      ) : null}
      {result.matched_rule ? (
        <span className="muted">Matched rule: {result.matched_rule}</span>
      ) : null}
    </div>
  )
}

function RunsPanel({ assessmentId }: { assessmentId: string }) {
  const checks = useChecks()
  const runs = useRuns(assessmentId)
  const start = useStartRun(assessmentId)
  const stop = useStopRun()
  const navigate = useNavigate()
  const pushToast = useUiStore((state) => state.pushToast)
  const [selected, setSelected] = useState<string[]>([])
  const [targets, setTargets] = useState('')
  const [ports, setPorts] = useState('')
  const selectedChecks = useMemo(
    () => checks.data?.filter((check) => selected.includes(check.id)) ?? [],
    [checks.data, selected],
  )

  const grouped = useMemo(() => {
    const groups = new Map<string, CheckInfo[]>()
    for (const check of checks.data ?? []) {
      const list = groups.get(check.category) ?? []
      list.push(check)
      groups.set(check.category, list)
    }
    return [...groups.entries()]
  }, [checks.data])

  function toggle(id: string) {
    setSelected((current) =>
      current.includes(id) ? current.filter((item) => item !== id) : [...current, id],
    )
  }

  return (
    <div className="stack">
      <section className="panel">
        <div className="panel-head">
          <h2>Safe check run</h2>
          <span className="muted">Targets are validated against scope before any I/O.</span>
        </div>
        {checks.isLoading ? <LoadingBlock label="Loading checks" /> : null}
        {checks.error ? <ErrorNotice message={checks.error.message} /> : null}
        <div className="check-groups">
          {grouped.map(([category, items]) => (
            <fieldset key={category} className="check-group">
              <legend>{titleCase(category)}</legend>
              {items.map((check) => (
                <label key={check.id} className="check-option">
                  <input
                    type="checkbox"
                    checked={selected.includes(check.id)}
                    onChange={() => toggle(check.id)}
                  />
                  <span>
                    <strong>{check.name}</strong>
                    <small>{check.description}</small>
                    <span className="check-meta">
                      <code className="inline-code">{check.id}</code>
                      <span>{check.target_kinds.join(' / ')}</span>
                      {check.network_access ? (
                        <span className="chip status-warning">Network</span>
                      ) : null}
                    </span>
                  </span>
                </label>
              ))}
            </fieldset>
          ))}
        </div>
        <div className="form-grid two">
          <Field
            label="Targets"
            hint="One target per line. Only local checks may run without targets."
          >
            <textarea
              rows={4}
              value={targets}
              onChange={(event) => setTargets(event.target.value)}
              placeholder={'http://127.0.0.1:8080\n127.0.0.1'}
            />
          </Field>
          <Field label="TCP ports (optional)" hint="Comma-separated, capped by the backend.">
            <input
              value={ports}
              onChange={(event) => setPorts(event.target.value)}
              placeholder="80, 443, 8080"
            />
          </Field>
        </div>
        <div className="form-actions">
          <span className="muted">
            {selectedChecks.length} check(s) selected · {targets.split('\n').filter(Boolean).length}{' '}
            target line(s)
          </span>
          <button
            type="button"
            className="button primary"
            disabled={start.isPending || selected.length === 0}
            onClick={() => {
              const params: Record<string, unknown> = {}
              if (ports.trim()) {
                params.ports = ports
                  .split(',')
                  .map((value) => Number(value.trim()))
                  .filter((value) => Number.isFinite(value))
              }
              start.mutate(
                {
                  checks: selected,
                  targets: targets
                    .split('\n')
                    .map((value) => value.trim())
                    .filter(Boolean),
                  params,
                },
                {
                  onSuccess: (run) => {
                    pushToast('success', 'Run queued. Scope enforcement is active.')
                    navigate(`/assessments/${assessmentId}/runs/${run.id}`)
                  },
                  onError: (error) => pushToast('error', error.message),
                },
              )
            }}
          >
            <Icon name="play" /> {start.isPending ? 'Starting…' : 'Start run'}
          </button>
        </div>
      </section>

      <section className="panel">
        <div className="panel-head">
          <h2>Run history</h2>
          <button
            type="button"
            className="text-button"
            onClick={() => {
              void runs.refetch()
            }}
          >
            Refresh
          </button>
        </div>
        {runs.isLoading ? <LoadingBlock label="Loading runs" /> : null}
        {runs.error ? <ErrorNotice message={runs.error.message} /> : null}
        {runs.data && runs.data.length === 0 ? (
          <EmptyState icon="runs" title="No runs yet">
            Select checks and an in-scope target, then start a run.
          </EmptyState>
        ) : null}
        {runs.data && runs.data.length > 0 ? (
          <ul className="run-list">
            {runs.data.map((run) => (
              <li key={run.id}>
                <StatusChip status={run.status} />
                <div className="list-main">
                  <Link to={`/assessments/${assessmentId}/runs/${run.id}`}>
                    Run {run.id.slice(0, 10)}
                  </Link>
                  <span className="muted">
                    {formatDate(run.created_at)}
                    {run.error ? ` · ${run.error}` : ''}
                  </span>
                </div>
                {run.status === 'queued' || run.status === 'running' ? (
                  <button
                    type="button"
                    className="button danger-outline compact"
                    onClick={() =>
                      stop.mutate(run.id, {
                        onSuccess: () => pushToast('success', 'Run stop requested.'),
                        onError: (error) => pushToast('error', error.message),
                      })
                    }
                  >
                    <Icon name="stop" size={14} /> Stop
                  </button>
                ) : (
                  <Link className="text-link" to={`/assessments/${assessmentId}/runs/${run.id}`}>
                    Open monitor
                  </Link>
                )}
              </li>
            ))}
          </ul>
        ) : null}
      </section>
    </div>
  )
}

function ImportsPanel({ assessmentId }: { assessmentId: string }) {
  const imports = useImports(assessmentId)
  const upload = useImportFile(assessmentId)
  const pushToast = useUiStore((state) => state.pushToast)
  const [kind, setKind] = useState<'nmap' | 'sarif'>('nmap')
  const [file, setFile] = useState<File | null>(null)

  return (
    <div className="stack">
      <section className="panel">
        <div className="panel-head">
          <h2>Import third-party results</h2>
          <span className="muted">Untrusted input · size-capped · entity-safe parsing</span>
        </div>
        <p className="muted">
          Nmap XML and SARIF are stored as immutable evidence and normalized into observations.
          Targets outside scope are filtered and counted. Imported content is never executed.
        </p>
        <form
          className="inline-form"
          onSubmit={(event) => {
            event.preventDefault()
            if (!file) return
            upload.mutate(
              { kind, file },
              {
                onSuccess: (result) => {
                  pushToast(
                    'success',
                    `Imported ${result.created_findings} finding(s); ${result.scope_filtered} scope-filtered.`,
                  )
                  setFile(null)
                },
                onError: (error) => pushToast('error', error.message),
              },
            )
          }}
        >
          <label className="select-field">
            <span>Format</span>
            <select
              value={kind}
              onChange={(event) => setKind(event.target.value as 'nmap' | 'sarif')}
            >
              <option value="nmap">Nmap XML</option>
              <option value="sarif">SARIF</option>
            </select>
          </label>
          <input
            type="file"
            accept={kind === 'nmap' ? '.xml,text/xml,application/xml' : '.json,application/json'}
            onChange={(event) => setFile(event.target.files?.[0] ?? null)}
            aria-label="Import file"
          />
          <button type="submit" className="button primary" disabled={!file || upload.isPending}>
            <Icon name="download" /> {upload.isPending ? 'Importing…' : 'Import file'}
          </button>
        </form>
      </section>

      <section className="panel">
        <div className="panel-head">
          <h2>Import history</h2>
        </div>
        {imports.isLoading ? <LoadingBlock label="Loading imports" /> : null}
        {imports.error ? <ErrorNotice message={imports.error.message} /> : null}
        {imports.data && imports.data.length === 0 ? (
          <EmptyState icon="download" title="No imports yet">
            Import an operator-produced Nmap XML or SARIF file. The original is preserved as
            evidence.
          </EmptyState>
        ) : null}
        {imports.data && imports.data.length > 0 ? (
          <ul className="compact-list">
            {imports.data.map((record) => (
              <li key={record.id}>
                <span className="kind-tag">{record.import_kind}</span>
                <div className="list-main">
                  <strong>{record.filename}</strong>
                  <span className="muted">
                    {record.summary} · {formatDate(record.created_at)}
                  </span>
                </div>
                <div className="import-counts">
                  <span>{record.findings_created} new</span>
                  <span>{record.duplicates_skipped} dupes</span>
                  <span>{record.scope_filtered} filtered</span>
                </div>
              </li>
            ))}
          </ul>
        ) : null}
      </section>
    </div>
  )
}

function ReportsPanel({ assessmentId }: { assessmentId: string }) {
  const reports = useReports(assessmentId)
  const generate = useGenerateReport(assessmentId)
  const pushToast = useUiStore((state) => state.pushToast)

  return (
    <div className="stack">
      <section className="panel split">
        <div>
          <div className="panel-head">
            <h2>Report studio</h2>
          </div>
          <p className="muted">
            Generate a local PDF with cover, authorization and scope, methodology, severity-ordered
            findings, evidence hashes and limitations. The PDF is stored as evidence with its own
            SHA-256.
          </p>
        </div>
        <button
          type="button"
          className="button primary"
          disabled={generate.isPending}
          onClick={() =>
            generate.mutate(undefined, {
              onSuccess: () => pushToast('success', 'Report generated and hashed.'),
              onError: (error) => pushToast('error', error.message),
            })
          }
        >
          <Icon name="reports" /> {generate.isPending ? 'Generating…' : 'Generate PDF report'}
        </button>
      </section>

      <section className="panel">
        <div className="panel-head">
          <h2>Generated reports</h2>
        </div>
        {reports.isLoading ? <LoadingBlock label="Loading reports" /> : null}
        {reports.error ? <ErrorNotice message={reports.error.message} /> : null}
        {reports.data && reports.data.length === 0 ? (
          <EmptyState icon="reports" title="No reports generated">
            Generate a report after findings and evidence have been reviewed.
          </EmptyState>
        ) : null}
        {reports.data && reports.data.length > 0 ? (
          <ul className="compact-list">
            {reports.data.map((report) => (
              <li key={report.id}>
                <span className="kind-tag">pdf</span>
                <div className="list-main">
                  <strong>Report {report.id.slice(0, 10)}</strong>
                  <span className="muted">
                    {formatDate(report.generated_at)} · {formatBytes(report.size)} · SHA-256{' '}
                    {truncateHash(report.sha256)}
                  </span>
                </div>
                <button
                  type="button"
                  className="button subtle compact"
                  onClick={() => {
                    void api
                      .download(`/api/reports/${report.id}/download`, `scopex-${report.id}.pdf`)
                      .catch((error: Error) => pushToast('error', error.message))
                  }}
                >
                  <Icon name="download" /> Download
                </button>
              </li>
            ))}
          </ul>
        ) : null}
      </section>
    </div>
  )
}
