import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen, within } from '@testing-library/react'
import { MemoryRouter, Route, Routes } from 'react-router'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { CommentaryPage } from '../../src/pages/CommentaryPage'
import { aCommentary } from '../builders'
import { apiError, stubApi } from '../stubApi'

const DISCLAIMER = 'この作品は史実に基づいてAIが創作したものです。実在の史料ではありません'

function renderAt(path: string) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={[path]}>
        <Routes>
          <Route path="/works/:workId/versions/:number/commentary" element={<CommentaryPage />} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  )
}

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('CommentaryPage', () => {
  it('常に注意書きを表示する（読み込み中も）', () => {
    stubApi({ 'GET /api/works/w1/versions/1/commentary': () => new Promise<Response>(() => {}) as never })

    renderAt('/works/w1/versions/1/commentary')

    expect(screen.getByRole('heading', { level: 1, name: '解説' })).toBeInTheDocument()
    expect(screen.getByText(DISCLAIMER)).toBeInTheDocument()
    expect(screen.getByText('読み込み中…')).toBeInTheDocument()
  })

  it('出来事の概要・発生場所・時代背景を表示する', async () => {
    stubApi({ 'GET /api/works/w1/versions/1/commentary': () => Response.json(aCommentary()) })

    renderAt('/works/w1/versions/1/commentary')

    expect(await screen.findByText('相模国浦賀沖')).toBeInTheDocument()
    expect(screen.getByText('黒船来航（ペリー来航）')).toBeInTheDocument()
    expect(screen.getByText('ペリー提督率いる米国艦隊が浦賀沖に来航した。')).toBeInTheDocument()
    expect(screen.getByText('鎖国体制下の幕末、開国を求める外圧が強まっていた。')).toBeInTheDocument()
    expect(screen.getByText(DISCLAIMER)).toBeInTheDocument()
  })

  it('報道時点と代表日の選定理由、不確実性を表示する', async () => {
    stubApi({ 'GET /api/works/w1/versions/1/commentary': () => Response.json(aCommentary()) })

    renderAt('/works/w1/versions/1/commentary')

    expect(await screen.findByText('嘉永六年六月四日')).toBeInTheDocument()
    expect(screen.getByText('江戸')).toBeInTheDocument()
    expect(screen.getByText('来航の翌日に江戸へ第一報が届いたと考えられるため')).toBeInTheDocument()
    expect(screen.getByText('江戸に第一報が届いた正確な日時は資料により異なる')).toBeInTheDocument()
  })

  it('不確実性がなければ「特記事項なし」と表示する', async () => {
    stubApi({
      'GET /api/works/w1/versions/1/commentary': () => Response.json(aCommentary({ uncertainties: [] })),
    })

    renderAt('/works/w1/versions/1/commentary')

    expect(await screen.findByText('特記事項なし')).toBeInTheDocument()
  })

  it('記述の史実・推察・創作と参考資料を表示する', async () => {
    stubApi({ 'GET /api/works/w1/versions/1/commentary': () => Response.json(aCommentary()) })

    renderAt('/works/w1/versions/1/commentary')

    const claims = await screen.findByRole('list', { name: '記述の区別' })
    expect(within(claims).getAllByRole('listitem')).toHaveLength(3)
    const sources = screen.getByRole('list', { name: '参考資料' })
    expect(within(sources).getByRole('link', { name: 'https://example.com/uraga' })).toBeInTheDocument()
  })

  it('後世の情報があれば表示し、日付がなければ日付を出さない', async () => {
    stubApi({
      'GET /api/works/w1/versions/1/commentary': () =>
        Response.json(
          aCommentary({
            later_developments: [
              { description: '日米和親条約が結ばれた', date_text: '嘉永七年三月', sources: ['s1'] },
              { description: '開国の影響は長く続いた', date_text: null, sources: [] },
            ],
          }),
        ),
    })

    renderAt('/works/w1/versions/1/commentary')

    const list = await screen.findByRole('list', { name: '後世の情報' })
    const items = within(list).getAllByRole('listitem')
    expect(items).toHaveLength(2)
    expect(within(items[0]!).getByText('嘉永七年三月')).toBeInTheDocument()
    expect(within(items[0]!).getByText('日米和親条約が結ばれた')).toBeInTheDocument()
    expect(within(items[0]!).getByRole('link', { name: '浦賀奉行所の記録' })).toBeInTheDocument()
    expect(within(items[1]!).getByText('開国の影響は長く続いた')).toBeInTheDocument()
    expect(within(items[1]!).queryByText(/嘉永/)).not.toBeInTheDocument()
  })

  it('後世の情報がなければ、その見出しを出さない', async () => {
    stubApi({ 'GET /api/works/w1/versions/1/commentary': () => Response.json(aCommentary()) })

    renderAt('/works/w1/versions/1/commentary')

    await screen.findByText('相模国浦賀沖')
    expect(screen.queryByRole('heading', { name: '後世の情報' })).not.toBeInTheDocument()
  })

  it('歴史考証の実施有無を表示する', async () => {
    stubApi({
      'GET /api/works/w1/versions/1/commentary': () =>
        Response.json(aCommentary({ review: { performed: false, mandatory_passed: {}, scores: {} } })),
    })

    renderAt('/works/w1/versions/1/commentary')

    expect(await screen.findByText('歴史考証: 未実施')).toBeInTheDocument()
  })

  it('同じ版番号の解説を取得し、同じ版の紙面へ戻れる（AC-09）', async () => {
    const { calls } = stubApi({
      'GET /api/works/w1/versions/2/commentary': () => Response.json(aCommentary()),
    })

    renderAt('/works/w1/versions/2/commentary')

    expect(await screen.findByRole('link', { name: '紙面へ戻る' })).toHaveAttribute(
      'href',
      '/works/w1/versions/2',
    )
    expect(calls.map((call) => call.url)).toEqual(['/api/works/w1/versions/2/commentary'])
  })

  it('作品やバージョンがなければ、見つからない旨を表示する', async () => {
    stubApi({
      'GET /api/works/w1/versions/9/commentary': () => apiError(404, 'NOT_FOUND', '見つかりません'),
    })

    renderAt('/works/w1/versions/9/commentary')

    expect(await screen.findByRole('alert')).toHaveTextContent('作品またはバージョンが見つかりません')
    expect(screen.getByText(DISCLAIMER)).toBeInTheDocument()
  })

  it('版番号が数字でなければ、取得せずに見つからない旨を表示する', async () => {
    const { fetchMock } = stubApi({})

    renderAt('/works/w1/versions/abc/commentary')

    expect(await screen.findByRole('alert')).toHaveTextContent('作品またはバージョンが見つかりません')
    expect(fetchMock).not.toHaveBeenCalled()
  })

  it('取得に失敗したら、サーバーのメッセージを表示する', async () => {
    stubApi({
      'GET /api/works/w1/versions/1/commentary': () =>
        apiError(500, 'INTERNAL_ERROR', '予期しないエラーが発生しました'),
    })

    renderAt('/works/w1/versions/1/commentary')

    expect(await screen.findByRole('alert')).toHaveTextContent('予期しないエラーが発生しました')
    expect(screen.getByText(DISCLAIMER)).toBeInTheDocument()
  })
})
