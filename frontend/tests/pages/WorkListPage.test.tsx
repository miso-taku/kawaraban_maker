import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen, within } from '@testing-library/react'
import { MemoryRouter } from 'react-router'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { WorkListPage } from '../../src/pages/WorkListPage'
import { aWorkSummary } from '../builders'
import { apiError, stubApi } from '../stubApi'

function renderPage() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  render(
    <QueryClientProvider client={client}>
      <MemoryRouter>
        <WorkListPage />
      </MemoryRouter>
    </QueryClientProvider>,
  )
}

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('WorkListPage', () => {
  it('作品をカードで、APIの順（新しい順）に表示する', async () => {
    stubApi({
      'GET /api/works': () =>
        Response.json({
          items: [
            aWorkSummary({ work_id: 'w2', official_name: '桜田門外の変', medium: 'tatefuda' }),
            aWorkSummary({ work_id: 'w1' }),
          ],
        }),
    })

    renderPage()

    const cards = await screen.findAllByRole('listitem')
    expect(cards).toHaveLength(2)
    expect(within(cards[0]!).getByText('桜田門外の変')).toBeInTheDocument()
    expect(within(cards[0]!).getByText('立て札')).toBeInTheDocument()
    expect(within(cards[1]!).getByText('黒船来航（ペリー来航）')).toBeInTheDocument()
  })

  it('カードにサムネイル・発行日・媒体・生成日時を表示する', async () => {
    stubApi({ 'GET /api/works': () => Response.json({ items: [aWorkSummary()] }) })

    renderPage()

    const card = (await screen.findAllByRole('listitem'))[0]!
    expect(within(card).getByRole('img', { name: '黒船来航（ペリー来航）のサムネイル' })).toHaveAttribute(
      'src',
      '/api/assets/t1',
    )
    expect(within(card).getByText('嘉永六年六月三日')).toBeInTheDocument()
    expect(within(card).getByText('瓦版')).toBeInTheDocument()
    expect(card.querySelector('time')).toHaveAttribute('datetime', '2026-12-20T10:05:00+09:00')
  })

  it('最新バージョンの紙面を開き、完成画像を再ダウンロードできる', async () => {
    stubApi({ 'GET /api/works': () => Response.json({ items: [aWorkSummary()] }) })

    renderPage()

    expect(await screen.findByRole('link', { name: '黒船来航（ペリー来航）を開く' })).toHaveAttribute('href', '/works/w1/versions/2')
    const download = screen.getByRole('link', { name: '黒船来航（ペリー来航）のPNGを保存' })
    expect(download).toHaveAttribute('href', '/api/works/w1/versions/2/image.png')
    expect(download).toHaveAttribute('download', '黒船来航（ペリー来航）_第2版.png')
  })

  it('作品がなければ、その旨と新規生成への案内を表示する', async () => {
    stubApi({ 'GET /api/works': () => Response.json({ items: [] }) })

    renderPage()

    expect(await screen.findByText('まだ作品がありません')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: '新規生成' })).toHaveAttribute('href', '/')
  })

  it('取得に失敗したら、サーバーのメッセージを表示する', async () => {
    stubApi({
      'GET /api/works': () => apiError(500, 'INTERNAL_ERROR', '予期しないエラーが発生しました'),
    })

    renderPage()

    expect(await screen.findByRole('alert')).toHaveTextContent('予期しないエラーが発生しました')
  })

  it('取得中は読み込み中を表示する', () => {
    stubApi({ 'GET /api/works': () => new Promise<Response>(() => {}) as never })

    renderPage()

    expect(screen.getByRole('heading', { level: 1, name: '生成履歴' })).toBeInTheDocument()
    expect(screen.getByText('読み込み中…')).toBeInTheDocument()
  })
})
