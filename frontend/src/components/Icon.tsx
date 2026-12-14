export type IconName =
  | 'dashboard'
  | 'shield'
  | 'findings'
  | 'evidence'
  | 'reports'
  | 'runs'
  | 'audit'
  | 'system'
  | 'plus'
  | 'search'
  | 'stop'
  | 'check'
  | 'close'
  | 'copy'
  | 'download'
  | 'chevron'
  | 'refresh'
  | 'alert'
  | 'lock'
  | 'target'
  | 'play'
  | 'trash'
  | 'external'

const paths: Record<IconName, string> = {
  dashboard: 'M3 3h7v7H3zM14 3h7v4h-7zM14 11h7v10h-7zM3 14h7v7H3z',
  shield: 'M12 3l7 3v5c0 4.4-2.9 8.3-7 10-4.1-1.7-7-5.6-7-10V6z',
  findings: 'M4 5h16M4 12h10M4 19h13M17 10l2 2 3-4',
  evidence: 'M7 3h7l5 5v13H7zM14 3v5h5M10 13h6M10 17h6',
  reports: 'M5 3h9l5 5v13H5zM14 3v5h5M8 13h8M8 17h5',
  runs: 'M5 4l14 8-14 8z',
  audit: 'M5 3h14v18H5zM8 8h8M8 12h8M8 16h5',
  system: 'M4 5h16v10H4zM8 19h8M12 15v4M8 9h2M13 9h3',
  plus: 'M12 5v14M5 12h14',
  search: 'M11 4a7 7 0 105.3 11.7L21 20M11 4a7 7 0 015.3 11.7',
  stop: 'M6 6h12v12H6z',
  check: 'M4 12l5 5L20 6',
  close: 'M6 6l12 12M18 6L6 18',
  copy: 'M8 8h11v12H8zM5 16V4h11',
  download: 'M12 4v11M7 10l5 5 5-5M5 20h14',
  chevron: 'M8 10l4 4 4-4',
  refresh: 'M20 6v5h-5M4 18v-5h5M19 11a7 7 0 00-12-4L4 10M5 13a7 7 0 0012 4l3-3',
  alert: 'M12 3l9 17H3zM12 9v5M12 17v.5',
  lock: 'M6 10h12v10H6zM9 10V7a3 3 0 016 0v3',
  target: 'M12 3v3M12 18v3M3 12h3M18 12h3M12 8a4 4 0 100 8 4 4 0 000-8z',
  play: 'M7 4l13 8-13 8z',
  trash: 'M4 7h16M9 7V4h6v3M6 7l1 14h10l1-14M10 11v6M14 11v6',
  external: 'M14 4h6v6M20 4l-9 9M20 14v6H4V4h6',
}

export function Icon({
  name,
  size = 16,
  className,
}: {
  name: IconName
  size?: number
  className?: string
}) {
  return (
    <svg
      className={className}
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.7"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      <path d={paths[name]} />
    </svg>
  )
}
