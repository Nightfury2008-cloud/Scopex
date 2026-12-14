import { useEffect } from 'react'
import { useUiStore, type Toast } from '../store/ui'
import { Icon } from './Icon'

function ToastItem({ toast }: { toast: Toast }) {
  const dismiss = useUiStore((state) => state.dismissToast)
  useEffect(() => {
    const timer = window.setTimeout(() => dismiss(toast.id), 6000)
    return () => window.clearTimeout(timer)
  }, [toast.id, dismiss])
  return (
    <div className={`toast toast-${toast.kind}`} role="status">
      <Icon
        name={toast.kind === 'error' ? 'alert' : toast.kind === 'success' ? 'check' : 'shield'}
      />
      <span>{toast.message}</span>
      <button
        type="button"
        className="icon-button"
        onClick={() => dismiss(toast.id)}
        aria-label="Dismiss"
      >
        <Icon name="close" size={14} />
      </button>
    </div>
  )
}

export function ToastHost() {
  const toasts = useUiStore((state) => state.toasts)
  return (
    <div className="toast-host" aria-live="polite">
      {toasts.map((toast) => (
        <ToastItem key={toast.id} toast={toast} />
      ))}
    </div>
  )
}
