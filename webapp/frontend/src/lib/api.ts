export const API_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? ''
const DEFAULT_API_TIMEOUT_MS = Number(import.meta.env.VITE_API_TIMEOUT_MS ?? 45_000)

type ApiFetchInit = RequestInit & {
  timeoutMs?: number
}

export function isAbortLikeError(error: unknown) {
  if (error instanceof DOMException && error.name === 'AbortError') return true
  if (!(error instanceof Error)) return false

  return error.name === 'AbortError' || /aborted|abort/i.test(error.message)
}

export function apiFetch(path: string, init: ApiFetchInit = {}) {
  const { timeoutMs = DEFAULT_API_TIMEOUT_MS, ...fetchInit } = init
  const controller = new AbortController()
  const timeoutId = window.setTimeout(() => controller.abort(), timeoutMs)
  const abortFromCaller = () => controller.abort()

  if (fetchInit.signal) {
    if (fetchInit.signal.aborted) {
      controller.abort()
    } else {
      fetchInit.signal.addEventListener('abort', abortFromCaller, { once: true })
    }
  }

  return fetch(`${API_BASE_URL}${path}`, {
    ...fetchInit,
    credentials: 'include',
    signal: controller.signal,
  }).finally(() => {
    window.clearTimeout(timeoutId)
    fetchInit.signal?.removeEventListener('abort', abortFromCaller)
  })
}
