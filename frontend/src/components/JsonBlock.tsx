import { useState } from 'react'
import { safeJsonText } from '../lib/format'
import { CopyButton } from './CopyButton'

export function JsonBlock({
  value,
  label = 'Technical detail',
  defaultOpen = false,
}: {
  value: string
  label?: string
  defaultOpen?: boolean
}) {
  const [open, setOpen] = useState(defaultOpen)
  const text = safeJsonText(value)
  return (
    <div className="json-block">
      <div className="json-head">
        <button type="button" className="text-button" onClick={() => setOpen((state) => !state)}>
          {open ? 'Hide' : 'Show'} {label}
        </button>
        <CopyButton value={text} label={`Copy ${label}`} />
      </div>
      {open ? <pre className="code-block">{text}</pre> : null}
    </div>
  )
}
