import { useState } from 'react'
import {
  useOrphans,
  usePruneOrphans,
  useSystemInfo,
  useStopAll,
  useClearStop,
} from '../api/queries'
import { PageHeader } from '../components/PageHeader'
import { ErrorNotice, LoadingBlock, EmptyState } from '../components/States'
import { DetailList } from '../components/Field'
import { ConfirmDialog } from '../components/ConfirmDialog'
import { Icon } from '../components/Icon'
import { useUiStore } from '../store/ui'
import { formatBytes } from '../lib/format'

export function SystemPage() {
  const system = useSystemInfo()
  const orphans = useOrphans()
  const prune = usePruneOrphans()
  const stopAll = useStopAll()
  const clearStop = useClearStop()
  const pushToast = useUiStore((state) => state.pushToast)
  const [confirmPrune, setConfirmPrune] = useState(false)
  const [confirmStop, setConfirmStop] = useState(false)

  if (system.isLoading) return <LoadingBlock label="Loading system information" />
  if (system.error) return <ErrorNotice message={system.error.message} />
  if (!system.data) return null
  const info = system.data

  return (
    <div className="stack">
      <PageHeader
        eyebrow="Local runtime"
        title="System"
        description="Runtime configuration, storage location, safety limits and maintenance. No telemetry or external services."
      />

      <section className="panel-grid two">
        <div className="panel">
          <div className="panel-head">
            <h2>Runtime</h2>
            <span className={`chip ${info.loopback_binding ? 'status-success' : 'status-error'}`}>
              <Icon name={info.loopback_binding ? 'lock' : 'alert'} size={12} />
              {info.loopback_binding ? 'Loopback binding' : 'Non-loopback binding'}
            </span>
          </div>
          <DetailList
            items={[
              { label: 'Application', value: `${info.app} v${info.version}` },
              {
                label: 'Host / port',
                value: (
                  <code className="inline-code">
                    {info.host}:{info.port}
                  </code>
                ),
              },
              {
                label: 'Data directory',
                value: <code className="inline-code wrap">{info.data_dir}</code>,
              },
              {
                label: 'Database',
                value: <code className="inline-code wrap">{info.database_url}</code>,
              },
              {
                label: 'Database size',
                value: info.database_exists ? formatBytes(info.database_size) : 'not created',
              },
              { label: 'Python', value: info.python_version },
              { label: 'Platform', value: info.platform },
            ]}
          />
        </div>
        <div className="panel">
          <div className="panel-head">
            <h2>Safety limits</h2>
          </div>
          <DetailList
            items={[
              { label: 'Max import size', value: formatBytes(info.max_import_bytes) },
              { label: 'Check timeout', value: `${info.check_timeout_seconds}s` },
              { label: 'Max concurrency', value: String(info.max_concurrency) },
              { label: 'Evidence artifacts', value: String(info.evidence_blob_count) },
              { label: 'Evidence size', value: formatBytes(info.evidence_total_size) },
              { label: 'Global stop', value: info.stop_engaged ? 'Engaged' : 'Clear' },
            ]}
          />
          <div className="inline-actions">
            {info.stop_engaged ? (
              <button
                type="button"
                className="button subtle"
                disabled={clearStop.isPending}
                onClick={() =>
                  clearStop.mutate(undefined, {
                    onSuccess: () => pushToast('success', 'Global stop cleared.'),
                    onError: (error) => pushToast('error', error.message),
                  })
                }
              >
                <Icon name="check" /> Clear global stop
              </button>
            ) : (
              <button
                type="button"
                className="button danger-outline"
                onClick={() => setConfirmStop(true)}
              >
                <Icon name="stop" /> Engage global stop
              </button>
            )}
          </div>
        </div>
      </section>

      <section className="panel">
        <div className="panel-head">
          <h2>Orphaned evidence blobs</h2>
          <button
            type="button"
            className="button subtle compact"
            onClick={() => {
              void orphans.refetch()
            }}
          >
            <Icon name="refresh" /> Scan
          </button>
        </div>
        <p className="muted">
          Blobs not referenced by any evidence record can accumulate after interrupted operations.
          Pruning is audited and only removes files inside the evidence store.
        </p>
        {orphans.isLoading ? <LoadingBlock label="Scanning evidence store" /> : null}
        {orphans.error ? <ErrorNotice message={orphans.error.message} /> : null}
        {orphans.data ? (
          <>
            {orphans.data.count === 0 ? (
              <EmptyState icon="check" title="No orphaned blobs">
                Blob store references are consistent.
              </EmptyState>
            ) : (
              <>
                <p>
                  <strong>{orphans.data.count}</strong> orphaned blob(s) found.
                </p>
                <ul className="path-list">
                  {orphans.data.paths.map((path) => (
                    <li key={path}>
                      <code className="inline-code wrap">{path}</code>
                    </li>
                  ))}
                </ul>
                <button
                  type="button"
                  className="button danger-outline"
                  onClick={() => setConfirmPrune(true)}
                >
                  <Icon name="trash" /> Prune orphaned blobs
                </button>
              </>
            )}
          </>
        ) : null}
      </section>

      <ConfirmDialog
        open={confirmStop}
        title="Engage global stop?"
        confirmLabel="Engage stop"
        danger
        busy={stopAll.isPending}
        onCancel={() => setConfirmStop(false)}
        onConfirm={() =>
          stopAll.mutate(undefined, {
            onSuccess: (result) => {
              setConfirmStop(false)
              pushToast(
                'success',
                `Stop engaged. ${result.active_runs_cancelled} run(s) cancelled.`,
              )
            },
            onError: (error) => pushToast('error', error.message),
          })
        }
      >
        <p>All active runs will be cancelled cooperatively. New runs are blocked until cleared.</p>
      </ConfirmDialog>

      <ConfirmDialog
        open={confirmPrune}
        title="Prune orphaned blobs?"
        confirmLabel="Prune blobs"
        danger
        busy={prune.isPending}
        onCancel={() => setConfirmPrune(false)}
        onConfirm={() =>
          prune.mutate(undefined, {
            onSuccess: (result) => {
              setConfirmPrune(false)
              pushToast('success', `${result.removed} orphaned blob(s) removed.`)
            },
            onError: (error) => pushToast('error', error.message),
          })
        }
      >
        <p>
          Only files that are not referenced by evidence records and are inside the SCOPEX evidence
          directory will be deleted. This cannot be undone.
        </p>
      </ConfirmDialog>
    </div>
  )
}
