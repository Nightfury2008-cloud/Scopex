import type { SessionInfo } from './types'

const TOKEN_HEADER = 'X-SCOPEX-Token'
let token: string | null = null
let sessionPromise: Promise<SessionInfo> | null = null

export class ApiError extends Error {
  status: number
  detail: unknown

  constructor(status: number, detail: unknown, message: string) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.detail = detail
  }
}

function describeDetail(detail: unknown, fallback: string): string {
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail)) {
    return detail
      .map((item) => {
        if (typeof item === 'string') return item
        if (item && typeof item === 'object' && 'msg' in item) return String(item.msg)
        return JSON.stringify(item)
      })
      .join('; ')
  }
  if (detail && typeof detail === 'object') {
    if ('message' in detail) return String(detail.message)
    return JSON.stringify(detail)
  }
  return fallback
}

export async function ensureSession(): Promise<SessionInfo> {
  if (token) {
    return {
      token,
      app: 'SCOPEX',
      version: '',
      loopback_binding: true,
    }
  }
  if (!sessionPromise) {
    sessionPromise = (async () => {
      const response = await fetch('/api/session', { credentials: 'same-origin' })
      if (!response.ok) {
        throw new ApiError(response.status, null, 'Could not establish a local session.')
      }
      const info = (await response.json()) as SessionInfo
      token = info.token
      return info
    })().catch((error) => {
      sessionPromise = null
      throw error
    })
  }
  return sessionPromise
}

async function request<T>(path: string, init: RequestInit = {}, retry = true): Promise<T> {
  const session = await ensureSession()
  const headers = new Headers(init.headers)
  headers.set(TOKEN_HEADER, session.token)
  if (init.body && !(init.body instanceof FormData)) {
    headers.set('Content-Type', 'application/json')
  }
  const response = await fetch(path, {
    ...init,
    headers,
    credentials: 'same-origin',
  })
  if (!response.ok) {
    let detail: unknown = null
    try {
      const payload = (await response.json()) as { detail?: unknown; code?: string }
      detail = payload.detail ?? payload
      if (retry && response.status === 403 && payload.code === 'session_token_required') {
        token = null
        sessionPromise = null
        return request<T>(path, init, false)
      }
    } catch {
      detail = await response.text().catch(() => null)
    }
    throw new ApiError(
      response.status,
      detail,
      describeDetail(detail, `Request failed with status ${response.status}.`),
    )
  }
  if (response.status === 204) {
    return undefined as T
  }
  return (await response.json()) as T
}

async function download(path: string, fallbackName: string, retry = true): Promise<void> {
  const session = await ensureSession()
  const response = await fetch(path, {
    headers: { [TOKEN_HEADER]: session.token },
    credentials: 'same-origin',
  })
  if (!response.ok) {
    if (retry && response.status === 403) {
      token = null
      sessionPromise = null
      return download(path, fallbackName, false)
    }
    throw new ApiError(response.status, null, 'Download failed.')
  }
  const blob = await response.blob()
  const disposition = response.headers.get('content-disposition') ?? ''
  const match = /filename="?([^";]+)"?/i.exec(disposition)
  const name = match?.[1] ?? fallbackName
  const url = URL.createObjectURL(blob)
  const anchor = document.createElement('a')
  anchor.href = url
  anchor.download = name
  document.body.appendChild(anchor)
  anchor.click()
  anchor.remove()
  URL.revokeObjectURL(url)
}

export const api = {
  get: <T>(path: string) => request<T>(path),
  post: <T>(path: string, body?: unknown) =>
    request<T>(path, {
      method: 'POST',
      body: body === undefined ? undefined : JSON.stringify(body),
    }),
  patch: <T>(path: string, body: unknown) =>
    request<T>(path, { method: 'PATCH', body: JSON.stringify(body) }),
  delete: <T>(path: string) => request<T>(path, { method: 'DELETE' }),
  upload: <T>(path: string, file: File) => {
    const form = new FormData()
    form.append('file', file)
    return request<T>(path, { method: 'POST', body: form })
  },
  download,
}
