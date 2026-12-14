import { useMemo, useState, type ReactNode } from 'react'
import { Link } from 'react-router-dom'
import type { ColumnDef } from '@tanstack/react-table'
import { useDeleteFinding, useFindings, useUpdateFinding } from '../api/queries'
import type { Finding, FindingStatus, Severity } from '../api/types'
import { DataTable } from '../components/DataTable'
import { EmptyState, ErrorNotice, LoadingBlock } from '../components/States'
import { SeverityChip, StatusChip } from '../components/Chip'
import { Icon } from '../components/Icon'
import { ConfirmDialog } from '../components/ConfirmDialog'
import { useUiStore } from '../store/ui'
import { formatDate, titleCase } from '../lib/format'

const severities: Array<Severity | ''> = ['', 'critical', 'high', 'medium', 'low', 'info']
const statuses: Array<FindingStatus | ''> = [
  '',
  'open',
  'in_review',
  'resolved',
  'accepted_risk',
  'false_positive',
]

export function FindingsView({ assessmentId }: { assessmentId?: string }) {
  const [severity, setSeverity] = useState<Severity | ''>('')
  const [status, setStatus] = useState<FindingStatus | ''>('')
  const [search, setSearch] = useState('')
  const [selectedId, setSelectedId] = useState<string | null>(null)
  const findings = useFindings({
    assessment_id: assessmentId,
    severity,
    status,
    search: search.trim(),
    include_demo: true,
  })
  const update = useUpdateFinding()
  const remove = useDeleteFinding()
  const pushToast = useUiStore((state) => state.pushToast)
  const [confirmDelete, setConfirmDelete] = useState<Finding | null>(null)

  const selected = useMemo(
    () => findings.data?.find((finding) => finding.id === selectedId) ?? null,
    [findings.data, selectedId],
  )

  const columns = useMemo<ColumnDef<Finding, unknown>[]>(
    () => [
      {
        accessorKey: 'severity',
        header: 'Severity',
        size: 120,
        cell: (info) => <SeverityChip severity={info.getValue() as string} />,
      },
      {
        accessorKey: 'title',
        header: 'Finding',
        cell: (info) => (
          <div className="cell-main">
            <strong>{info.getValue() as string}</strong>
            <span className="muted">
              {info.row.original.category || 'Uncategorised'} ·{' '}
              {titleCase(info.row.original.confidence)}
            </span>
          </div>
        ),
      },
      {
        accessorKey: 'affected_target',
        header: 'Target',
        size: 190,
        cell: (info) => <code className="inline-code">{(info.getValue() as string) || '—'}</code>,
      },
      {
        accessorKey: 'status',
        header: 'Status',
        size: 130,
        cell: (info) => <StatusChip status={info.getValue() as string} />,
      },
      {
        id: 'evidence',
        header: 'Evidence',
        size: 95,
        cell: (info) => <span className="tabular">{info.row.original.evidence_ids.length}</span>,
      },
      {
        accessorKey: 'updated_at',
        header: 'Updated',
        size: 165,
        cell: (info) => (
          <span className="tabular muted">{formatDate(info.getValue() as string)}</span>
        ),
      },
    ],
    [],
  )

  return (
    <div className="stack">
      <div className="filter-bar">
        <label className="search-field grow">
          <Icon name="search" size={15} />
          <input
            type="search"
            value={search}
            onChange={(event) => setSearch(event.target.value)}
            placeholder="Search title, description or target"
            aria-label="Search findings"
          />
        </label>
        <label className="select-field">
          <span>Severity</span>
          <select
            value={severity}
            onChange={(event) => setSeverity(event.target.value as Severity | '')}
          >
            {severities.map((item) => (
              <option key={item || 'all'} value={item}>
                {item ? item[0].toUpperCase() + item.slice(1) : 'All severities'}
              </option>
            ))}
          </select>
        </label>
        <label className="select-field">
          <span>Status</span>
          <select
            value={status}
            onChange={(event) => setStatus(event.target.value as FindingStatus | '')}
          >
            {statuses.map((item) => (
              <option key={item || 'all'} value={item}>
                {item ? titleCase(item) : 'All statuses'}
              </option>
            ))}
          </select>
        </label>
        <button
          type="button"
          className="button subtle compact"
          onClick={() => {
            setSearch('')
            setSeverity('')
            setStatus('')
          }}
        >
          Clear filters
        </button>
      </div>

      {findings.isLoading ? <LoadingBlock label="Loading findings" /> : null}
      {findings.error ? (
        <ErrorNotice
          message={findings.error.message}
          onRetry={() => {
            void findings.refetch()
          }}
        />
      ) : null}
      {!findings.isLoading && !findings.error ? (
        <DataTable
          data={findings.data ?? []}
          columns={columns}
          getRowId={(row) => row.id}
          initialSorting={[{ id: 'severity', desc: false }]}
          onRowClick={(row) => setSelectedId(row.id === selectedId ? null : row.id)}
          rowClassName={(row) => `clickable ${row.id === selectedId ? 'selected' : ''}`}
          empty={
            <EmptyState icon="findings" title="No findings match">
              Findings are produced by checks, imports, or manual review. Adjust filters or run a
              safe check against an in-scope target.
            </EmptyState>
          }
        />
      ) : null}

      {selected ? (
        <FindingDetail
          finding={selected}
          onClose={() => setSelectedId(null)}
          onDelete={() => setConfirmDelete(selected)}
          onSave={(payload) =>
            update.mutate(
              { id: selected.id, payload },
              {
                onSuccess: () => pushToast('success', 'Finding updated.'),
                onError: (error) => pushToast('error', error.message),
              },
            )
          }
          saving={update.isPending}
        />
      ) : null}

      <ConfirmDialog
        open={Boolean(confirmDelete)}
        title="Delete finding?"
        confirmLabel="Delete finding"
        danger
        busy={remove.isPending}
        onCancel={() => setConfirmDelete(null)}
        onConfirm={() => {
          if (!confirmDelete) return
          remove.mutate(confirmDelete.id, {
            onSuccess: () => {
              pushToast('success', 'Finding deleted. The action is recorded in the audit log.')
              setSelectedId(null)
              setConfirmDelete(null)
            },
            onError: (error) => pushToast('error', error.message),
          })
        }}
      >
        <p>
          This permanently removes <strong>{confirmDelete?.title}</strong>. Evidence artifacts are
          not removed and remain verifiable in the vault.
        </p>
      </ConfirmDialog>
    </div>
  )
}

function FindingDetail({
  finding,
  onClose,
  onDelete,
  onSave,
  saving,
}: {
  finding: Finding
  onClose: () => void
  onDelete: () => void
  onSave: (payload: Record<string, unknown>) => void
  saving: boolean
}) {
  const [status, setStatus] = useState(finding.status)
  const [severity, setSeverity] = useState(finding.severity)
  const [notes, setNotes] = useState(finding.notes)

  return (
    <section className="panel finding-detail" aria-label="Finding detail">
      <div className="panel-head">
        <div className="detail-title">
          <SeverityChip severity={finding.severity} />
          <h2>{finding.title}</h2>
        </div>
        <button type="button" className="icon-button" onClick={onClose} aria-label="Close detail">
          <Icon name="close" />
        </button>
      </div>
      <div className="detail-grid">
        <div className="detail-body">
          <Detail
            label="Target"
            value={<code className="inline-code">{finding.affected_target || '—'}</code>}
          />
          <Detail label="Classification" value={titleCase(finding.classification)} />
          <Detail label="Confidence" value={titleCase(finding.confidence)} />
          <Detail label="Source" value={titleCase(finding.source)} />
          <Detail label="Created" value={formatDate(finding.created_at)} />
          <Detail
            label="Dedupe key"
            value={<code className="inline-code">{finding.dedupe_key}</code>}
          />
          <div className="detail-long">
            <h3>Observation</h3>
            <p className="pre-wrap">{finding.description || 'No description recorded.'}</p>
          </div>
          <div className="detail-long">
            <h3>Remediation</h3>
            <p className="pre-wrap">{finding.remediation || 'No remediation guidance recorded.'}</p>
          </div>
          <div className="detail-long">
            <h3>Evidence</h3>
            {finding.evidence_ids.length === 0 ? (
              <p className="muted">No evidence linked.</p>
            ) : (
              <ul className="link-list">
                {finding.evidence_ids.map((id) => (
                  <li key={id}>
                    <Link to={`/evidence?selected=${id}`}>
                      <Icon name="evidence" size={14} /> {id}
                    </Link>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </div>
        <div className="detail-side">
          <div className="panel inset">
            <h3>Review</h3>
            <label className="field">
              <span className="field-label">Status</span>
              <select
                value={status}
                onChange={(event) => setStatus(event.target.value as FindingStatus)}
              >
                {statuses
                  .filter((item): item is FindingStatus => Boolean(item))
                  .map((item) => (
                    <option key={item} value={item}>
                      {titleCase(item)}
                    </option>
                  ))}
              </select>
            </label>
            <label className="field">
              <span className="field-label">Severity</span>
              <select
                value={severity}
                onChange={(event) => setSeverity(event.target.value as Severity)}
              >
                {severities
                  .filter((item): item is Severity => Boolean(item))
                  .map((item) => (
                    <option key={item} value={item}>
                      {item[0].toUpperCase() + item.slice(1)}
                    </option>
                  ))}
              </select>
            </label>
            <label className="field">
              <span className="field-label">Reviewer notes</span>
              <textarea rows={5} value={notes} onChange={(event) => setNotes(event.target.value)} />
            </label>
            <div className="form-actions">
              <button type="button" className="button danger-outline compact" onClick={onDelete}>
                <Icon name="trash" size={14} /> Delete
              </button>
              <button
                type="button"
                className="button primary"
                disabled={saving}
                onClick={() => onSave({ status, severity, notes })}
              >
                {saving ? 'Saving…' : 'Save review'}
              </button>
            </div>
          </div>
        </div>
      </div>
    </section>
  )
}

function Detail({ label, value }: { label: string; value: ReactNode }) {
  return (
    <div className="detail-item">
      <span className="field-label">{label}</span>
      <span>{value}</span>
    </div>
  )
}
