import { useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import type { ColumnDef } from '@tanstack/react-table'
import { useEvidence, useEvidenceItem, useVerifyEvidence } from '../api/queries'
import { api } from '../api/client'
import type { Evidence } from '../api/types'
import { DataTable } from '../components/DataTable'
import { EmptyState, ErrorNotice, LoadingBlock } from '../components/States'
import { OriginChip, StatusChip } from '../components/Chip'
import { CopyButton } from '../components/CopyButton'
import { JsonBlock } from '../components/JsonBlock'
import { Icon } from '../components/Icon'
import { useUiStore } from '../store/ui'
import { formatBytes, formatDate, titleCase, truncateHash } from '../lib/format'

const kinds = ['', 'check', 'nmap', 'sarif', 'report', 'finding', 'manual']
const origins = ['', 'check', 'import', 'report', 'demo', 'manual']

export function EvidenceView({
  assessmentId,
  initialSelected,
}: {
  assessmentId?: string
  initialSelected?: string | null
}) {
  const [kind, setKind] = useState('')
  const [origin, setOrigin] = useState('')
  const [search, setSearch] = useState('')
  const [selectedId, setSelectedId] = useState<string | null>(initialSelected ?? null)
  const evidence = useEvidence({
    assessment_id: assessmentId,
    kind,
    origin,
    search: search.trim(),
  })
  const verify = useVerifyEvidence()
  const pushToast = useUiStore((state) => state.pushToast)
  const detail = useEvidenceItem(selectedId)

  const columns = useMemo<ColumnDef<Evidence, unknown>[]>(
    () => [
      {
        accessorKey: 'kind',
        header: 'Kind',
        size: 95,
        cell: (info) => <span className="kind-tag">{info.getValue() as string}</span>,
      },
      {
        accessorKey: 'summary',
        header: 'Evidence',
        cell: (info) => (
          <div className="cell-main">
            <strong>{(info.getValue() as string) || 'Untitled artifact'}</strong>
            <span className="muted">{info.row.original.source}</span>
          </div>
        ),
      },
      {
        accessorKey: 'target',
        header: 'Target',
        size: 175,
        cell: (info) => <code className="inline-code">{(info.getValue() as string) || '—'}</code>,
      },
      {
        accessorKey: 'sha256',
        header: 'SHA-256',
        size: 145,
        cell: (info) => (
          <span className="hash-cell">
            <code className="inline-code">{truncateHash(info.getValue() as string)}</code>
            <CopyButton value={info.getValue() as string} label="Copy evidence SHA-256" />
          </span>
        ),
      },
      {
        accessorKey: 'verification_status',
        header: 'Verified',
        size: 120,
        cell: (info) => <StatusChip status={info.getValue() as string} />,
      },
      {
        accessorKey: 'origin',
        header: 'Origin',
        size: 105,
        cell: (info) => <OriginChip origin={info.getValue() as string} />,
      },
      {
        accessorKey: 'created_at',
        header: 'Captured',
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
            placeholder="Search summary, source, target or hash"
            aria-label="Search evidence"
          />
        </label>
        <label className="select-field">
          <span>Kind</span>
          <select value={kind} onChange={(event) => setKind(event.target.value)}>
            {kinds.map((item) => (
              <option key={item || 'all'} value={item}>
                {item ? titleCase(item) : 'All kinds'}
              </option>
            ))}
          </select>
        </label>
        <label className="select-field">
          <span>Origin</span>
          <select value={origin} onChange={(event) => setOrigin(event.target.value)}>
            {origins.map((item) => (
              <option key={item || 'all'} value={item}>
                {item ? titleCase(item) : 'All origins'}
              </option>
            ))}
          </select>
        </label>
      </div>

      {evidence.isLoading ? <LoadingBlock label="Loading evidence" /> : null}
      {evidence.error ? (
        <ErrorNotice
          message={evidence.error.message}
          onRetry={() => {
            void evidence.refetch()
          }}
        />
      ) : null}
      {!evidence.isLoading && !evidence.error ? (
        <DataTable
          data={evidence.data ?? []}
          columns={columns}
          getRowId={(row) => row.id}
          initialSorting={[{ id: 'created_at', desc: true }]}
          onRowClick={(row) => setSelectedId(row.id === selectedId ? null : row.id)}
          rowClassName={(row) => `clickable ${row.id === selectedId ? 'selected' : ''}`}
          empty={
            <EmptyState icon="evidence" title="No evidence artifacts match">
              Evidence is created by checks, imports, report generation and manual capture. Run an
              in-scope check or import a file to begin.
            </EmptyState>
          }
        />
      ) : null}

      {selectedId ? (
        <section className="panel" aria-label="Evidence detail">
          <div className="panel-head">
            <h2>Evidence inspection</h2>
            <button
              type="button"
              className="icon-button"
              onClick={() => setSelectedId(null)}
              aria-label="Close evidence detail"
            >
              <Icon name="close" />
            </button>
          </div>
          {detail.isLoading ? <LoadingBlock label="Loading artifact" /> : null}
          {detail.error ? <ErrorNotice message={detail.error.message} /> : null}
          {detail.data ? (
            <>
              <div className="evidence-head">
                <div>
                  <span className="kind-tag">{detail.data.kind}</span>
                  <h3>{detail.data.summary || detail.data.id}</h3>
                  <p className="muted">
                    {detail.data.source} · {formatDate(detail.data.created_at)} ·{' '}
                    {formatBytes(detail.data.size)}
                  </p>
                </div>
                <div className="inline-actions">
                  <StatusChip status={detail.data.verification_status} />
                  <button
                    type="button"
                    className="button subtle compact"
                    disabled={verify.isPending}
                    onClick={() =>
                      verify.mutate(detail.data.id, {
                        onSuccess: (result) =>
                          pushToast(
                            result.verified ? 'success' : 'error',
                            result.verified
                              ? `Evidence verified. SHA-256 ${truncateHash(result.actual_sha256)}.`
                              : result.message,
                          ),
                        onError: (error) => pushToast('error', error.message),
                      })
                    }
                  >
                    <Icon name="check" /> {verify.isPending ? 'Verifying…' : 'Verify hash'}
                  </button>
                  <button
                    type="button"
                    className="button subtle compact"
                    onClick={() => {
                      void api
                        .download(
                          `/api/evidence/${detail.data.id}/download`,
                          `${detail.data.id}-${detail.data.kind}`,
                        )
                        .catch((error: Error) => pushToast('error', error.message))
                    }}
                  >
                    <Icon name="download" /> Download
                  </button>
                </div>
              </div>
              <div className="detail-grid">
                <div className="detail-body">
                  <div className="detail-item">
                    <span className="field-label">SHA-256</span>
                    <span className="hash-cell">
                      <code className="inline-code wrap">{detail.data.sha256}</code>
                      <CopyButton value={detail.data.sha256} label="Copy SHA-256" />
                    </span>
                  </div>
                  <div className="detail-item">
                    <span className="field-label">Target</span>
                    <span>
                      <code className="inline-code">{detail.data.target || '—'}</code>
                    </span>
                  </div>
                  <div className="detail-item">
                    <span className="field-label">Assessment</span>
                    <span>
                      <Link to={`/assessments/${detail.data.assessment_id}`}>
                        {detail.data.assessment_id}
                      </Link>
                    </span>
                  </div>
                  <div className="detail-item">
                    <span className="field-label">Content type</span>
                    <span>{detail.data.content_type}</span>
                  </div>
                  <JsonBlock value={detail.data.metadata_json} label="provenance metadata" />
                  {detail.data.raw_content ? (
                    <div className="detail-long">
                      <div className="json-head">
                        <h3>Captured content</h3>
                        <CopyButton value={detail.data.raw_content} label="Copy content" />
                      </div>
                      <pre className="code-block">{detail.data.raw_content}</pre>
                    </div>
                  ) : null}
                </div>
                <div className="detail-side">
                  {detail.data.related_finding_ids.length > 0 ? (
                    <div className="panel inset">
                      <h3>Linked findings</h3>
                      <ul className="link-list">
                        {detail.data.related_finding_ids.map((id) => (
                          <li key={id}>
                            <Link to={`/findings?assessment=${detail.data.assessment_id}`}>
                              {id}
                            </Link>
                          </li>
                        ))}
                      </ul>
                    </div>
                  ) : (
                    <div className="panel inset">
                      <h3>Provenance</h3>
                      <p className="muted">
                        This artifact is content-addressed. Verification recomputes SHA-256 from the
                        stored blob. Mismatches are surfaced, never hidden.
                      </p>
                    </div>
                  )}
                </div>
              </div>
            </>
          ) : null}
        </section>
      ) : null}
    </div>
  )
}
