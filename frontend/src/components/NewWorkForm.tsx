import { useId, useState, type FormEvent } from 'react'

import type { FieldError } from '../api/client'
import { MEDIUM_OPTIONS } from '../labels/mediums'

export const DEFAULT_PUBLISHER = '時空報知堂'
export const EVENT_MAX_LENGTH = 200

export interface NewWorkInput {
  event: string
  publisher: string | undefined
  medium: string
}

export interface NewWorkFormValues {
  event: string
  publisher: string
  medium: string
}

interface Props {
  disabled: boolean
  fieldErrors: FieldError[]
  onSubmit: (input: NewWorkInput) => void
  initialValues?: NewWorkFormValues
}

const DEFAULT_VALUES: NewWorkFormValues = {
  event: '',
  publisher: DEFAULT_PUBLISHER,
  medium: 'kawaraban',
}

function errorsFor(errors: FieldError[], field: string): FieldError[] {
  return errors.filter((error) => error.field === field)
}

/** UI-01 の入力フォーム。入力の正しさの判断はサーバー（400）に任せ、空の入力だけ抑止する。 */
export function NewWorkForm({ disabled, fieldErrors, onSubmit, initialValues }: Props) {
  const [values, setValues] = useState(initialValues ?? DEFAULT_VALUES)
  const eventErrorId = useId()
  const canSubmit = !disabled && values.event.trim() !== ''

  function handleSubmit(event: FormEvent) {
    event.preventDefault()
    if (!canSubmit) return
    const publisher = values.publisher.trim()
    onSubmit({
      event: values.event.trim(),
      publisher: publisher === '' ? undefined : publisher,
      medium: values.medium,
    })
  }

  const eventErrors = errorsFor(fieldErrors, 'event')
  return (
    <form onSubmit={handleSubmit} className="new-work-form">
      <div>
        <label>
          出来事
          <input
            type="text"
            value={values.event}
            maxLength={EVENT_MAX_LENGTH}
            disabled={disabled}
            aria-describedby={eventErrors.length > 0 ? eventErrorId : undefined}
            onChange={(e) => setValues({ ...values, event: e.target.value })}
          />
        </label>
        {eventErrors.length > 0 && (
          <p id={eventErrorId} className="field-error">
            {eventErrors.map((error) => error.message).join(' ')}
          </p>
        )}
      </div>
      <div>
        <label>
          発行元
          <input
            type="text"
            value={values.publisher}
            disabled={disabled}
            onChange={(e) => setValues({ ...values, publisher: e.target.value })}
          />
        </label>
        {errorsFor(fieldErrors, 'publisher').map((error) => (
          <p key={error.message} className="field-error">
            {error.message}
          </p>
        ))}
      </div>
      <fieldset disabled={disabled}>
        <legend>媒体</legend>
        {MEDIUM_OPTIONS.map((option) => (
          <label key={option.value}>
            <input
              type="radio"
              name="medium"
              value={option.value}
              checked={values.medium === option.value}
              onChange={() => setValues({ ...values, medium: option.value })}
            />
            {option.label}
          </label>
        ))}
        {errorsFor(fieldErrors, 'medium').map((error) => (
          <p key={error.message} className="field-error">
            {error.message}
          </p>
        ))}
      </fieldset>
      <button type="submit" disabled={!canSubmit}>
        生成
      </button>
    </form>
  )
}
