import { useMutation, useQuery } from '@tanstack/react-query'
import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router'

import { ApiError, type FieldError } from '../api/client'
import { createGenerationJob, getActiveGenerationJob } from '../api/generationJobs'
import { GenerationProgress } from '../components/GenerationProgress'
import { NewWorkForm, type NewWorkInput } from '../components/NewWorkForm'
import { POLL_INTERVAL_MS, useGenerationJob } from '../hooks/useGenerationJob'

/** フォームに入力欄がある項目。 */
const FORM_FIELDS = ['event', 'publisher', 'medium']

/** 開始の失敗を、入力欄ごとのエラーと、画面に出す案内に分ける. 入力欄のない項目のエラーは案内に出す. */
function describeStartError(error: unknown): { fieldErrors: FieldError[]; notice: string | null } {
  if (!(error instanceof ApiError)) {
    return { fieldErrors: [], notice: '予期しないエラーが発生しました' }
  }
  const fieldErrors = error.fieldErrors.filter((e) => FORM_FIELDS.includes(e.field))
  const others = error.fieldErrors.filter((e) => !FORM_FIELDS.includes(e.field))
  if (error.status === 400 && others.length > 0) {
    return { fieldErrors, notice: others.map((e) => e.message).join(' ') }
  }
  return { fieldErrors, notice: fieldErrors.length > 0 ? null : error.message }
}

/** UI-01 新規生成画面. 入力 → 生成中（進捗）→ 完了で紙面へ / 失敗で入力に戻る. */
export function NewWorkPage({ pollIntervalMs = POLL_INTERVAL_MS }: { pollIntervalMs?: number }) {
  const navigate = useNavigate()
  // 利用者が選んだジョブ。undefined のあいだは、進行中のジョブ（再読み込みからの復帰）に従う
  const [chosenJobId, setChosenJobId] = useState<string | null | undefined>(undefined)
  const [fieldErrors, setFieldErrors] = useState<FieldError[]>([])
  const [notice, setNotice] = useState<string | null>(null)

  // 再読み込みしたとき、進行中のジョブの進捗に戻る
  const active = useQuery({
    queryKey: ['active-generation-job'],
    queryFn: getActiveGenerationJob,
    // 画面に戻るたびに取り直す（終わったジョブの結果を残さない）。フォーカスでも取り直さない
    gcTime: 0,
    refetchOnWindowFocus: false,
    retry: false,
  })
  const jobId = chosenJobId !== undefined ? chosenJobId : (active.data?.job?.job_id ?? null)

  const start = useMutation({
    mutationFn: (input: NewWorkInput) => createGenerationJob(input),
    onSuccess: (accepted) => setChosenJobId(accepted.job_id),
    onError: (error) => {
      const described = describeStartError(error)
      setFieldErrors(described.fieldErrors)
      setNotice(described.notice)
    },
  })

  const job = useGenerationJob(jobId, pollIntervalMs)
  const result = job.data?.status === 'succeeded' ? job.data.result : null
  useEffect(() => {
    if (result) {
      navigate(`/works/${encodeURIComponent(result.work_id)}/versions/${result.version_number}`, {
        replace: true,
      })
    }
  }, [result, navigate])

  function handleSubmit(input: NewWorkInput) {
    setFieldErrors([])
    setNotice(null)
    start.mutate(input)
  }

  function backToInput() {
    setChosenJobId(null)
  }

  const finishedWithoutResult = job.data?.status === 'succeeded' && !job.data.result
  const canFixInput = job.data?.status === 'failed' || job.data?.status === 'cancelled' || job.isError

  return (
    <>
      <h1>新規生成</h1>
      <NewWorkForm
        disabled={active.isPending || start.isPending || jobId !== null}
        fieldErrors={fieldErrors}
        onSubmit={handleSubmit}
      />
      {notice && <p role="alert">{notice}</p>}
      {jobId !== null && !job.data && !job.isError && <p>状況を確認しています…</p>}
      {job.data && <GenerationProgress job={job.data} />}
      {job.isError && (
        <p role="alert">
          {job.error instanceof ApiError ? job.error.message : 'ジョブの状態を取得できませんでした'}
        </p>
      )}
      {finishedWithoutResult && <p role="alert">生成は完了しましたが、作品が見つかりません。</p>}
      {(canFixInput || finishedWithoutResult) && (
        <button type="button" onClick={backToInput}>
          入力を直す
        </button>
      )}
    </>
  )
}
