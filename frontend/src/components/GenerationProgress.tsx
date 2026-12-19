import type { Job } from '../api/generationJobs'
import { JOB_STEP_ORDER, jobStepLabel } from '../labels/jobSteps'

type StepState = 'done' | 'current' | 'failed' | 'pending'

const STATE_TEXT: Record<StepState, string> = {
  done: '完了',
  current: '実行中',
  failed: '失敗',
  pending: '待機中',
}

/** 修正の工程は、考証の行に修正回数を添えて表す。 */
function rowOf(step: string | null): string | null {
  return step === 'revising' ? 'reviewing' : step
}

/** 強調する行. 失敗は失敗の理由の工程、キャンセル済みは強調しない. */
function displayedStep(job: Job): string | null {
  if (job.status === 'cancelled') return null
  if (job.status === 'failed') return rowOf(job.failure?.step ?? job.current_step)
  return rowOf(job.current_step)
}

function stepLabel(step: string, job: Job): string {
  const isReview = step === 'reviewing'
  const revising = job.current_step === 'reviewing' || job.current_step === 'revising'
  if (isReview && revising && job.revision_count > 0) {
    return `${jobStepLabel(step)}（修正 ${job.revision_count} 回目）`
  }
  return jobStepLabel(step)
}

function stepState(step: string, job: Job): StepState {
  if (step === displayedStep(job)) {
    return job.status === 'failed' ? 'failed' : 'current'
  }
  return job.completed_steps.includes(step) ? 'done' : 'pending'
}

function failureHint(retryable: boolean): string {
  return retryable ? '時間をおいて、もう一度生成してください。' : '入力を見直してください。'
}

/** 生成ジョブの工程ごとの進捗と、失敗の理由を表示する。 */
export function GenerationProgress({ job }: { job: Job }) {
  return (
    <section aria-label="生成の状況">
      {job.status === 'queued' && <p role="status">受付済み。まもなく開始します</p>}
      {job.status === 'cancelled' && <p role="status">キャンセルされました</p>}
      <ol aria-label="生成の進捗" className="progress-steps">
        {JOB_STEP_ORDER.map((step) => {
          const state = stepState(step, job)
          return (
            <li
              key={step}
              data-state={state}
              aria-current={state === 'current' ? 'step' : undefined}
            >
              <span>{stepLabel(step, job)}</span> <span className="step-state">{STATE_TEXT[state]}</span>
            </li>
          )
        })}
      </ol>
      {job.failure && (
        <div role="alert" className="failure">
          <p>
            <strong>生成に失敗しました</strong>
            {job.failure.step && `（${jobStepLabel(job.failure.step)}）`}
          </p>
          <p>{job.failure.message}</p>
          <p>{failureHint(job.failure.retryable)}</p>
        </div>
      )}
    </section>
  )
}
