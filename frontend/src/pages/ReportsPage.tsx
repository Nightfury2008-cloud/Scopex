import { Link } from 'react-router-dom'
import { useAllReports, useAssessments } from '../api/queries'
import { EmptyState, ErrorNotice, LoadingBlock } from '../components/States'
import { PageHeader } from '../components/PageHeader'
import { Icon } from '../components/Icon'
import { formatBytes, formatDate, truncateHash } from '../lib/format'
import { api } from '../api/client'
import { useUiStore } from '../store/ui'
import { useMemo } from 'react'

export function ReportsPage() {
  const reports = useAllReports()
  const assessments = useAssessments()
  const pushToast = useUiStore((state) => state.pushToast)
  const names = useMemo(
    () => new Map((assessments.data ?? []).map((item) => [item.id, item.name])),
    [assessments.data],
  )

  return (
    <div className="stack">
      <PageHeader
        eyebrow="Deliverable"
        title="Reports"
        description="Reports are generated locally and stored as hashed PDF evidence. Demo data is labelled in the report."
      />
      <section className="panel">
        <div className="panel-head">
          <h2>Generated PDFs</h2>
        </div>
        {reports.isLoading ? <LoadingBlock label="Loading reports" /> : null}
        {reports.error ? <ErrorNotice message={reports.error.message} /> : null}
        {reports.data && reports.data.length === 0 ? (
          <EmptyState icon="reports" title="No reports yet">
            Open an assessment, review findings and generate a report from the Reports tab.
          </EmptyState>
        ) : null}
        {reports.data && reports.data.length > 0 ? (
          <ul className="compact-list">
            {reports.data.map((report) => (
              <li key={report.id}>
                <span className="kind-tag">pdf</span>
                <div className="list-main">
                  <Link to={`/assessments/${report.assessment_id}`}>
                    {names.get(report.assessment_id) ?? report.assessment_id}
                  </Link>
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
