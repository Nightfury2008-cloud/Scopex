import { useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import { useAssessments, useAudit, useAuditVerification } from '../api/queries'
import { PageHeader } from '../components/PageHeader'
import { EmptyState, ErrorNotice, LoadingBlock } from '../components/States'
import { Icon } from '../components/Icon'
import { JsonBlock } from '../components/JsonBlock'
import { formatDate, titleCase } from '../lib/format'

const actionOptions = [
  '',
  'assessment.created',
  'authorization.acknowledged',
  'scope.modified',
  'run.created',
  'run.started',
  'run.completed',
  'run.stopped',
  'run.failed',
  'run.scope_refused',
  'import.completed',
  'import.rejected',
  'evidence.created',
  'evidence.verified',
  'report.generated',
  'report.downloaded',
  'global_stop.engaged',
  'global_stop.cleared',
]

export function AuditPage() {
  const [assessmentId, setAssessmentId] = useState('')
  const [action, setAction] = useState('')
  const audit = useAudit({ assessment_id: assessmentId, action })
  const verification = useAuditVerification()
  const assessments = useAssessments()
  const names = useMemo(
    () => new Map((assessments.data ?? []).map((item) => [item.id, item.name])),
    [assessments.data],
  )

  return (
    <div className="stack">
      <PageHeader
        eyebrow="Accountability"
        title="Audit log"
        description="Append-only events with a local SHA-256 hash chain. Verification recomputes the chain from genesis."
      />

      <section className={`panel verify-panel ${verification.data?.valid ? 'ok' : 'bad'}`}>
        <div className="panel-head">
          <h2>Chain integrity</h2>
          <button
            type="button"
            className="button subtle compact"
            onClick={() => {
              void verification.refetch()
            }}
            disabled={verification.isFetching}
          >
            <Icon name="refresh" /> {verification.isFetching ? 'Checking…' : 'Re-verify'}
          </button>
        </div>
        {verification.isLoading ? <LoadingBlock label="Verifying audit chain" /> : null}
        {verification.error ? <ErrorNotice message={verification.error.message} /> : null}
        {verification.data ? (
          <div className="verify-result">
            <span className={`verify-icon ${verification.data.valid ? 'ok' : 'bad'}`}>
              <Icon name={verification.data.valid ? 'check' : 'alert'} size={20} />
            </span>
            <div>
              <strong>
                {verification.data.valid ? 'Hash chain verified' : 'Hash chain broken'}
              </strong>
              <p>
                {verification.data.checked} event(s) checked. {verification.data.message}
              </p>
              {verification.data.first_invalid_id ? (
                <p className="muted">First invalid event: {verification.data.first_invalid_id}</p>
              ) : null}
            </div>
          </div>
        ) : null}
      </section>

      <section className="panel">
        <div className="panel-head">
          <h2>Events</h2>
          <div className="filter-bar inline">
            <label className="select-field">
              <span>Assessment</span>
              <select
                value={assessmentId}
                onChange={(event) => setAssessmentId(event.target.value)}
              >
                <option value="">All assessments</option>
                {(assessments.data ?? []).map((item) => (
                  <option key={item.id} value={item.id}>
                    {item.name}
                  </option>
                ))}
              </select>
            </label>
            <label className="select-field">
              <span>Action</span>
              <select value={action} onChange={(event) => setAction(event.target.value)}>
                {actionOptions.map((item) => (
                  <option key={item || 'all'} value={item}>
                    {item ? titleCase(item) : 'All actions'}
                  </option>
                ))}
              </select>
            </label>
          </div>
        </div>
        {audit.isLoading ? <LoadingBlock label="Loading audit events" /> : null}
        {audit.error ? <ErrorNotice message={audit.error.message} /> : null}
        {audit.data && audit.data.length === 0 ? (
          <EmptyState icon="audit" title="No audit events match">
            Sensitive operations such as scope changes, runs, imports and report generation are
            recorded here.
          </EmptyState>
        ) : null}
        {audit.data && audit.data.length > 0 ? (
          <ul className="audit-list">
            {audit.data.map((event) => (
              <li key={event.id}>
                <span className="timeline-dot" aria-hidden="true" />
                <div className="list-main">
                  <div className="audit-action">
                    <strong>{titleCase(event.action)}</strong>
                    <span className="muted">{formatDate(event.timestamp)}</span>
                  </div>
                  <span className="muted">
                    {event.assessment_id ? (
                      <Link to={`/assessments/${event.assessment_id}`}>
                        {names.get(event.assessment_id) ?? event.assessment_id}
                      </Link>
                    ) : (
                      'System'
                    )}{' '}
                    · {event.target_ref || '—'} · actor {event.actor}
                  </span>
                  <JsonBlock value={event.detail_json} label="event detail" />
                  <div className="audit-hash">
                    <code className="inline-code">prev {event.prev_hash || 'genesis'}</code>
                    <code className="inline-code">hash {event.event_hash}</code>
                  </div>
                </div>
              </li>
            ))}
          </ul>
        ) : null}
      </section>
    </div>
  )
}
