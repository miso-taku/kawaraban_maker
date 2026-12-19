import { render, screen, within } from '@testing-library/react'
import { MemoryRouter } from 'react-router'
import { describe, expect, it } from 'vitest'

import { VersionSelector } from '../../src/components/VersionSelector'

const versions = [
  { number: 1, parent_number: null, origin_kind: 'initial', saved_at: '2026-12-20T10:05:00+09:00' },
  { number: 2, parent_number: 1, origin_kind: 'regeneration', saved_at: '2026-12-20T11:00:00+09:00' },
]

function renderSelector(current = 2) {
  return render(
    <MemoryRouter>
      <VersionSelector workId="w1" currentNumber={current} versions={versions} />
    </MemoryRouter>,
  )
}

describe('VersionSelector', () => {
  it('新しい版から順に、版番号と由来を表示する', () => {
    renderSelector()

    const items = within(screen.getByRole('list', { name: 'バージョン' })).getAllByRole('listitem')
    expect(items[0]).toHaveTextContent('第2版')
    expect(items[0]).toHaveTextContent('部分再生成')
    expect(items[1]).toHaveTextContent('第1版')
    expect(items[1]).toHaveTextContent('新規生成')
  })

  it('各版へのリンクは版番号を含むURL', () => {
    renderSelector()

    expect(screen.getByRole('link', { name: /第1版/ })).toHaveAttribute('href', '/works/w1/versions/1')
  })

  it('表示中の版は現在のページとして示す', () => {
    renderSelector(1)

    expect(screen.getByRole('link', { name: /第1版/ })).toHaveAttribute('aria-current', 'page')
    expect(screen.getByRole('link', { name: /第2版/ })).not.toHaveAttribute('aria-current')
  })
})
