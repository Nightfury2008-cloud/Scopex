import type { ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { useDashboard, useLoadDemo, useRemoveDemo } from '../api/queries'
import { EmptyState, ErrorNotice, LoadingBlock } from '../components/States'
import { PageHeader } from '../components/PageHeader'
import { SeverityChip, StatusChip } from '../components/Chip'
import { Icon } from '../components/Icon'
import { useUiStore } from '../store/ui'
import { formatRelative, titleCase } from '../lib/format'
import { useState } from 'react'
import { ConfirmDialog } from '../components/ConfirmDialog'

const severities = ['critical', 'high', 'medium', 'low', 'info'] as const

export function DashboardPage() {
  const dashboard = useDashboard()
  const loadDemo = useLoadDemo()
  const removeDemo = useRemoveDemo()
  const pushToast = useUiStore((state) => state.pushToast)
  const [confirmRemove, setConfirmRemove] = useState(false)

  if (dashboard.isLoading) return <LoadingBlock label="Loading dashboard" />
  if (dashboard.error) {
    return (
      <ErrorNotice
        message={dashboard.error.message}
        onRetry={() => {
          void dashboard.refetch()
        }}
      />
    )
  }
  if (!dashboard.data) return null
  const { counts, recent_activity, recent_evidence, recent_findings, assessment_status } =
    dashboard.data

  return (
    <div className="stack">
      <PageHeader
        eyebrow="Workspace"
        title="Assessment overview"
        description="Local-first evidence provenance, verification and reporting. Scope and authorization are enforced by the backend."
        actions={
          <Link className="button primary" to="/assessments">
            <Icon name="plus" /> New assessment
          </Link>
        }
      />

      <section className="panel-grid two">
        <div className="panel">
          <div className="panel-head">
            <h2>Assessment posture</h2>
            <SpanLink to="/assessments">View assessments</SpanLink>
          </div>
          <div className="metric-row">
            <div className="metric">
              <span className="metric-value">{counts.total_assessments}</span>
              <span className="metric-label">assessments</span>
              <span className="metric-note">{counts.active_assessments} active</span>
            </div>
            <div className="metric">
              <span className="metric-value">{counts.total_findings}</span>
              <span className="metric-label">findings</span>
              <span className="metric-note">
                {counts.findings_by_severity.critical ?? 0} critical
              </span>
            </div>
            <div className="metric">
              <span className="metric-value">{counts.evidence_count}</span>
              <span className="metric-label">evidence artifacts</span>
              <span className="metric-note">hash-verifiable</span>
            </div>
          </div>
          <div className="severity-stack" aria-label="Findings by severity">
            {severities.map((severity) => {
              const value = counts.findings_by_severity[severity] ?? 0
              const total = Math.max(counts.total_findings, 1)
              return (
                <div className="severity-row" key={severity}>
                  <SeverityChip severity={severity} />
                  <div className="bar-track">
                    <span
                      className={`bar-fill severity-bg-${severity}`}
                      style={{ width: `${Math.max((value / total) * 100, value ? 3 : 0)}%` }}
                    />
                  </div>
                  <span className="tabular">{value}</span>
                </div>
              )
            })}
          </div>
          <div className="status-strip">
            {assessment_status.length === 0 ? (
              <span className="muted">No assessments yet.</span>
            ) : (
              assessment_status.map((item) => (
                <span key={item.status} className="status-pill">
                  <StatusChip status={item.status} />
                  <span className="tabular">{item.count}</span>
                </span>
              ))
            )}
          </div>
        </div>

        <div className="panel">
          <div className="panel-head">
            <h2>Latest findings</h2>
            <SpanLink to="/findings">Open findings</SpanLink>
          </div>
          {recent_findings.length === 0 ? (
            <EmptyState icon="findings" title="No findings yet">
              Run a check or import Nmap XML / SARIF to populate findings with evidence.
            </EmptyState>
          ) : (
            <ul className="compact-list">
              {recent_findings.map((finding) => (
                <li key={finding.id}>
                  <SeverityChip severity={finding.severity} />
                  <div className="list-main">
                    <Link to={`/findings?assessment=${finding.assessment_id}`}>
                      {finding.title}
                    </Link>
                    <span className="muted">
                      {finding.affected_target || 'no target'} ·{' '}
                      {formatRelative(finding.created_at)}
                    </span>
                  </div>
                  <StatusChip status={finding.status} />
                </li>
              ))}
            </ul>
          )}
        </div>
      </section>

      <section className="panel-grid two">
        <div className="panel">
          <div className="panel-head">
            <h2>Recent evidence</h2>
            <SpanLink to="/evidence">Evidence vault</SpanLink>
          </div>
          {recent_evidence.length === 0 ? (
            <EmptyState icon="evidence" title="No evidence captured">
              Evidence is written by checks, imports and report generation.
            </EmptyState>
          ) : (
            <ul className="compact-list">
              {recent_evidence.map((item) => (
                <li key={item.id}>
                  <span className="kind-tag">{item.kind}</span>
                  <div className="list-main">
                    <Link to={`/evidence?assessment=${item.assessment_id}&selected=${item.id}`}>
                      {item.summary || item.id}
                    </Link>
                    <span className="muted">
                      {titleCase(item.origin)} · {formatRelative(item.created_at)}
                    </span>
                  </div>
                  <StatusChip status={item.verification_status} />
                </li>
              ))}
            </ul>
          )}
        </div>

        <div className="panel">
          <div className="panel-head">
            <h2>Activity</h2>
            <SpanLink to="/audit">Full audit log</SpanLink>
          </div>
          {recent_activity.length === 0 ? (
            <EmptyState icon="audit" title="No activity yet">
              Sensitive actions such as scope changes, runs and imports are recorded here.
            </EmptyState>
          ) : (
            <ol className="timeline">
              {recent_activity.map((event) => (
                <li key={event.id}>
                  <span className="timeline-dot" aria-hidden="true" />
                  <div>
                    <strong>{titleCase(event.action)}</strong>
                    <span className="muted">
                      {event.target_ref || '—'} · {formatRelative(event.timestamp)}
                    </span>
                  </div>
                </li>
              ))}
            </ol>
          )}
        </div>
      </section>

      <section className="panel split">
        <div>
          <div className="panel-head">
            <h2>Sample workspace</h2>
          </div>
          <p className="muted">
            Load a clearly labelled fictional assessment to explore findings, evidence provenance
            and PDF reporting without touching any system. Demo data is excluded from real reporting
            by explicit labels.
          </p>
        </div>
        <div className="inline-actions">
          <button
            type="button"
            className="button subtle"
            disabled={loadDemo.isPending}
            onClick={() =>
              loadDemo.mutate(undefined, {
                onSuccess: () => pushToast('success', 'Demo assessment loaded.'),
                onError: (error) => pushToast('error', error.message),
              })
            }
          >
            <Icon name="play" /> {loadDemo.isPending ? 'Loading…' : 'Load demo data'}
          </button>
          <button
            type="button"
            className="button danger-outline"
            onClick={() => setConfirmRemove(true)}
            disabled={removeDemo.isPending}
          >
            <Icon name="trash" /> Remove demo
          </button>
        </div>
      </section>

      <section className="panel">
        <div className="panel-head">
          <h2>Storage</h2>
          <span className="muted">Evidence is content-addressed and local</span>
        </div>
        <div className="inline-stats">
          <span>
            <strong>{counts.evidence_count}</strong> artifacts
          </span>
          <span>Content-addressed blobs under the local data directory</span>
          <Link to="/system">Inspect system and maintenance</Link>
        </div>
      </section>

      <ConfirmDialog
        open={confirmRemove}
        title="Remove demo data?"
        confirmLabel="Remove demo"
        danger
        busy={removeDemo.isPending}
        onCancel={() => setConfirmRemove(false)}
        onConfirm={() => {
          removeDemo.mutate(undefined, {
            onSuccess: () => {
              setConfirmRemove(false)
              pushToast('success', 'Demo assessment removed. Audit events were preserved.')
            },
            onError: (error) => pushToast('error', error.message),
          })
        }}
      >
        <p>
          This removes the fictional demo assessment, its findings and evidence. Audit events are
          append-only and are preserved.
        </p>
      </ConfirmDialog>
    </div>
  )
}

function SpanLink({ to, children }: { to: string; children: ReactNode }) {
  return (
    <Link className="text-link" to={to}>
      {children}
    </Link>
  )
}
