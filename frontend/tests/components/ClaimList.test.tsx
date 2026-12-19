import { render, screen, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { ClaimList } from '../../src/components/ClaimList'
import { aCommentary } from '../builders'

const { claims, sources } = aCommentary()

describe('ClaimList', () => {
  it('記述ごとに史実・推察・創作のラベルと対象の構成要素を表示する', () => {
    render(<ClaimList claims={claims} sources={sources} />)

    const items = screen.getAllByRole('listitem')
    expect(items).toHaveLength(3)
    expect(items[0]).toHaveAttribute('data-kind', 'fact')
    expect(within(items[0]!).getByText('史実')).toBeInTheDocument()
    expect(within(items[0]!).getByText(/見出し/)).toBeInTheDocument()
    expect(within(items[0]!).getByText('浦賀沖に異国船が現れた')).toBeInTheDocument()
    expect(within(items[1]!).getByText('推察')).toBeInTheDocument()
    expect(within(items[2]!).getByText('創作')).toBeInTheDocument()
  })

  it('注記を表示する', () => {
    render(<ClaimList claims={claims} sources={sources} />)

    expect(screen.getByText('当時の記録から推測')).toBeInTheDocument()
    expect(screen.getByText('読み物としての脚色')).toBeInTheDocument()
  })

  it('史実には根拠資料の題名を示し、参考資料一覧へのページ内リンクにする', () => {
    render(<ClaimList claims={claims} sources={sources} />)

    const link = screen.getByRole('link', { name: '浦賀奉行所の記録' })
    expect(link).toHaveAttribute('href', '#source-s1')
  })

  it('解決できない資料IDは表示しない', () => {
    const claim = { ...claims[0]!, sources: ['s1', 'unknown'] }

    render(<ClaimList claims={[claim]} sources={sources} />)

    expect(screen.getAllByRole('link')).toHaveLength(1)
  })

  it('史実で根拠資料が解決できないときは「根拠資料なし」と表示する', () => {
    const claim = { ...claims[0]!, sources: ['unknown'] }

    render(<ClaimList claims={[claim]} sources={sources} />)

    expect(screen.getByText('根拠資料なし')).toBeInTheDocument()
  })

  it('推察・創作は根拠資料がなくても「根拠資料なし」とは表示しない', () => {
    render(<ClaimList claims={claims.slice(1)} sources={sources} />)

    expect(screen.queryByText('根拠資料なし')).not.toBeInTheDocument()
  })

  it('記述がなければ、その旨を表示する', () => {
    render(<ClaimList claims={[]} sources={sources} />)

    expect(screen.getByText('記述の区別はありません')).toBeInTheDocument()
  })
})
