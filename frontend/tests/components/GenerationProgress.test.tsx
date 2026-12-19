import { render, screen, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { GenerationProgress } from '../../src/components/GenerationProgress'
import { aJob } from '../builders'

function stepItem(name: string) {
  return within(screen.getByRole('list', { name: '生成の進捗' })).getByText(name).closest('li')!
}

describe('GenerationProgress', () => {
  it('完了済み・実行中・待機中の工程を区別して表示する', () => {
    render(
      <GenerationProgress
        job={aJob({ current_step: 'writing', completed_steps: ['researching', 'planning'] })}
      />,
    )

    expect(stepItem('歴史調査中')).toHaveTextContent('完了')
    expect(stepItem('編集方針を決定中')).toHaveTextContent('完了')
    expect(stepItem('記事を執筆中')).toHaveAttribute('aria-current', 'step')
    expect(stepItem('記事を執筆中')).toHaveTextContent('実行中')
    expect(stepItem('組版中')).toHaveTextContent('待機中')
    expect(stepItem('組版中')).not.toHaveAttribute('aria-current')
  })

  it('受付済みで工程が始まっていなければ、すべて待機中で受付済みを示す', () => {
    render(<GenerationProgress job={aJob({ status: 'queued', current_step: null })} />)

    expect(screen.getByText('受付済み。まもなく開始します')).toBeInTheDocument()
    expect(stepItem('歴史調査中')).toHaveTextContent('待機中')
  })

  it('考証で修正した回数を表示する', () => {
    render(
      <GenerationProgress
        job={aJob({
          current_step: 'reviewing',
          completed_steps: ['researching', 'planning', 'writing', 'illustrating'],
          revision_count: 1,
        })}
      />,
    )

    expect(stepItem('歴史考証中（修正 1 回目）')).toHaveAttribute('aria-current', 'step')
  })

  it('修正の工程では考証の行を実行中にして修正回数を示す', () => {
    render(
      <GenerationProgress
        job={aJob({
          current_step: 'revising',
          completed_steps: ['researching', 'planning', 'writing', 'illustrating', 'reviewing'],
          revision_count: 2,
        })}
      />,
    )

    expect(stepItem('歴史考証中（修正 2 回目）')).toHaveAttribute('aria-current', 'step')
  })

  it('失敗した工程と理由を表示する', () => {
    render(
      <GenerationProgress
        job={aJob({
          status: 'failed',
          current_step: 'researching',
          failure: { step: 'researching', message: '出来事を特定できませんでした', retryable: false },
        })}
      />,
    )

    const alert = screen.getByRole('alert')
    expect(alert).toHaveTextContent('生成に失敗しました')
    expect(alert).toHaveTextContent('歴史調査中')
    expect(alert).toHaveTextContent('出来事を特定できませんでした')
    expect(alert).toHaveTextContent('入力を見直してください')
  })

  it('再試行できる失敗は、もう一度生成するよう案内する', () => {
    render(
      <GenerationProgress
        job={aJob({
          status: 'failed',
          failure: { step: 'typesetting', message: '完成画像を作れませんでした', retryable: true },
        })}
      />,
    )

    expect(screen.getByRole('alert')).toHaveTextContent('もう一度生成してください')
  })

  it('失敗した工程が不明でも理由を表示する', () => {
    render(
      <GenerationProgress
        job={aJob({
          status: 'failed',
          failure: { step: null, message: 'アプリが終了しました', retryable: true },
        })}
      />,
    )

    expect(screen.getByRole('alert')).toHaveTextContent('アプリが終了しました')
  })

  it('キャンセルされたジョブは実行中の行を作らず、キャンセル済みを示す', () => {
    render(
      <GenerationProgress
        job={aJob({ status: 'cancelled', current_step: 'writing', completed_steps: ['researching'] })}
      />,
    )

    expect(screen.getByText('キャンセルされました')).toBeInTheDocument()
    expect(stepItem('記事を執筆中')).not.toHaveTextContent('実行中')
    expect(stepItem('記事を執筆中')).not.toHaveAttribute('aria-current')
  })

  it('失敗した工程の行は、失敗の理由にある工程で決める', () => {
    render(
      <GenerationProgress
        job={aJob({
          status: 'failed',
          current_step: 'saving',
          failure: { step: 'typesetting', message: '完成画像を作れませんでした', retryable: true },
        })}
      />,
    )

    expect(stepItem('組版中')).toHaveTextContent('失敗')
    expect(stepItem('保存中')).not.toHaveTextContent('失敗')
  })
})
