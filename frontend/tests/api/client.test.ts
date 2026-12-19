import { afterEach, describe, expect, it, vi } from 'vitest'

import { ApiError, requestJson } from '../../src/api/client'

function stubFetch(response: Response | Error) {
  const fetchMock = vi.fn(async () => {
    if (response instanceof Error) throw response
    return response
  })
  vi.stubGlobal('fetch', fetchMock)
  return fetchMock
}

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('requestJson', () => {
  it('成功した応答のJSONを返す', async () => {
    stubFetch(Response.json({ ok: 1 }))

    await expect(requestJson<{ ok: number }>('/api/x')).resolves.toEqual({ ok: 1 })
  })

  it('JSONの本文とContent-Typeを付けて送る', async () => {
    const fetchMock = stubFetch(Response.json({}, { status: 202 }))

    await requestJson('/api/x', { method: 'POST', body: { event: '黒船来航' } })

    expect(fetchMock).toHaveBeenCalledWith('/api/x', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ event: '黒船来航' }),
    })
  })

  it('エラー形式の応答はApiErrorにする', async () => {
    stubFetch(
      Response.json(
        {
          error: {
            code: 'INVALID_INPUT',
            message: '入力内容が正しくありません',
            details: { errors: [{ field: 'event', message: '必須です' }] },
          },
        },
        { status: 400 },
      ),
    )

    const error = await requestJson('/api/x').catch((e: unknown) => e)

    expect(error).toBeInstanceOf(ApiError)
    expect(error).toMatchObject({
      status: 400,
      code: 'INVALID_INPUT',
      message: '入力内容が正しくありません',
      fieldErrors: [{ field: 'event', message: '必須です' }],
    })
  })

  it('項目ごとのエラーがなければ空にする', async () => {
    stubFetch(
      Response.json(
        { error: { code: 'NOT_FOUND', message: '作品が見つかりません', details: {} } },
        { status: 404 },
      ),
    )

    const error = await requestJson('/api/x').catch((e: unknown) => e)

    expect(error).toMatchObject({ status: 404, code: 'NOT_FOUND', fieldErrors: [] })
  })

  it('JSONでない異常応答もApiErrorにする', async () => {
    stubFetch(new Response('Bad Gateway', { status: 502 }))

    const error = await requestJson('/api/x').catch((e: unknown) => e)

    expect(error).toMatchObject({ status: 502, code: 'UNEXPECTED_RESPONSE' })
  })

  it('通信できなければNETWORK_ERRORのApiErrorにする', async () => {
    stubFetch(new TypeError('Failed to fetch'))

    const error = await requestJson('/api/x').catch((e: unknown) => e)

    expect(error).toMatchObject({ status: 0, code: 'NETWORK_ERROR' })
  })
})
