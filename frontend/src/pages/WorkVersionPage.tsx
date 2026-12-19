import { Link, useParams } from 'react-router'

import { ApiError } from '../api/client'
import { EditPanel } from '../components/EditPanel'
import { RegenerationPanel } from '../components/RegenerationPanel'
import { VersionSelector } from '../components/VersionSelector'
import { useWorkVersion } from '../hooks/useWorkVersion'
import { mediumLabel } from '../labels/mediums'
import { versionOriginLabel } from '../labels/versionOrigins'
import { parseVersionNumber } from '../routes/versionNumber'

const NOT_FOUND_MESSAGE = '作品またはバージョンが見つかりません'

/** UI-02 紙面画面. 完成画像（PNG）をそのまま表示し、バージョンの切替・PNG保存・歴史解説へ移れる. */
export function WorkVersionPage() {
  const { workId = '', number: numberText } = useParams()
  const number = parseVersionNumber(numberText)
  return number === null ? (
    <>
      <h1>紙面</h1>
      <p role="alert">{NOT_FOUND_MESSAGE}</p>
    </>
  ) : (
    <VersionView workId={workId} number={number} />
  )
}

function VersionView({ workId, number }: { workId: string; number: number }) {
  const version = useWorkVersion(workId, number)

  if (version.isPending) {
    return (
      <>
        <h1>紙面</h1>
        <p>読み込み中…</p>
      </>
    )
  }
  if (version.isError) {
    const notFound = version.error instanceof ApiError && version.error.status === 404
    const message = version.error instanceof ApiError ? version.error.message : '読み込めませんでした'
    return (
      <>
        <h1>紙面</h1>
        <p role="alert">{notFound ? NOT_FOUND_MESSAGE : message}</p>
      </>
    )
  }

  const data = version.data
  const { title } = data.article
  return (
    <>
      <h1>紙面</h1>
      <h2>{title}</h2>
      <dl className="work-meta">
        <dt>媒体</dt>
        <dd>{mediumLabel(data.medium)}</dd>
        <dt>発行元</dt>
        <dd>{data.publisher}</dd>
        <dt>発行日</dt>
        <dd>{data.issue_date.display_text}</dd>
        <dt>由来</dt>
        <dd>{versionOriginLabel(data.origin.kind)}</dd>
        <dt>歴史考証</dt>
        <dd>{data.review_performed ? '実施済み' : '未実施'}</dd>
      </dl>
      <img
        className="finished-image"
        src={data.images.finished_url}
        alt={`${title}の完成画像`}
      />
      <p>
        <a href={data.images.finished_url} download={`${title}_第${data.number}版.png`}>
          PNGを保存
        </a>{' '}
        <Link to={`/works/${encodeURIComponent(workId)}/versions/${data.number}/commentary`}>歴史解説を見る</Link>
      </p>
      <VersionSelector workId={workId} currentNumber={data.number} versions={data.versions} />
      <EditPanel key={data.number} version={data} />
      <RegenerationPanel key={data.number} workId={workId} number={data.number} medium={data.medium} />
    </>
  )
}
