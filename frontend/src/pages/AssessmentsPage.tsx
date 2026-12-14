import { useMemo, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import type { ColumnDef } from '@tanstack/react-table'
import { useAssessments, useCreateAssessment } from '../api/queries'
import type { Assessment } from '../api/types'
import { DataTable } from '../components/DataTable'
import { PageHeader } from '../components/PageHeader'
import { EmptyState, ErrorNotice, LoadingBlock } from '../components/States'
import { StatusChip } from '../components/Chip'
import { Field } from '../components/Field'
import { Icon } from '../components/Icon'
import { useUiStore } from '../store/ui'
import { formatDate } from '../lib/format'

export function AssessmentsPage() {
  const assessments = useAssessments()
  const create = useCreateAssessment()
  const pushToast = useUiStore((state) => state.pushToast)
  const navigate = useNavigate()
  const [showForm, setShowForm] = useState(false)
  const [search, setSearch] = useState('')
  const [form, setForm] = useState({
    name: '',
    description: '',
    client_note: '',
    acknowledged_by: '',
    authorization_note: '',
  })

  const filtered = useMemo(() => {
    const list = assessments.data ?? []
    const query = search.trim().toLowerCase()
    if (!query) return list
    return list.filter((item) =>
      [item.name, item.description, item.client_note].some((value) =>
        value.toLowerCase().includes(query),
      ),
    )
  }, [assessments.data, search])

  const columns = useMemo<ColumnDef<Assessment, unknown>[]>(
    () => [
      {
        accessorKey: 'name',
        header: 'Assessment',
        cell: (info) => (
          <div className="cell-main">
            <Link to={`/assessments/${info.row.original.id}`}>{info.getValue() as string}</Link>
            <span className="muted">{info.row.original.description || 'No description'}</span>
          </div>
        ),
      },
      {
        accessorKey: 'status',
        header: 'Status',
        size: 130,
        cell: (info) => <StatusChip status={info.getValue() as string} />,
      },
      {
        accessorKey: 'client_note',
        header: 'Client / target note',
        cell: (info) => <span className="muted">{(info.getValue() as string) || '—'}</span>,
      },
      {
        accessorKey: 'created_at',
        header: 'Created',
        size: 170,
        cell: (info) => <span className="tabular">{formatDate(info.getValue() as string)}</span>,
      },
      {
        id: 'demo',
        header: 'Data',
        size: 90,
        cell: (info) =>
          info.row.original.is_demo ? (
            <span className="chip status-warning">DEMO</span>
          ) : (
            <span className="muted">Real</span>
          ),
      },
    ],
    [],
  )

  return (
    <div className="stack">
      <PageHeader
        eyebrow="Workspace"
        title="Assessments"
        description="Each assessment records authorization, scope and every artifact produced under it."
        actions={
          <button type="button" className="button primary" onClick={() => setShowForm((v) => !v)}>
            <Icon name={showForm ? 'close' : 'plus'} /> {showForm ? 'Cancel' : 'New assessment'}
          </button>
        }
      />

      {showForm ? (
        <form
          className="panel form-panel"
          onSubmit={(event) => {
            event.preventDefault()
            create.mutate(form, {
              onSuccess: (assessment) => {
                pushToast('success', 'Assessment created with authorization recorded.')
                setShowForm(false)
                navigate(`/assessments/${assessment.id}`)
              },
              onError: (error) => pushToast('error', error.message),
            })
          }}
        >
          <div className="panel-head">
            <h2>New authorized assessment</h2>
            <span className="muted">Authorization acknowledgement is mandatory.</span>
          </div>
          <div className="form-grid">
            <Field label="Assessment name">
              <input
                required
                minLength={2}
                maxLength={200}
                value={form.name}
                onChange={(event) => setForm({ ...form, name: event.target.value })}
                placeholder="Internal lab — June baseline"
              />
            </Field>
            <Field label="Client / target note">
              <input
                value={form.client_note}
                onChange={(event) => setForm({ ...form, client_note: event.target.value })}
                placeholder="Who owns the targets?"
              />
            </Field>
            <Field label="Description" hint="Optional context for the report.">
              <textarea
                rows={2}
                value={form.description}
                onChange={(event) => setForm({ ...form, description: event.target.value })}
              />
            </Field>
            <Field label="Acknowledged by" hint="Name or role of the authorizing person.">
              <input
                required
                minLength={2}
                maxLength={200}
                value={form.acknowledged_by}
                onChange={(event) => setForm({ ...form, acknowledged_by: event.target.value })}
                placeholder="Jane Operator, owner"
              />
            </Field>
            <Field
              label="Authorization note"
              hint="Reference the written permission or lab ownership. Do not assess systems you do not control."
            >
              <textarea
                required
                minLength={3}
                maxLength={2000}
                rows={3}
                value={form.authorization_note}
                onChange={(event) => setForm({ ...form, authorization_note: event.target.value })}
                placeholder="I own this local lab and authorize non-invasive checks."
              />
            </Field>
          </div>
          <div className="form-actions">
            <button type="button" className="button subtle" onClick={() => setShowForm(false)}>
              Cancel
            </button>
            <button type="submit" className="button primary" disabled={create.isPending}>
              {create.isPending ? 'Creating…' : 'Create assessment'}
            </button>
          </div>
        </form>
      ) : null}

      <section className="panel">
        <div className="panel-head">
          <h2>All assessments</h2>
          <label className="search-field">
            <Icon name="search" size={15} />
            <input
              type="search"
              value={search}
              onChange={(event) => setSearch(event.target.value)}
              placeholder="Search assessments"
              aria-label="Search assessments"
            />
          </label>
        </div>
        {assessments.isLoading ? <LoadingBlock /> : null}
        {assessments.error ? (
          <ErrorNotice
            message={assessments.error.message}
            onRetry={() => {
              void assessments.refetch()
            }}
          />
        ) : null}
        {!assessments.isLoading && !assessments.error ? (
          <DataTable
            data={filtered}
            columns={columns}
            getRowId={(row) => row.id}
            initialSorting={[{ id: 'created_at', desc: true }]}
            empty={
              <EmptyState
                icon="shield"
                title={search ? 'No matching assessments' : 'No assessments yet'}
                action={
                  <button type="button" className="button subtle" onClick={() => setShowForm(true)}>
                    <Icon name="plus" /> Create the first assessment
                  </button>
                }
              >
                {search
                  ? 'Clear the search or create a new assessment.'
                  : 'Create an assessment, record authorization, then define the scope.'}
              </EmptyState>
            }
          />
        ) : null}
      </section>
    </div>
  )
}
