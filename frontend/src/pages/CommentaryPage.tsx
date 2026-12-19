import { Link, useParams } from 'react-router'

import { ApiError } from '../api/client'
import type { Commentary } from '../api/works'
import { ClaimList } from '../components/ClaimList'
import { SourceList } from '../components/SourceList'
import { useCommentary } from '../hooks/useCommentary'
import { parseVersionNumber } from '../routes/versionNumber'

const NOT_FOUND_MESSAGE = '作品またはバージョンが見つかりません'
/** 常に表示する注意書き（FR-210, FR-503）。API応答の有無に依らない。 */
const DISCLAIMER = 'この作品は史実に基づいてAIが創作したものです。実在の史料ではありません'

/** UI-03 歴史解説画面. 閲覧中のバージョンに対応した解説と、史実・推察・創作の区別、参考資料を表示する. */
export function CommentaryPage() {
  const { workId = '', number: numberText } = useParams()
  const number = parseVersionNumber(numberText)
  return (
    <>
      <h1>解説</h1>
      <p className="disclaimer">{DISCLAIMER}</p>
      {number === null ? (
        <p role="alert">{NOT_FOUND_MESSAGE}</p>
      ) : (
        <CommentaryView workId={workId} number={number} />
      )}
    </>
  )
}

function CommentaryView({ workId, number }: { workId: string; number: number }) {
  const commentary = useCommentary(workId, number)

  if (commentary.isPending) return <p>読み込み中…</p>
  if (commentary.isError) {
    const { error } = commentary
    const notFound = error instanceof ApiError && error.status === 404
    const message = error instanceof ApiError ? error.message : '読み込めませんでした'
    return <p role="alert">{notFound ? NOT_FOUND_MESSAGE : message}</p>
  }
  return (
    <>
      <p>
        <Link to={`/works/${encodeURIComponent(workId)}/versions/${number}`}>紙面へ戻る</Link>
      </p>
      <CommentaryBody commentary={commentary.data} />
    </>
  )
}

function CommentaryBody({ commentary }: { commentary: Commentary }) {
  const { reporting_point: point } = commentary
  const sourceTitles = new Map(commentary.sources.map((source) => [source.id, source.title]))
  return (
    <>
      <section>
        <h2>出来事</h2>
        <dl className="work-meta">
          <dt>正式名称</dt>
          <dd>{commentary.official_name}</dd>
          <dt>発生場所</dt>
          <dd>{commentary.location}</dd>
          <dt>概要</dt>
          <dd>{commentary.summary}</dd>
          <dt>時代背景</dt>
          <dd>{commentary.background}</dd>
        </dl>
      </section>
      <section>
        <h2>報道時点</h2>
        <dl className="work-meta">
          <dt>日付</dt>
          <dd>{point.date_text}</dd>
          <dt>場所</dt>
          <dd>{point.place}</dd>
          <dt>選定理由</dt>
          <dd>{point.selection_reason}</dd>
        </dl>
      </section>
      <section>
        <h2>不確実性</h2>
        {commentary.uncertainties.length === 0 ? (
          <p>特記事項なし</p>
        ) : (
          <ul>
            {commentary.uncertainties.map((text, index) => (
              <li key={`${index}-${text}`}>{text}</li>
            ))}
          </ul>
        )}
      </section>
      <section>
        <h2>史実・推察・創作の区別</h2>
        <ClaimList claims={commentary.claims} sources={commentary.sources} />
      </section>
      <section>
        <h2>参考資料</h2>
        <SourceList sources={commentary.sources} />
      </section>
      {commentary.later_developments.length > 0 && (
        <section>
          <h2>後世の情報</h2>
          <ul aria-label="後世の情報">
            {commentary.later_developments.map((development, index) => (
              <li key={index}>
                {development.date_text && <strong>{development.date_text}</strong>}
                <p>{development.description}</p>
                {development.sources.flatMap((id) => {
                  const title = sourceTitles.get(id)
                  return title === undefined ? [] : [<a key={id} href={`#source-${id}`}>{title}</a>]
                })}
              </li>
            ))}
          </ul>
        </section>
      )}
      <p>歴史考証: {commentary.review.performed ? '実施済み' : '未実施'}</p>
    </>
  )
}
