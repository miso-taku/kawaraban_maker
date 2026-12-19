import { render, screen, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import type { Source } from '../../src/api/works'
import { SourceList } from '../../src/components/SourceList'

function aSource(overrides: Partial<Source> = {}): Source {
  return {
    id: 's1',
    title: '浦賀奉行所の記録',
    origin: 'web',
    url: 'https://example.com/uraga',
    retrieved_at: '2026-12-20T09:00:00+09:00',
    excerpt: '六月三日、浦賀沖に黒船四隻あらわる',
    ...overrides,
  }
}

describe('SourceList', () => {
  it('題名・出典・抜粋・取得日時を表示する', () => {
    render(<SourceList sources={[aSource()]} />)

    const item = screen.getByRole('listitem')
    expect(within(item).getByText('浦賀奉行所の記録')).toBeInTheDocument()
    expect(within(item).getByText(/web/)).toBeInTheDocument()
    expect(within(item).getByText('六月三日、浦賀沖に黒船四隻あらわる')).toBeInTheDocument()
    expect(item.querySelector('time')).toHaveAttribute('datetime', '2026-12-20T09:00:00+09:00')
  })

  it.each(['https://example.com/a', 'http://example.com/a', 'HTTPS://EXAMPLE.COM/a'])(
    '%s は新しいタブで開けるリンクにする',
    (url) => {
      render(<SourceList sources={[aSource({ url })]} />)

      const link = screen.getByRole('link', { name: /example\.com/i })
      expect(link).toHaveAttribute('target', '_blank')
      expect(link).toHaveAttribute('rel', 'noopener noreferrer')
    },
  )

  it.each(['javascript:alert(1)', 'data:text/html,x', 'not a url', 'ftp://example.com/a'])(
    '%s はリンクにせず文字で表示する',
    (url) => {
      render(<SourceList sources={[aSource({ url })]} />)

      expect(screen.queryByRole('link')).not.toBeInTheDocument()
      expect(screen.getByText(url)).toBeInTheDocument()
    },
  )

  it('URLがなければリンクも文字も出さない', () => {
    render(<SourceList sources={[aSource({ url: null })]} />)

    expect(screen.queryByRole('link')).not.toBeInTheDocument()
  })

  it('資料がなければ、その旨を表示する', () => {
    render(<SourceList sources={[]} />)

    expect(screen.getByText('参考資料はありません')).toBeInTheDocument()
  })
})
