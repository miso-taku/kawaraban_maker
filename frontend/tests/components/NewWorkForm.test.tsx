import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'

import { NewWorkForm } from '../../src/components/NewWorkForm'

function renderForm(props: Partial<React.ComponentProps<typeof NewWorkForm>> = {}) {
  const onSubmit = vi.fn()
  render(<NewWorkForm disabled={false} fieldErrors={[]} onSubmit={onSubmit} {...props} />)
  return { onSubmit, user: userEvent.setup() }
}

describe('NewWorkForm', () => {
  it('発行元は時空報知堂、媒体は瓦版が初期値', () => {
    renderForm()

    expect(screen.getByLabelText('発行元')).toHaveValue('時空報知堂')
    expect(screen.getByRole('radio', { name: '瓦版' })).toBeChecked()
    expect(screen.getByRole('radio', { name: '立て札' })).not.toBeChecked()
  })

  it('出来事が空白だけのあいだは生成できない', async () => {
    const { user } = renderForm()
    const button = screen.getByRole('button', { name: '生成' })
    expect(button).toBeDisabled()

    await user.type(screen.getByLabelText('出来事'), '   ')
    expect(button).toBeDisabled()

    await user.type(screen.getByLabelText('出来事'), '黒船来航')
    expect(button).toBeEnabled()
  })

  it('出来事は200文字までに制限する', () => {
    renderForm()

    expect(screen.getByLabelText('出来事')).toHaveAttribute('maxlength', '200')
  })

  it('入力した内容で送信する（前後の空白は除く）', async () => {
    const { onSubmit, user } = renderForm()

    await user.type(screen.getByLabelText('出来事'), ' 桜田門外の変 ')
    await user.clear(screen.getByLabelText('発行元'))
    await user.type(screen.getByLabelText('発行元'), '江戸瓦版屋')
    await user.click(screen.getByRole('radio', { name: '立て札' }))
    await user.click(screen.getByRole('button', { name: '生成' }))

    expect(onSubmit).toHaveBeenCalledWith({
      event: '桜田門外の変',
      publisher: '江戸瓦版屋',
      medium: 'tatefuda',
    })
  })

  it('発行元を空にしたときは送らず、初期値に任せる', async () => {
    const { onSubmit, user } = renderForm()

    await user.type(screen.getByLabelText('出来事'), '黒船来航')
    await user.clear(screen.getByLabelText('発行元'))
    await user.click(screen.getByRole('button', { name: '生成' }))

    expect(onSubmit).toHaveBeenCalledWith({
      event: '黒船来航',
      publisher: undefined,
      medium: 'kawaraban',
    })
  })

  it('生成中は入力も生成ボタンも操作できない', () => {
    renderForm({ disabled: true })

    expect(screen.getByLabelText('出来事')).toBeDisabled()
    expect(screen.getByLabelText('発行元')).toBeDisabled()
    expect(screen.getByRole('radio', { name: '瓦版' })).toBeDisabled()
    expect(screen.getByRole('button', { name: '生成' })).toBeDisabled()
  })

  it('サーバーの入力エラーを項目ごとに表示する', () => {
    renderForm({
      fieldErrors: [
        { field: 'event', message: '出来事は200文字以内で入力してください' },
        { field: 'medium', message: '媒体が正しくありません' },
      ],
    })

    expect(screen.getByLabelText('出来事')).toHaveAccessibleDescription(
      '出来事は200文字以内で入力してください',
    )
    expect(screen.getByText('媒体が正しくありません')).toBeInTheDocument()
  })

  it('初期値を指定すると、入力を保持したままフォームに戻れる', () => {
    renderForm({ initialValues: { event: '黒船来航', publisher: '江戸瓦版屋', medium: 'tatefuda' } })

    expect(screen.getByLabelText('出来事')).toHaveValue('黒船来航')
    expect(screen.getByLabelText('発行元')).toHaveValue('江戸瓦版屋')
    expect(screen.getByRole('radio', { name: '立て札' })).toBeChecked()
  })
})
