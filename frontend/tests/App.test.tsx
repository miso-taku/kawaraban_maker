import { render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter } from 'react-router'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { App } from '../src/App'
import { AppProviders } from '../src/AppProviders'
import { aCommentary, aVersion, aWorkSummary } from './builders'
import { stubApi } from './stubApi'

function renderAt(path: string) {
  return render(
    <AppProviders>
      <MemoryRouter initialEntries={[path]}>
        <App />
      </MemoryRouter>
    </AppProviders>,
  )
}

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('App', () => {
  it('ヘッダーにアプリ名が表示される', () => {
    stubApi({ 'GET /api/generation-jobs/active': () => Response.json({ job: null }) })

    renderAt('/')

    expect(screen.getByRole('banner')).toHaveTextContent('時空報知堂')
  })

  it('/works では生成履歴画面が表示される', async () => {
    stubApi({ 'GET /api/works': () => Response.json({ items: [aWorkSummary()] }) })

    renderAt('/works')

    expect(screen.getByRole('heading', { level: 1, name: '生成履歴' })).toBeInTheDocument()
    expect(await screen.findByRole('link', { name: '黒船来航（ペリー来航）を開く' })).toHaveAttribute('href', '/works/w1/versions/2')
  })

  it('/works/:workId/versions/:number/commentary では歴史解説画面が表示される', async () => {
    stubApi({
      'GET /api/works/w1/versions/2/commentary': () => Response.json(aCommentary()),
    })

    renderAt('/works/w1/versions/2/commentary')

    expect(screen.getByRole('heading', { level: 1, name: '解説' })).toBeInTheDocument()
    expect(await screen.findByText('相模国浦賀沖')).toBeInTheDocument()
  })

  it('/ では新規生成画面の入力フォームが表示される', async () => {
    stubApi({ 'GET /api/generation-jobs/active': () => Response.json({ job: null }) })

    renderAt('/')

    expect(screen.getByRole('heading', { level: 1, name: '新規生成' })).toBeInTheDocument()
    await waitFor(() => expect(screen.getByLabelText('出来事')).toBeEnabled())
  })

  it('/works/:workId/versions/:number では紙面画面が表示される', async () => {
    stubApi({
      'GET /api/works/w1/versions/2': () => Response.json(aVersion({ number: 2 })),
    })

    renderAt('/works/w1/versions/2')

    expect(screen.getByRole('heading', { level: 1, name: '紙面' })).toBeInTheDocument()
    expect(await screen.findByRole('img', { name: '黒船来航の完成画像' })).toBeInTheDocument()
  })

  it('存在しないパスでは見つからない旨を表示する', () => {
    renderAt('/nowhere')

    expect(screen.getByRole('heading', { level: 1, name: 'ページが見つかりません' })).toBeInTheDocument()
  })
})
