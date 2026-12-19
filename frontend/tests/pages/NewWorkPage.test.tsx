import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Route, Routes } from 'react-router'
import { afterEach, describe, expect, it } from 'vitest'
import { vi } from 'vitest'

import { NewWorkPage } from '../../src/pages/NewWorkPage'
import { aJob } from '../builders'
import { apiError, stubApi } from '../stubApi'

function renderPage() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={['/']}>
        <Routes>
          <Route path="/" element={<NewWorkPage pollIntervalMs={10} />} />
          <Route path="/works/:workId/versions/:number" element={<p>紙面画面</p>} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  )
  return userEvent.setup()
}

const noActive = () => Response.json({ job: null })
const accepted = () => Response.json({ job_id: 'job-1', status: 'queued' }, { status: 202 })

async function submit(user: ReturnType<typeof userEvent.setup>, event = '黒船来航') {
  // 進行中のジョブの確認が終わって入力できるようになるまで待つ
  await waitFor(() => expect(screen.getByLabelText('出来事')).toBeEnabled())
  await user.type(screen.getByLabelText('出来事'), event)
  await user.click(screen.getByRole('button', { name: '生成' }))
}

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('NewWorkPage', () => {
  it('入力した内容で新規生成を開始し、進捗を表示する', async () => {
    const { calls } = stubApi({
      'GET /api/generation-jobs/active': noActive,
      'POST /api/generation-jobs': accepted,
      'GET /api/generation-jobs/job-1': () => Response.json(aJob({ current_step: 'writing' })),
    })
    const user = renderPage()

    await submit(user)

    expect(await screen.findByRole('list', { name: '生成の進捗' })).toBeInTheDocument()
    expect(calls.find((call) => call.method === 'POST')?.body).toEqual({
      event: '黒船来航',
      publisher: '時空報知堂',
      medium: 'kawaraban',
    })
    expect(screen.getByRole('button', { name: '生成' })).toBeDisabled()
    expect(screen.getByLabelText('出来事')).toBeDisabled()
  })

  it('完了したら結果の紙面画面へ移る', async () => {
    stubApi({
      'GET /api/generation-jobs/active': noActive,
      'POST /api/generation-jobs': accepted,
      'GET /api/generation-jobs/job-1': () =>
        Response.json(
          aJob({
            status: 'succeeded',
            current_step: null,
            result: { work_id: 'w1', version_number: 1 },
          }),
        ),
    })
    const user = renderPage()

    await submit(user)

    expect(await screen.findByText('紙面画面')).toBeInTheDocument()
  })

  it('完了しても作品が見つからなければ、その旨を表示する', async () => {
    stubApi({
      'GET /api/generation-jobs/active': noActive,
      'POST /api/generation-jobs': accepted,
      'GET /api/generation-jobs/job-1': () =>
        Response.json(aJob({ status: 'succeeded', current_step: null, result: null })),
    })
    const user = renderPage()

    await submit(user)

    expect(await screen.findByRole('alert')).toHaveTextContent('作品が見つかりません')
  })

  it('失敗したら理由を表示し、入力を保ったまま入力を直せる', async () => {
    stubApi({
      'GET /api/generation-jobs/active': noActive,
      'POST /api/generation-jobs': accepted,
      'GET /api/generation-jobs/job-1': () =>
        Response.json(
          aJob({
            status: 'failed',
            failure: { step: 'researching', message: '出来事を特定できませんでした', retryable: false },
          }),
        ),
    })
    const user = renderPage()
    await submit(user, 'あいまいな出来事')

    expect(await screen.findByText('出来事を特定できませんでした')).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: '入力を直す' }))

    expect(screen.queryByRole('list', { name: '生成の進捗' })).not.toBeInTheDocument()
    expect(screen.getByLabelText('出来事')).toHaveValue('あいまいな出来事')
    expect(screen.getByLabelText('出来事')).toBeEnabled()
  })

  it('サーバーの入力エラーを項目ごとに表示する', async () => {
    stubApi({
      'GET /api/generation-jobs/active': noActive,
      'POST /api/generation-jobs': () =>
        apiError(400, 'INVALID_INPUT', '入力内容が正しくありません', [
          { field: 'publisher', message: '発行元が正しくありません' },
        ]),
    })
    const user = renderPage()

    await submit(user)

    expect(await screen.findByText('発行元が正しくありません')).toBeInTheDocument()
    expect(screen.getByLabelText('出来事')).toBeEnabled()
  })

  it('別の生成が実行中なら、サーバーの案内を表示する', async () => {
    stubApi({
      'GET /api/generation-jobs/active': noActive,
      'POST /api/generation-jobs': () =>
        apiError(409, 'GENERATION_ALREADY_RUNNING', '別の生成が実行中です。完了してから再度お試しください。'),
    })
    const user = renderPage()

    await submit(user)

    expect(await screen.findByRole('alert')).toHaveTextContent(
      '別の生成が実行中です。完了してから再度お試しください。',
    )
  })

  it('通信に失敗したらその旨を表示する', async () => {
    stubApi({
      'GET /api/generation-jobs/active': noActive,
      'POST /api/generation-jobs': () => {
        throw new TypeError('Failed to fetch')
      },
    })
    const user = renderPage()

    await submit(user)

    expect(await screen.findByRole('alert')).toHaveTextContent('サーバーに接続できませんでした')
  })

  it('再読み込みしたとき、進行中のジョブの進捗に戻る', async () => {
    stubApi({
      'GET /api/generation-jobs/active': () =>
        Response.json({ job: aJob({ job_id: 'job-9', current_step: 'illustrating' }) }),
      'GET /api/generation-jobs/job-9': () =>
        Response.json(aJob({ job_id: 'job-9', current_step: 'illustrating' })),
    })

    renderPage()

    expect(await screen.findByRole('list', { name: '生成の進捗' })).toBeInTheDocument()
    expect(screen.getByLabelText('出来事')).toBeDisabled()
  })

  it('進行中のジョブがなければ、入力できる状態で始まる', async () => {
    stubApi({ 'GET /api/generation-jobs/active': noActive })

    renderPage()

    await waitFor(() => expect(screen.getByLabelText('出来事')).toBeEnabled())
    expect(screen.queryByRole('list', { name: '生成の進捗' })).not.toBeInTheDocument()
  })

  it('ジョブの状態を取得できなければ、入力を直せるようにする', async () => {
    stubApi({
      'GET /api/generation-jobs/active': noActive,
      'POST /api/generation-jobs': accepted,
      'GET /api/generation-jobs/job-1': () => apiError(404, 'NOT_FOUND', 'ジョブが見つかりません'),
    })
    const user = renderPage()

    await submit(user)

    expect(await screen.findByRole('alert')).toHaveTextContent('ジョブが見つかりません')
    expect(screen.getByRole('button', { name: '入力を直す' })).toBeInTheDocument()
  })

  it('入力欄にない項目の入力エラーも、案内として表示する', async () => {
    stubApi({
      'GET /api/generation-jobs/active': noActive,
      'POST /api/generation-jobs': () =>
        apiError(400, 'INVALID_INPUT', '入力内容が正しくありません', [
          { field: 'body.extra', message: '想定しない項目です' },
        ]),
    })
    const user = renderPage()

    await submit(user)

    expect(await screen.findByRole('alert')).toHaveTextContent('想定しない項目です')
  })

  it('進行中のジョブを確認するあいだは、生成できない', async () => {
    stubApi({ 'GET /api/generation-jobs/active': () => new Promise<Response>(() => {}) as never })

    renderPage()

    expect(screen.getByLabelText('出来事')).toBeDisabled()
  })

  it('進行中のジョブを確認できなくても、入力はできる', async () => {
    stubApi({ 'GET /api/generation-jobs/active': () => apiError(500, 'INTERNAL_ERROR', '内部エラー') })

    renderPage()

    await waitFor(() => expect(screen.getByLabelText('出来事')).toBeEnabled())
  })
})
