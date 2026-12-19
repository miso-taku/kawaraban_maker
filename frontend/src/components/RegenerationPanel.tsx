import { useMutation } from '@tanstack/react-query'
import { useEffect, useState, type FormEvent } from 'react'
import { Link, useNavigate } from 'react-router'

import { ApiError } from '../api/client'
import { startRegeneration } from '../api/works'
import { POLL_INTERVAL_MS, useGenerationJob } from '../hooks/useGenerationJob'
import { elementLabel } from '../labels/elements'
import { regenerableElements } from '../labels/mediums'
import { GenerationProgress } from './GenerationProgress'

/** 追加指示の長さの上限（サーバーの検証と同じ）。 */
export const INSTRUCTION_MAX_LENGTH = 500

interface Props {
  workId: string
  number: number
  medium: string
  pollIntervalMs?: number
}

function errorMessage(error: unknown): string {
  if (error instanceof ApiError) {
    const detail = error.fieldErrors.map((e) => e.message).join(' ')
    return detail || error.message
  }
  return '予期しないエラーが発生しました'
}

/** 部分再生成. 対象の構成要素と追加指示を選んで再生成し、進捗を表示して、完了したら新しい版へ移る. */
export function RegenerationPanel({
  workId,
  number,
  medium,
  pollIntervalMs = POLL_INTERVAL_MS,
}: Props) {
  const navigate = useNavigate()
  const [element, setElement] = useState<string | null>(null)
  const [instruction, setInstruction] = useState('')
  const [jobId, setJobId] = useState<string | null>(null)

  const start = useMutation({
    mutationFn: () => {
      const text = instruction.trim()
      return startRegeneration(workId, number, {
        element: element as string,
        ...(text === '' ? {} : { instruction: text }),
      })
    },
    onSuccess: (accepted) => setJobId(accepted.job_id),
  })

  const job = useGenerationJob(jobId, pollIntervalMs)
  const result = job.data?.status === 'succeeded' ? job.data.result : null
  useEffect(() => {
    if (result) {
      navigate(`/works/${encodeURIComponent(result.work_id)}/versions/${result.version_number}`)
    }
  }, [result, navigate])

  const running = jobId !== null && !(job.data?.status === 'failed' || job.data?.status === 'cancelled')
  const busy = start.isPending || running
  const failed = job.data?.status === 'failed' || job.data?.status === 'cancelled' || job.isError

  function handleSubmit(event: FormEvent) {
    event.preventDefault()
    if (element === null || busy) return
    start.mutate()
  }

  function close() {
    setJobId(null)
    setElement(null)
    start.reset()
  }

  return (
    <section aria-label="部分再生成">
      <h2>部分再生成</h2>
      <form onSubmit={handleSubmit} className="regeneration-form">
        <fieldset disabled={busy}>
          <legend>作り直す部分</legend>
          {regenerableElements(medium).map((value) => (
            <label key={value}>
              <input
                type="radio"
                name="element"
                value={value}
                checked={element === value}
                onChange={() => setElement(value)}
              />
              {elementLabel(value)}
            </label>
          ))}
        </fieldset>
        <label>
          追加指示
          <textarea
            value={instruction}
            maxLength={INSTRUCTION_MAX_LENGTH}
            disabled={busy}
            onChange={(e) => setInstruction(e.target.value)}
          />
        </label>
        <button type="submit" disabled={element === null || busy}>
          再生成
        </button>
      </form>
      {start.isError && <p role="alert">{errorMessage(start.error)}</p>}
      {jobId !== null && !job.data && !job.isError && <p>状況を確認しています…</p>}
      {job.data && <GenerationProgress job={job.data} />}
      {job.isError && (
        <p role="alert">
          {job.error instanceof ApiError ? job.error.message : 'ジョブの状態を取得できませんでした'}
        </p>
      )}
      {result && (
        <p role="status">
          <Link to={`/works/${encodeURIComponent(result.work_id)}/versions/${result.version_number}`}>
            新しい版を見る
          </Link>
        </p>
      )}
      {failed && (
        <button type="button" onClick={close}>
          閉じる
        </button>
      )}
    </section>
  )
}
