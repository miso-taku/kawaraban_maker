import { Link } from 'react-router'

import type { WorkSummary } from '../api/works'
import { useWorks } from '../hooks/useWorks'
import { mediumLabel } from '../labels/mediums'

/** UI-04 生成履歴画面. 作品をカードで新しい順に並べ、最新バージョンの紙面とPNGへ移れる. */
export function WorkListPage() {
  const works = useWorks()

  if (works.isPending) {
    return (
      <>
        <h1>生成履歴</h1>
        <p>読み込み中…</p>
      </>
    )
  }
  if (works.isError) {
    return (
      <>
        <h1>生成履歴</h1>
        <p role="alert">{works.error.message}</p>
      </>
    )
  }
  if (works.data.length === 0) {
    return (
      <>
        <h1>生成履歴</h1>
        <p>まだ作品がありません</p>
        <p>
          <Link to="/">新規生成</Link>から作品を作れます。
        </p>
      </>
    )
  }
  return (
    <>
      <h1>生成履歴</h1>
      <ul aria-label="作品一覧" className="work-cards">
        {works.data.map((work) => (
          <WorkCard key={work.work_id} work={work} />
        ))}
      </ul>
    </>
  )
}

function WorkCard({ work }: { work: WorkSummary }) {
  const id = encodeURIComponent(work.work_id)
  const latest = work.latest_version_number
  const imageUrl = `/api/works/${id}/versions/${latest}/image.png`
  return (
    <li className="work-card">
      <img src={work.thumbnail_url} alt={`${work.official_name}のサムネイル`} className="work-card-thumbnail" />
      <div>
        <h2>{work.official_name}</h2>
        <dl className="work-meta">
          <dt>媒体</dt>
          <dd>{mediumLabel(work.medium)}</dd>
          <dt>発行日</dt>
          <dd>{work.issue_date_text}</dd>
          <dt>生成日時</dt>
          <dd>
            <time dateTime={work.created_at}>{new Date(work.created_at).toLocaleString('ja-JP')}</time>
          </dd>
        </dl>
        <p>
          <Link to={`/works/${id}/versions/${latest}`} aria-label={`${work.official_name}を開く`}>
            開く
          </Link>{' '}
          <a
            href={imageUrl}
            download={`${work.official_name}_第${latest}版.png`}
            aria-label={`${work.official_name}のPNGを保存`}
          >
            PNGを保存
          </a>
        </p>
      </div>
    </li>
  )
}
