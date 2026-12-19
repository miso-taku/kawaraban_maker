import { vi } from 'vitest'

type Handler = (request: { url: string; method: string; body: unknown }) => Response | Promise<Response>

/** `METHOD /path` をキーにして fetch を差し替える。未登録のリクエストは404にする。 */
export function stubApi(handlers: Record<string, Handler>) {
  const calls: { url: string; method: string; body: unknown }[] = []
  const fetchMock = vi.fn(async (url: string, init?: RequestInit) => {
    const method = init?.method ?? 'GET'
    const body = typeof init?.body === 'string' ? JSON.parse(init.body) : undefined
    calls.push({ url, method, body })
    const handler = handlers[`${method} ${url}`]
    if (!handler) {
      return Response.json(
        { error: { code: 'NOT_FOUND', message: '見つかりません', details: {} } },
        { status: 404 },
      )
    }
    return handler({ url, method, body })
  })
  vi.stubGlobal('fetch', fetchMock)
  return { fetchMock, calls }
}

export function apiError(status: number, code: string, message: string, errors: unknown[] = []) {
  return Response.json({ error: { code, message, details: errors.length ? { errors } : {} } }, { status })
}
