import type { Claim, Source } from '../api/works'
import { claimKindLabel } from '../labels/claimKinds'
import { elementLabel } from '../labels/elements'

interface Props {
  claims: Claim[]
  sources: Source[]
}

/** 記述ごとの史実・推察・創作の区別。根拠資料は参考資料一覧へのページ内リンクで示す。 */
export function ClaimList({ claims, sources }: Props) {
  if (claims.length === 0) return <p>記述の区別はありません</p>
  const byId = new Map(sources.map((source) => [source.id, source]))
  return (
    <ul aria-label="記述の区別" className="claim-list">
      {claims.map((claim, index) => {
        const basis = claim.sources.flatMap((id) => byId.get(id) ?? [])
        return (
          <li key={index} data-kind={claim.kind}>
            <span className="claim-kind">{claimKindLabel(claim.kind)}</span>{' '}
            <span className="claim-target">（{elementLabel(claim.target)}）</span>
            <p>{claim.text}</p>
            {claim.note && <p className="claim-note">{claim.note}</p>}
            {basis.map((source) => (
              <a key={source.id} href={`#source-${source.id}`} className="claim-source">
                {source.title}
              </a>
            ))}
            {claim.kind === 'fact' && basis.length === 0 && <p>根拠資料なし</p>}
          </li>
        )
      })}
    </ul>
  )
}
