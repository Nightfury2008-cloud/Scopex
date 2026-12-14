export function formatDate(value: string | null | undefined): string {
  if (!value) return '—'
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return value
  return new Intl.DateTimeFormat(undefined, {
    year: 'numeric',
    month: 'short',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
  }).format(date)
}

export function formatRelative(value: string | null | undefined): string {
  if (!value) return '—'
  const date = new Date(value).getTime()
  if (Number.isNaN(date)) return value
  const delta = Date.now() - date
  const minutes = Math.round(delta / 60_000)
  if (Math.abs(minutes) < 1) return 'just now'
  if (Math.abs(minutes) < 60) return `${minutes}m ago`
  const hours = Math.round(minutes / 60)
  if (Math.abs(hours) < 24) return `${hours}h ago`
  const days = Math.round(hours / 24)
  return `${days}d ago`
}

export function formatBytes(value: number): string {
  if (!Number.isFinite(value) || value <= 0) return '0 B'
  const units = ['B', 'KB', 'MB', 'GB']
  let size = value
  let unit = 0
  while (size >= 1024 && unit < units.length - 1) {
    size /= 1024
    unit += 1
  }
  return `${size.toFixed(unit === 0 ? 0 : 1)} ${units[unit]}`
}

export function truncateHash(value: string, length = 12): string {
  if (!value) return '—'
  return value.length <= length ? value : `${value.slice(0, length)}…`
}

export function titleCase(value: string): string {
  return value.replace(/[_.-]/g, ' ').replace(/\b\w/g, (letter) => letter.toUpperCase())
}

export function severityRank(value: string): number {
  return ['critical', 'high', 'medium', 'low', 'info'].indexOf(value)
}

export interface RunConfig {
  checks: string[]
  targets: string[]
  params: Record<string, unknown>
}

export function parseRunConfig(json: string): RunConfig {
  try {
    const parsed = JSON.parse(json) as Partial<RunConfig>
    return {
      checks: Array.isArray(parsed.checks) ? parsed.checks : [],
      targets: Array.isArray(parsed.targets) ? parsed.targets : [],
      params:
        parsed.params && typeof parsed.params === 'object'
          ? (parsed.params as Record<string, unknown>)
          : {},
    }
  } catch {
    return { checks: [], targets: [], params: {} }
  }
}

export function safeJsonText(value: string): string {
  try {
    return JSON.stringify(JSON.parse(value), null, 2)
  } catch {
    return value
  }
}
