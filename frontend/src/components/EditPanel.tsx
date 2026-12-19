import { useMutation } from '@tanstack/react-query'
import { useState, type FormEvent } from 'react'
import { useNavigate } from 'react-router'

import { ApiError, type FieldError } from '../api/client'
import { editVersion, type EditRequest, type WorkVersion } from '../api/works'
import { elementLabel } from '../labels/elements'

interface Values {
  title: string
  headline: string
  body: string
  publisher: string
  issue_date_text: string
}

type Field = keyof Values

const FIELD_LABELS: Record<Field, string> = {
  title: '表題',
  headline: '見出し',
  body: '本文',
  publisher: '発行元',
  issue_date_text: '発行日の表記',
}

function initialValues(version: WorkVersion): Values {
  return {
    title: version.article.title,
    headline: version.article.headline ?? '',
    body: version.article.body,
    publisher: version.publisher,
    issue_date_text: version.issue_date.display_text,
  }
}

/** 初期値から変えた項目だけを送る内容にする。 */
function changedFields(initial: Values, current: Values, hasHeadline: boolean): EditRequest {
  const request: EditRequest = {}
  for (const field of Object.keys(FIELD_LABELS) as Field[]) {
    if (field === 'headline' && !hasHeadline) continue
    if (current[field] !== initial[field]) request[field] = current[field]
  }
  return request
}

interface Failure {
  notice: string | null
  fieldErrors: FieldError[]
}

function describeFailure(error: unknown): Failure {
  if (!(error instanceof ApiError)) {
    return { notice: '予期しないエラーが発生しました', fieldErrors: [] }
  }
  const known = error.fieldErrors.filter((e) => e.field in FIELD_LABELS)
  const others = error.fieldErrors.filter((e) => !(e.field in FIELD_LABELS))
  if (error.status === 400 && others.length === 0 && known.length > 0) {
    return { notice: null, fieldErrors: known }
  }
  const detail = others.map((e) => e.message).join(' ')
  return { notice: detail || error.message, fieldErrors: known }
}

/** 手動編集. 表題・見出し・本文・発行元・発行日の表記を書き換え、変更した項目だけを送って新しい版にする. */
export function EditPanel({ version }: { version: WorkVersion }) {
  const navigate = useNavigate()
  const initial = initialValues(version)
  const [values, setValues] = useState(initial)
  const [overflow, setOverflow] = useState<string[]>([])
  const hasHeadline = version.article.headline !== null
  const request = changedFields(initial, values, hasHeadline)
  const changed = Object.keys(request).length > 0

  const save = useMutation({
    mutationFn: () => editVersion(version.work_id, version.number, request),
    onMutate: () => setOverflow([]),
    onSuccess: (created) =>
      navigate(`/works/${encodeURIComponent(created.work_id)}/versions/${created.number}`),
    onError: (error) => {
      if (error instanceof ApiError && error.code === 'LAYOUT_OVERFLOW') {
        setOverflow(error.elements)
      }
    },
  })

  function handleSubmit(event: FormEvent) {
    event.preventDefault()
    if (changed && !save.isPending) save.mutate()
  }

  const failure = save.isError ? describeFailure(save.error) : null
  const text = (field: Field, multiline = false) => {
    const errors = failure?.fieldErrors.filter((e) => e.field === field) ?? []
    const props = {
      value: values[field],
      disabled: save.isPending,
      onChange: (e: { target: { value: string } }) => setValues({ ...values, [field]: e.target.value }),
    }
    return (
      <div>
        <label>
          {FIELD_LABELS[field]}
          {multiline ? <textarea rows={8} {...props} /> : <input type="text" {...props} />}
        </label>
        {errors.map((error) => (
          <p key={error.message} className="field-error">
            {error.message}
          </p>
        ))}
      </div>
    )
  }

  return (
    <section aria-label="手動編集">
      <h2>手動編集</h2>
      <form onSubmit={handleSubmit} className="edit-form">
        {text('title')}
        {hasHeadline && text('headline')}
        {text('body', true)}
        {text('publisher')}
        {text('issue_date_text')}
        <button type="submit" disabled={!changed || save.isPending}>
          編集を保存
        </button>
      </form>
      {failure?.notice && (
        <p role="alert">
          {failure.notice}
          {overflow.length > 0 && `（はみ出した部分: ${overflow.map(elementLabel).join('・')}）`}
        </p>
      )}
    </section>
  )
}
