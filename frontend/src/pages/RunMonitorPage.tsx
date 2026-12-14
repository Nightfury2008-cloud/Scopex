import { Link, useParams } from 'react-router-dom'
import { useRun, useStopRun } from '../api/queries'
import { PageHeader } from '../components/PageHeader'
import { EmptyState, ErrorNotice, LoadingBlock } from '../components/States'
import { StatusChip } from '../components/Chip'
import { Icon } from '../components/Icon'
import { JsonBlock } from '../components/JsonBlock'
import { useUiStore } from '../store/ui'
import { formatDate, parseRunConfig, titleCase } from '../lib/format'

export function RunMonitorPage() {
  const { assessmentId, runId } = useParams<{ assessmentId: string; runId: string }>()
  const run = useRun(runId)
  const stop = useStopRun()
  const pushToast = useUiStore((state) => state.pushToast)

  if (run.isLoading) return <LoadingBlock label="Loading run monitor" />
  if (run.error) {
    return <ErrorNotice title="Run unavailable" message={run.error.message} />
  }
  if (!run.data) return null
  const data = run.data
  const config = parseRunConfig(data.config_json)
  const active = data.status === 'queued' || data.status === 'running'

  return (
    <div className="stack">
      <PageHeader
        eyebrow={
          <span className="crumb">
            <Link to={`/assessments/${assessmentId}`}>Assessment</Link> / Run monitor
          </span>
        }
        title={`Run ${data.id.slice(0, 10)}`}
        description={`Created ${formatDate(data.created_at)} · ${config.checks.length} check(s) · ${config.targets.length} target(s)`}
        actions={
          <div className="inline-actions">
            <StatusChip status={data.status} />
            {active ? (
              <button
                type="button"
                className="button danger-outline"
                disabled={stop.isPending}
                onClick={() =>
                  stop.mutate(data.id, {
                    onSuccess: () =>
                      pushToast('success', 'Stop requested. Cancellation is cooperative.'),
                    onError: (error) => pushToast('error', error.message),
                  })
                }
              >
                <Icon name="stop" /> Stop run
              </button>
            ) : null}
          </div>
        }
      />

      <section className="panel">
        <div className="panel-head">
          <h2>Progress</h2>
          <span className="muted">
            {data.progress.completed}/{data.progress.total || '—'} results · {data.progress.failed}{' '}
            failed · {data.progress.refused} refused
          </span>
        </div>
        <div
          className="progress-track"
          role="progressbar"
          aria-valuenow={data.progress.percent}
          aria-valuemin={0}
          aria-valuemax={100}
        >
          <span style={{ width: `${data.progress.percent}%` }} />
        </div>
        {data.error ? <ErrorNotice title="Run error" message={data.error} /> : null}
        <div className="run-config">
          <div>
            <span className="field-label">Checks</span>
            <div className="tag-row">
              {config.checks.map((check) => (
                <code className="inline-code" key={check}>
                  {check}
                </code>
              ))}
            </div>
          </div>
          <div>
            <span className="field-label">Targets</span>
            <div className="tag-row">
              {config.targets.length === 0 ? (
                <span className="muted">Local-only run</span>
              ) : (
                config.targets.map((target) => (
                  <code className="inline-code" key={target}>
                    {target}
                  </code>
                ))
              )}
            </div>
          </div>
        </div>
      </section>

      <section className="panel">
        <div className="panel-head">
          <h2>Check results</h2>
          <button
            type="button"
            className="text-button"
            onClick={() => {
              void run.refetch()
            }}
          >
            Refresh
          </button>
        </div>
        {data.results.length === 0 ? (
          <EmptyState icon="runs" title={active ? 'Run in progress' : 'No results recorded'}>
            {active
              ? 'Results appear as checks complete. Scope refusals are recorded immediately.'
              : 'This run produced no check results.'}
          </EmptyState>
        ) : (
          <ul className="result-list">
            {data.results.map((result) => (
              <li key={result.id}>
                <StatusChip status={result.status} />
                <div className="list-main">
                  <strong>{result.check_name || result.check_id}</strong>
                  <span className="muted">
                    {result.target || 'local'} · {result.duration_ms} ms · {result.summary}
                  </span>
                  {result.error ? <span className="result-error">{result.error}</span> : null}
                </div>
                {result.evidence_id ? (
                  <Link className="text-link" to={`/evidence?selected=${result.evidence_id}`}>
                    Evidence
                  </Link>
                ) : (
                  <span className="muted">{titleCase(result.status)}</span>
                )}
              </li>
            ))}
          </ul>
        )}
      </section>

      <section className="panel">
        <JsonBlock value={data.config_json} label="run configuration" />
      </section>
    </div>
  )
}
