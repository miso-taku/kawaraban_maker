import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Route, Routes } from 'react-router'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { RegenerationPanel } from '../../src/components/RegenerationPanel'
import { aJob } from '../builders'
import { apiError, stubApi } from '../stubApi'

function renderPanel(medium = 'kawaraban') {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={['/works/w1/versions/1']}>
        <Routes>
          <Route
            path="/works/:workId/versions/:number"
            element={<RegenerationPanel workId="w1" number={1} medium={medium} pollIntervalMs={10} />}
          />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  )
  return userEvent.setup()
}

const accepted = () => Response.json({ job_id: 'job-2', status: 'queued' }, { status: 202 })

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('RegenerationPanel', () => {
  it('瓦版は表題・見出し・本文・背景・挿絵から選べる', () => {
    stubApi({})
    renderPanel('kawaraban')

    for (const name of ['表題', '見出し', '本文', '背景', '挿絵']) {
      expect(screen.getByRole('radio', { name })).toBeInTheDocument()
    }
  })

  it('立て札は見出しと挿絵を選べない', () => {
    stubApi({})
    renderPanel('tatefuda')

    expect(screen.queryByRole('radio', { name: '見出し' })).not.toBeInTheDocument()
    expect(screen.queryByRole('radio', { name: '挿絵' })).not.toBeInTheDocument()
    expect(screen.getByRole('radio', { name: '本文' })).toBeInTheDocument()
  })

  it('対象を選ぶまで再生成できない', () => {
    stubApi({})
    renderPanel()

    expect(screen.getByRole('button', { name: '再生成' })).toBeDisabled()
  })

  it('対象と追加指示を送り、進捗を表示する', async () => {
    const { calls } = stubApi({
      'POST /api/works/w1/versions/1/regenerations': accepted,
      'GET /api/generation-jobs/job-2': () =>
        Response.json(aJob({ job_id: 'job-2', kind: 'text_regeneration', current_step: 'writing' })),
    })
    const user = renderPanel()

    await user.click(screen.getByRole('radio', { name: '見出し' }))
    await user.type(screen.getByLabelText('追加指示'), 'もっと驚きを込めて')
    await user.click(screen.getByRole('button', { name: '再生成' }))

    expect(await screen.findByRole('list', { name: '生成の進捗' })).toBeInTheDocument()
    expect(calls.find((call) => call.method === 'POST')?.body).toEqual({
      element: 'headline',
      instruction: 'もっと驚きを込めて',
    })
    expect(screen.getByRole('button', { name: '再生成' })).toBeDisabled()
  })

  it('追加指示が空なら指示なしで送る', async () => {
    const { calls } = stubApi({
      'POST /api/works/w1/versions/1/regenerations': accepted,
      'GET /api/generation-jobs/job-2': () => Response.json(aJob({ job_id: 'job-2' })),
    })
    const user = renderPanel()

    await user.click(screen.getByRole('radio', { name: '背景' }))
    await user.click(screen.getByRole('button', { name: '再生成' }))

    await waitFor(() => expect(calls.some((call) => call.method === 'POST')).toBe(true))
    expect(calls.find((call) => call.method === 'POST')?.body).toEqual({ element: 'background' })
  })

  it('完了したら新しいバージョンの紙面へ移る', async () => {
    stubApi({
      'POST /api/works/w1/versions/1/regenerations': accepted,
      'GET /api/generation-jobs/job-2': () =>
        Response.json(
          aJob({
            job_id: 'job-2',
            status: 'succeeded',
            current_step: null,
            result: { work_id: 'w1', version_number: 2 },
          }),
        ),
    })
    const user = renderPanel()

    await user.click(screen.getByRole('radio', { name: '本文' }))
    await user.click(screen.getByRole('button', { name: '再生成' }))

    await waitFor(() => expect(screen.getByRole('link', { name: '新しい版を見る' })).toHaveAttribute(
      'href',
      '/works/w1/versions/2',
    ))
  })

  it('失敗したら理由を表示し、やり直せる', async () => {
    stubApi({
      'POST /api/works/w1/versions/1/regenerations': accepted,
      'GET /api/generation-jobs/job-2': () =>
        Response.json(
          aJob({
            job_id: 'job-2',
            status: 'failed',
            current_step: null,
            failure: { step: 'typesetting', message: '文章が枠に収まりませんでした', retryable: true },
          }),
        ),
    })
    const user = renderPanel()

    await user.click(screen.getByRole('radio', { name: '本文' }))
    await user.click(screen.getByRole('button', { name: '再生成' }))

    expect(await screen.findByText('文章が枠に収まりませんでした')).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: '閉じる' }))
    expect(screen.getByRole('button', { name: '再生成' })).toBeDisabled() // 対象の選び直しから
    expect(screen.getByRole('radio', { name: '本文' })).toBeEnabled()
  })

  it('別の生成が実行中なら、その案内を表示する', async () => {
    stubApi({
      'POST /api/works/w1/versions/1/regenerations': () =>
        apiError(409, 'GENERATION_ALREADY_RUNNING', '別の生成が実行中です。完了してから再度お試しください。'),
    })
    const user = renderPanel()

    await user.click(screen.getByRole('radio', { name: '本文' }))
    await user.click(screen.getByRole('button', { name: '再生成' }))

    expect(await screen.findByRole('alert')).toHaveTextContent('別の生成が実行中です')
  })

  it('追加指示の長さの上限は500文字', () => {
    stubApi({})
    renderPanel()

    expect(screen.getByLabelText('追加指示')).toHaveAttribute('maxlength', '500')
  })
})
