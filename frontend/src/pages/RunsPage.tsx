import { Link } from 'react-router-dom'
import { useAllRuns, useAssessments } from '../api/queries'
import { DataTable } from '../components/DataTable'
import { PageHeader } from '../components/PageHeader'
import { EmptyState, ErrorNotice, LoadingBlock } from '../components/States'
import { StatusChip } from '../components/Chip'
import type { Run } from '../api/types'
import type { ColumnDef } from '@tanstack/react-table'
import { useMemo } from 'react'
import { formatDate, parseRunConfig } from '../lib/format'

export function RunsPage() {
  const runs = useAllRuns()
  const assessments = useAssessments()
  const names = useMemo(
    () => new Map((assessments.data ?? []).map((item) => [item.id, item.name])),
    [assessments.data],
  )
  const columns = useMemo<ColumnDef<Run, unknown>[]>(
    () => [
      {
        accessorKey: 'status',
        header: 'Status',
        size: 130,
        cell: (info) => <StatusChip status={info.getValue() as string} />,
      },
      {
        accessorKey: 'assessment_id',
        header: 'Assessment',
        cell: (info) => (
          <Link to={`/assessments/${info.getValue() as string}`}>
            {names.get(info.getValue() as string) ?? (info.getValue() as string)}
          </Link>
        ),
      },
      {
        id: 'checks',
        header: 'Checks / targets',
        cell: (info) => {
          const config = parseRunConfig(info.row.original.config_json)
          return (
            <span className="muted">
              {config.checks.length} check(s) · {config.targets.length} target(s)
            </span>
          )
        },
      },
      {
        accessorKey: 'created_at',
        header: 'Created',
        size: 170,
        cell: (info) => <span className="tabular">{formatDate(info.getValue() as string)}</span>,
      },
      {
        id: 'open',
        header: '',
        size: 120,
        cell: (info) => (
          <Link
            className="text-link"
            to={`/assessments/${info.row.original.assessment_id}/runs/${info.row.original.id}`}
          >
            Open monitor
          </Link>
        ),
      },
    ],
    [names],
  )

  return (
    <div className="stack">
      <PageHeader
        eyebrow="Execution"
        title="Runs"
        description="Every run snapshots its checks, targets and parameters. Stopped and failed runs remain auditable."
      />
      <section className="panel">
        {runs.isLoading ? <LoadingBlock label="Loading runs" /> : null}
        {runs.error ? <ErrorNotice message={runs.error.message} /> : null}
        {runs.data ? (
          <DataTable
            data={runs.data}
            columns={columns}
            getRowId={(row) => row.id}
            initialSorting={[{ id: 'created_at', desc: true }]}
            empty={
              <EmptyState icon="runs" title="No runs yet">
                Open an assessment and start a safe check run.
              </EmptyState>
            }
          />
        ) : null}
      </section>
    </div>
  )
}
