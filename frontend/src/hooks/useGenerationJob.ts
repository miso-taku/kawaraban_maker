import { useQuery } from '@tanstack/react-query'

import { getGenerationJob } from '../api/generationJobs'

/** ジョブの状態を取得する間隔（functional-design.md 7.3節）。 */
export const POLL_INTERVAL_MS = 1000

const FINISHED_STATUSES = ['succeeded', 'failed', 'cancelled']

/** ジョブが終了した（完了・失敗・キャンセル済み）か。 */
export function isJobFinished(status: string | undefined): boolean {
  return status !== undefined && FINISHED_STATUSES.includes(status)
}

/** 生成ジョブの状態をポーリングで取得する。終了状態になったら止める。 */
export function useGenerationJob(jobId: string | null, intervalMs: number = POLL_INTERVAL_MS) {
  return useQuery({
    queryKey: ['generation-job', jobId],
    queryFn: () => getGenerationJob(jobId as string),
    enabled: jobId !== null,
    // 終了状態か、取得に失敗したら止める（失敗したまま毎秒取り続けない）
    refetchInterval: (query) =>
      query.state.status === 'error' || isJobFinished(query.state.data?.status) ? false : intervalMs,
  })
}
