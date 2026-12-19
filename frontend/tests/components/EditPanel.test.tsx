import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Route, Routes, useParams } from 'react-router'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { EditPanel } from '../../src/components/EditPanel'
import { aVersion } from '../builders'
import { apiError, stubApi } from '../stubApi'

function Opened() {
  const { number } = useParams()
  return <p>第{number}版を表示</p>
}

function renderPanel(version = aVersion()) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={['/works/w1/versions/1']}>
        <Routes>
          <Route path="/works/:workId/versions/1" element={<EditPanel version={version} />} />
          <Route path="/works/:workId/versions/:number" element={<Opened />} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  )
  return userEvent.setup()
}

const EDIT_URL = 'POST /api/works/w1/versions/1/edits'

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('EditPanel', () => {
  it('現在の内容を入力欄に表示する', () => {
    stubApi({})
    renderPanel()

    expect(screen.getByLabelText('表題')).toHaveValue('黒船来航')
    expect(screen.getByLabelText('見出し')).toHaveValue('浦賀沖に異国船')
    expect(screen.getByLabelText('本文')).toHaveValue('嘉永六年六月、浦賀沖に…')
    expect(screen.getByLabelText('発行元')).toHaveValue('時空報知堂')
    expect(screen.getByLabelText('発行日の表記')).toHaveValue('嘉永六年六月三日')
  })

  it('立て札には見出しの入力欄がない', () => {
    stubApi({})
    renderPanel(aVersion({ medium: 'tatefuda', article: { title: '高札', headline: null, body: '告' } }))

    expect(screen.queryByLabelText('見出し')).not.toBeInTheDocument()
  })

  it('変更するまで保存できない', () => {
    stubApi({})
    renderPanel()

    expect(screen.getByRole('button', { name: '編集を保存' })).toBeDisabled()
  })

  it('変更した項目だけを送り、保存したら新しい版へ移る', async () => {
    const { calls } = stubApi({
      [EDIT_URL]: () => Response.json(aVersion({ number: 2 }), { status: 201 }),
    })
    const user = renderPanel()

    await user.clear(screen.getByLabelText('見出し'))
    await user.type(screen.getByLabelText('見出し'), '浦賀沖に黒船来たる')
    await user.click(screen.getByRole('button', { name: '編集を保存' }))

    expect(await screen.findByText('第2版を表示')).toBeInTheDocument()
    expect(calls.find((c) => c.method === 'POST')?.body).toEqual({ headline: '浦賀沖に黒船来たる' })
  })

  it('入力の誤りは項目ごとに表示する', async () => {
    stubApi({
      [EDIT_URL]: () =>
        apiError(400, 'INVALID_INPUT', '入力内容が正しくありません', [
          { field: 'publisher', message: '発行元は1〜30文字で入力してください' },
        ]),
    })
    const user = renderPanel()

    await user.clear(screen.getByLabelText('発行元'))
    await user.type(screen.getByLabelText('発行元'), 'あ')
    await user.click(screen.getByRole('button', { name: '編集を保存' }))

    expect(await screen.findByText('発行元は1〜30文字で入力してください')).toBeInTheDocument()
  })

  it('枠に収まらないときは、はみ出した部分を示して短くするよう案内する', async () => {
    stubApi({
      [EDIT_URL]: () =>
        Response.json(
          {
            error: {
              code: 'LAYOUT_OVERFLOW',
              message: '文章が枠に収まりません。短くしてください',
              details: { elements: ['body'] },
            },
          },
          { status: 422 },
        ),
    })
    const user = renderPanel()

    await user.type(screen.getByLabelText('本文'), '長い本文。')
    await user.click(screen.getByRole('button', { name: '編集を保存' }))

    const alert = await screen.findByRole('alert')
    expect(alert).toHaveTextContent('文章が枠に収まりません')
    expect(alert).toHaveTextContent('本文')
  })

  it('別の生成が実行中なら、その案内を表示する', async () => {
    stubApi({
      [EDIT_URL]: () =>
        apiError(409, 'GENERATION_ALREADY_RUNNING', '別の生成が実行中です。完了してから再度お試しください。'),
    })
    const user = renderPanel()

    await user.type(screen.getByLabelText('本文'), 'あ')
    await user.click(screen.getByRole('button', { name: '編集を保存' }))

    expect(await screen.findByRole('alert')).toHaveTextContent('別の生成が実行中です')
  })
})
