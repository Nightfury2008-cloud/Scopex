import type { FindingStatus, Severity } from '../api/types'
import { titleCase } from '../lib/format'

export function SeverityChip({ severity }: { severity: Severity | string }) {
  return (
    <span className={`chip severity-${severity}`} title={`Severity: ${severity}`}>
      <span className="chip-dot" aria-hidden="true" />
      {String(severity).toUpperCase()}
    </span>
  )
}

const statusTone: Record<string, string> = {
  open: 'warning',
  in_review: 'info',
  resolved: 'success',
  accepted_risk: 'neutral',
  false_positive: 'neutral',
  queued: 'neutral',
  running: 'info',
  completed: 'success',
  failed: 'error',
  stopped: 'warning',
  draft: 'neutral',
  active: 'success',
  archived: 'neutral',
  unverified: 'neutral',
  verified: 'success',
  mismatch: 'error',
  ok: 'success',
  timeout: 'warning',
  refused: 'warning',
  error: 'error',
}

export function StatusChip({ status, label }: { status: FindingStatus | string; label?: string }) {
  const tone = statusTone[status] ?? 'neutral'
  return (
    <span className={`chip status-${tone}`} title={`Status: ${status}`}>
      <span className="chip-dot" aria-hidden="true" />
      {label ?? titleCase(status)}
    </span>
  )
}

export function OriginChip({ origin }: { origin: string }) {
  return <span className={`chip origin origin-${origin}`}>{titleCase(origin)}</span>
}
