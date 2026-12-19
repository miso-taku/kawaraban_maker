import { Link } from 'react-router'

import type { VersionRef } from '../api/works'
import { versionOriginLabel } from '../labels/versionOrigins'

interface Props {
  workId: string
  currentNumber: number
  versions: VersionRef[]
}

/** バージョンの一覧。新しい版から並べ、各版をURL（版番号を含む）で開く。 */
export function VersionSelector({ workId, currentNumber, versions }: Props) {
  const ordered = [...versions].sort((a, b) => b.number - a.number)
  return (
    <ul aria-label="バージョン" className="version-list">
      {ordered.map((version) => (
        <li key={version.number}>
          <Link
            to={`/works/${encodeURIComponent(workId)}/versions/${version.number}`}
            aria-current={version.number === currentNumber ? 'page' : undefined}
          >
            第{version.number}版 {versionOriginLabel(version.origin_kind)}
          </Link>{' '}
          <time dateTime={version.saved_at}>{new Date(version.saved_at).toLocaleString('ja-JP')}</time>
        </li>
      ))}
    </ul>
  )
}
