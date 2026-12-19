import { afterEach, describe, expect, it, vi } from 'vitest'

import {
  createGenerationJob,
  getActiveGenerationJob,
  getGenerationJob,
} from '../../src/api/generationJobs'
import {
  editVersion,
  getCommentary,
  getWorkVersion,
  listWorks,
  startRegeneration,
} from '../../src/api/works'

function stubFetch(body: unknown = {}) {
  const fetchMock = vi.fn(async (..._args: unknown[]) => Response.json(body))
  vi.stubGlobal('fetch', fetchMock)
  return fetchMock
}

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('生成ジョブAPI', () => {
  it('新規生成はPOST /api/generation-jobs に入力を送る', async () => {
    const fetchMock = stubFetch({ job_id: 'j1', status: 'queued' })

    const accepted = await createGenerationJob({
      event: '黒船来航',
      publisher: '時空報知堂',
      medium: 'kawaraban',
    })

    expect(accepted.job_id).toBe('j1')
    const [url, init] = fetchMock.mock.calls[0] as [string, RequestInit]
    expect(url).toBe('/api/generation-jobs')
    expect(init.method).toBe('POST')
    expect(JSON.parse(init.body as string)).toEqual({
      event: '黒船来航',
      publisher: '時空報知堂',
      medium: 'kawaraban',
    })
  })

  it('ジョブの状態はGET /api/generation-jobs/{id}', async () => {
    const fetchMock = stubFetch()

    await getGenerationJob('j1')

    expect(fetchMock.mock.calls[0]?.[0]).toBe('/api/generation-jobs/j1')
  })

  it('進行中のジョブはGET /api/generation-jobs/active', async () => {
    const fetchMock = stubFetch({ job: null })

    await expect(getActiveGenerationJob()).resolves.toEqual({ job: null })
    expect(fetchMock.mock.calls[0]?.[0]).toBe('/api/generation-jobs/active')
  })
})

describe('作品API', () => {
  it('バージョンはGET /api/works/{id}/versions/{n}', async () => {
    const fetchMock = stubFetch()

    await getWorkVersion('w1', 2)

    expect(fetchMock.mock.calls[0]?.[0]).toBe('/api/works/w1/versions/2')
  })

  it('作品一覧はGET /api/works の items を返す', async () => {
    const fetchMock = stubFetch({ items: [{ work_id: 'w1' }] })

    await expect(listWorks()).resolves.toEqual([{ work_id: 'w1' }])
    expect(fetchMock.mock.calls[0]?.[0]).toBe('/api/works')
  })

  it('歴史解説はGET /api/works/{id}/versions/{n}/commentary', async () => {
    const fetchMock = stubFetch()

    await getCommentary('w1', 2)

    expect(fetchMock.mock.calls[0]?.[0]).toBe('/api/works/w1/versions/2/commentary')
  })
})

describe('パスの組み立て', () => {
  it('識別子の特殊文字はエンコードして別のパスに届かないようにする', async () => {
    const fetchMock = stubFetch()

    await getWorkVersion('a/../b', 2)
    await getGenerationJob('x?y')

    expect(fetchMock.mock.calls[0]?.[0]).toBe('/api/works/a%2F..%2Fb/versions/2')
    expect(fetchMock.mock.calls[1]?.[0]).toBe('/api/generation-jobs/x%3Fy')
  })
})

describe('部分再生成API', () => {
  it('POST /api/works/{id}/versions/{n}/regenerations に対象と追加指示を送る', async () => {
    const fetchMock = stubFetch({ job_id: 'j2', status: 'queued' })

    const accepted = await startRegeneration('w 1', 2, { element: 'headline', instruction: '驚きを' })

    expect(accepted.job_id).toBe('j2')
    const [url, init] = fetchMock.mock.calls[0] as [string, RequestInit]
    expect(url).toBe('/api/works/w%201/versions/2/regenerations')
    expect(init.method).toBe('POST')
    expect(JSON.parse(init.body as string)).toEqual({ element: 'headline', instruction: '驚きを' })
  })
})

describe('手動編集API', () => {
  it('POST /api/works/{id}/versions/{n}/edits に変更した項目だけを送る', async () => {
    const fetchMock = stubFetch({ number: 2 })

    await editVersion('w1', 1, { headline: '浦賀沖に黒船来たる' })

    const [url, init] = fetchMock.mock.calls[0] as [string, RequestInit]
    expect(url).toBe('/api/works/w1/versions/1/edits')
    expect(init.method).toBe('POST')
    expect(JSON.parse(init.body as string)).toEqual({ headline: '浦賀沖に黒船来たる' })
  })
})
