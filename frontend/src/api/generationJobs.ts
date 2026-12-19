import type { components } from './schema'
import { requestJson } from './client'

export type CreateGenerationJobRequest = components['schemas']['CreateGenerationJobRequest']
export type JobAccepted = components['schemas']['JobAcceptedResponse']
export type Job = components['schemas']['JobResponse']
export type ActiveJob = components['schemas']['ActiveJobResponse']

/** 新規生成を開始する（202）。 */
export function createGenerationJob(request: CreateGenerationJobRequest): Promise<JobAccepted> {
  return requestJson<JobAccepted>('/api/generation-jobs', { method: 'POST', body: request })
}

/** ジョブの状態を取得する。 */
export function getGenerationJob(jobId: string): Promise<Job> {
  return requestJson<Job>(`/api/generation-jobs/${encodeURIComponent(jobId)}`)
}

/** 進行中のジョブを取得する（画面の再読み込み時の復帰用）。 */
export function getActiveGenerationJob(): Promise<ActiveJob> {
  return requestJson<ActiveJob>('/api/generation-jobs/active')
}
