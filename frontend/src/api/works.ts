import type { components } from './schema'
import { requestJson } from './client'

export type WorkVersion = components['schemas']['WorkVersionResponse']
export type VersionRef = components['schemas']['VersionRefResponse']
export type WorkSummary = components['schemas']['WorkSummaryResponse']
export type Commentary = components['schemas']['CommentaryResponse']
export type Claim = components['schemas']['ClaimResponse']
export type Source = components['schemas']['SourceResponse']

/** バージョンの内容を取得する。 */
export function getWorkVersion(workId: string, number: number): Promise<WorkVersion> {
  return requestJson<WorkVersion>(`/api/works/${encodeURIComponent(workId)}/versions/${number}`)
}

/** 作品の一覧を取得する（新しい順）。 */
export async function listWorks(): Promise<WorkSummary[]> {
  const body = await requestJson<components['schemas']['WorkListResponse']>('/api/works')
  return body.items
}

/** バージョンの歴史解説を取得する。 */
export function getCommentary(workId: string, number: number): Promise<Commentary> {
  return requestJson<Commentary>(
    `/api/works/${encodeURIComponent(workId)}/versions/${number}/commentary`,
  )
}

export type RegenerationRequest = components['schemas']['RegenerationBody']
export type JobAccepted = components['schemas']['JobAcceptedResponse']

/** 部分再生成を開始する（202）。進捗は生成ジョブAPIで確認する。 */
export function startRegeneration(
  workId: string,
  number: number,
  request: RegenerationRequest,
): Promise<JobAccepted> {
  return requestJson<JobAccepted>(
    `/api/works/${encodeURIComponent(workId)}/versions/${number}/regenerations`,
    { method: 'POST', body: request },
  )
}

export type EditRequest = components['schemas']['EditBody']

/** 手動編集する（201）。変更する項目だけを送る。新しいバージョンの内容を返す。 */
export function editVersion(
  workId: string,
  number: number,
  request: EditRequest,
): Promise<WorkVersion> {
  return requestJson<WorkVersion>(
    `/api/works/${encodeURIComponent(workId)}/versions/${number}/edits`,
    { method: 'POST', body: request },
  )
}
