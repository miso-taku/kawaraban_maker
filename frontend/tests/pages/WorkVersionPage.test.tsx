import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Route, Routes } from 'react-router'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { WorkVersionPage } from '../../src/pages/WorkVersionPage'
import { aVersion } from '../builders'
import { apiError, stubApi } from '../stubApi'

function renderAt(path: string) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={[path]}>
        <Routes>
          <Route path="/works/:workId/versions/:number" element={<WorkVersionPage />} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  )
  return userEvent.setup()
}

const twoVersions = [
  { number: 1, parent_number: null, origin_kind: 'initial', saved_at: '2026-12-20T10:05:00+09:00' },
  { number: 2, parent_number: 1, origin_kind: 'regeneration', saved_at: '2026-12-20T11:00:00+09:00' },
]

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('WorkVersionPage', () => {
  it('完成画像をそのままプレビューし、作品の情報を表示する', async () => {
    stubApi({ 'GET /api/works/w1/versions/1': () => Response.json(aVersion()) })

    renderAt('/works/w1/versions/1')

    const image = await screen.findByRole('img', { name: '黒船来航の完成画像' })
    expect(image).toHaveAttribute('src', '/api/works/w1/versions/1/image.png')
    expect(screen.getByRole('heading', { level: 1, name: '紙面' })).toBeInTheDocument()
    expect(screen.getByText('瓦版')).toBeInTheDocument()
    expect(screen.getByText('時空報知堂')).toBeInTheDocument()
    expect(screen.getByText('嘉永六年六月三日')).toBeInTheDocument()
    expect(screen.getByText('新規生成')).toBeInTheDocument()
  })

  it('PNG保存は表示と同じ完成画像を指す', async () => {
    stubApi({ 'GET /api/works/w1/versions/1': () => Response.json(aVersion()) })

    renderAt('/works/w1/versions/1')

    const link = await screen.findByRole('link', { name: 'PNGを保存' })
    expect(link).toHaveAttribute('href', '/api/works/w1/versions/1/image.png')
    expect(link).toHaveAttribute('download', '黒船来航_第1版.png')
  })

  it('歴史解説へ、同じ版番号のURLでリンクする', async () => {
    stubApi({ 'GET /api/works/w1/versions/1': () => Response.json(aVersion()) })

    renderAt('/works/w1/versions/1')

    expect(await screen.findByRole('link', { name: '歴史解説を見る' })).toHaveAttribute(
      'href',
      '/works/w1/versions/1/commentary',
    )
  })

  it('立て札を表示できる', async () => {
    stubApi({
      'GET /api/works/w1/versions/1': () =>
        Response.json(
          aVersion({
            medium: 'tatefuda',
            article: { title: '高札', headline: null, body: '一同心得よ' },
            images: {
              finished_url: '/api/works/w1/versions/1/image.png',
              thumbnail_url: '/api/assets/t1',
              background_url: '/api/assets/b1',
              illustration_url: null,
            },
          }),
        ),
    })

    renderAt('/works/w1/versions/1')

    expect(await screen.findByRole('img', { name: '高札の完成画像' })).toBeInTheDocument()
    expect(screen.getByText('立て札')).toBeInTheDocument()
  })

  it('バージョンを切り替えると、その版の紙面を表示する', async () => {
    const v2 = aVersion({
      number: 2,
      parent_number: 1,
      origin: { kind: 'regeneration', changed_elements: ['headline'], instruction: null },
      images: {
        finished_url: '/api/works/w1/versions/2/image.png',
        thumbnail_url: '/api/assets/t2',
        background_url: '/api/assets/b1',
        illustration_url: '/api/assets/i1',
      },
      versions: twoVersions,
    })
    stubApi({
      'GET /api/works/w1/versions/1': () => Response.json(aVersion({ versions: twoVersions })),
      'GET /api/works/w1/versions/2': () => Response.json(v2),
    })
    const user = renderAt('/works/w1/versions/1')
    await screen.findByRole('img', { name: '黒船来航の完成画像' })

    await user.click(screen.getByRole('link', { name: /第2版/ }))

    expect(await screen.findByRole('img', { name: '黒船来航の完成画像' })).toHaveAttribute(
      'src',
      '/api/works/w1/versions/2/image.png',
    )
    expect(screen.getByRole('link', { name: /第2版/ })).toHaveAttribute('aria-current', 'page')
  })

  it('作品やバージョンがなければ、見つからない旨を表示する', async () => {
    stubApi({
      'GET /api/works/w1/versions/9': () => apiError(404, 'NOT_FOUND', 'バージョンが見つかりません'),
    })

    renderAt('/works/w1/versions/9')

    expect(await screen.findByRole('alert')).toHaveTextContent('作品またはバージョンが見つかりません')
  })

  it('版番号が数字でなければ、取得せずに見つからない旨を表示する', async () => {
    const { fetchMock } = stubApi({})

    renderAt('/works/w1/versions/abc')

    expect(await screen.findByRole('alert')).toHaveTextContent('作品またはバージョンが見つかりません')
    expect(fetchMock).not.toHaveBeenCalled()
  })

  it('取得に失敗したら、サーバーのメッセージを表示する', async () => {
    stubApi({
      'GET /api/works/w1/versions/1': () => apiError(500, 'INTERNAL_ERROR', '予期しないエラーが発生しました'),
    })

    renderAt('/works/w1/versions/1')

    expect(await screen.findByRole('alert')).toHaveTextContent('予期しないエラーが発生しました')
  })

  it('取得中は読み込み中を表示する', () => {
    stubApi({ 'GET /api/works/w1/versions/1': () => new Promise<Response>(() => {}) as never })

    renderAt('/works/w1/versions/1')

    expect(screen.getByText('読み込み中…')).toBeInTheDocument()
  })
})

describe('WorkVersionPage の部分再生成', () => {
  it('媒体に合った部分再生成の操作を表示する', async () => {
    stubApi({ 'GET /api/works/w1/versions/1': () => Response.json(aVersion({ medium: 'tatefuda' })) })

    renderAt('/works/w1/versions/1')

    expect(await screen.findByRole('region', { name: '部分再生成' })).toBeInTheDocument()
    expect(screen.getByRole('radio', { name: '本文' })).toBeInTheDocument()
    expect(screen.queryByRole('radio', { name: '挿絵' })).not.toBeInTheDocument()
  })
})
