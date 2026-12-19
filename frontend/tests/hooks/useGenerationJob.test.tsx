import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { renderHook, waitFor } from '@testing-library/react'
import type { ReactNode } from 'react'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { useGenerationJob } from '../../src/hooks/useGenerationJob'
import { aJob } from '../builders'

function wrapper({ children }: { children: ReactNode }) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return <QueryClientProvider client={client}>{children}</QueryClientProvider>
}

function stubJobs(...jobs: ReturnType<typeof aJob>[]) {
  let index = 0
  const fetchMock = vi.fn(async () => Response.json(jobs[Math.min(index++, jobs.length - 1)]))
  vi.stubGlobal('fetch', fetchMock)
  return fetchMock
}

const sleep = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms))

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('useGenerationJob', () => {
  it('ジョブIDがなければ取得しない', async () => {
    const fetchMock = stubJobs(aJob())

    renderHook(() => useGenerationJob(null, 10), { wrapper })
    await sleep(40)

    expect(fetchMock).not.toHaveBeenCalled()
  })

  it('完了するまで間隔をあけて取得し、完了したら止める', async () => {
    const fetchMock = stubJobs(
      aJob({ status: 'queued', current_step: null }),
      aJob({ status: 'running' }),
      aJob({ status: 'succeeded', current_step: null }),
    )

    const { result } = renderHook(() => useGenerationJob('job-1', 10), { wrapper })

    await waitFor(() => expect(result.current.data?.status).toBe('succeeded'))
    const calls = fetchMock.mock.calls.length
    await sleep(60)
    expect(calls).toBe(3)
    expect(fetchMock).toHaveBeenCalledTimes(calls)
  })

  it.each(['failed', 'cancelled'])('%s でも止める', async (status) => {
    const fetchMock = stubJobs(aJob({ status }))

    const { result } = renderHook(() => useGenerationJob('job-1', 10), { wrapper })

    await waitFor(() => expect(result.current.data?.status).toBe(status))
    await sleep(60)
    expect(fetchMock).toHaveBeenCalledTimes(1)
  })

  it('取得に失敗したら止める', async () => {
    const fetchMock = vi.fn(async () =>
      Response.json({ error: { code: 'NOT_FOUND', message: 'ジョブが見つかりません', details: {} } }, { status: 404 }),
    )
    vi.stubGlobal('fetch', fetchMock)

    const { result } = renderHook(() => useGenerationJob('job-1', 10), { wrapper })

    await waitFor(() => expect(result.current.isError).toBe(true))
    await sleep(60)
    expect(fetchMock).toHaveBeenCalledTimes(1)
  })
})
