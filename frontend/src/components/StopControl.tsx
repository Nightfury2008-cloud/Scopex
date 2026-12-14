import { useState } from 'react'
import { useClearStop, useDashboard, useStopAll } from '../api/queries'
import { useUiStore } from '../store/ui'
import { ConfirmDialog } from './ConfirmDialog'
import { Icon } from './Icon'

export function StopControl() {
  const dashboard = useDashboard()
  const stopAll = useStopAll()
  const clearStop = useClearStop()
  const pushToast = useUiStore((state) => state.pushToast)
  const [confirming, setConfirming] = useState(false)
  const engaged = dashboard.data?.stop_engaged ?? false

  return (
    <>
      {engaged ? (
        <button
          type="button"
          className="button warning compact"
          onClick={() =>
            clearStop.mutate(undefined, {
              onSuccess: () => pushToast('success', 'Global stop cleared. New runs may start.'),
              onError: (error) => pushToast('error', error.message),
            })
          }
        >
          <Icon name="check" size={14} /> Stop engaged — clear
        </button>
      ) : (
        <button
          type="button"
          className="button danger-outline compact"
          onClick={() => setConfirming(true)}
        >
          <Icon name="stop" size={14} /> Global stop
        </button>
      )}
      <ConfirmDialog
        open={confirming}
        title="Stop all active runs?"
        confirmLabel="Engage global stop"
        danger
        busy={stopAll.isPending}
        onCancel={() => setConfirming(false)}
        onConfirm={() => {
          stopAll.mutate(undefined, {
            onSuccess: (result) => {
              setConfirming(false)
              pushToast(
                'success',
                `Global stop engaged. ${result.active_runs_cancelled} active run(s) cancelled.`,
              )
            },
            onError: (error) => pushToast('error', error.message),
          })
        }}
      >
        <p>
          All queued and running checks will be cancelled at their next I/O boundary. New runs are
          blocked until you explicitly clear the stop. This action is audited.
        </p>
      </ConfirmDialog>
    </>
  )
}
