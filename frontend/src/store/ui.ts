import { create } from 'zustand'
import type { FindingStatus, Severity } from '../api/types'

export interface Toast {
  id: number
  kind: 'success' | 'error' | 'info'
  message: string
}

interface UiState {
  findingSeverity: Severity | ''
  findingStatus: FindingStatus | ''
  evidenceKind: string
  evidenceOrigin: string
  selectedEvidenceId: string | null
  toasts: Toast[]
  setFindingSeverity: (value: Severity | '') => void
  setFindingStatus: (value: FindingStatus | '') => void
  setEvidenceKind: (value: string) => void
  setEvidenceOrigin: (value: string) => void
  selectEvidence: (id: string | null) => void
  pushToast: (kind: Toast['kind'], message: string) => void
  dismissToast: (id: number) => void
}

let nextToast = 1

export const useUiStore = create<UiState>((set) => ({
  findingSeverity: '',
  findingStatus: '',
  evidenceKind: '',
  evidenceOrigin: '',
  selectedEvidenceId: null,
  toasts: [],
  setFindingSeverity: (value) => set({ findingSeverity: value }),
  setFindingStatus: (value) => set({ findingStatus: value }),
  setEvidenceKind: (value) => set({ evidenceKind: value }),
  setEvidenceOrigin: (value) => set({ evidenceOrigin: value }),
  selectEvidence: (id) => set({ selectedEvidenceId: id }),
  pushToast: (kind, message) =>
    set((state) => ({
      toasts: [...state.toasts, { id: nextToast++, kind, message }].slice(-4),
    })),
  dismissToast: (id) =>
    set((state) => ({ toasts: state.toasts.filter((toast) => toast.id !== id) })),
}))
