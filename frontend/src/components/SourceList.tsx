import type { Source } from '../api/works'

/** http / https のURLだけを開けるリンクとして扱う（`javascript:` などは開かない）。 */
function isOpenableUrl(url: string): boolean {
  try {
    const { protocol } = new URL(url)
    return protocol === 'http:' || protocol === 'https:'
  } catch {
    return false
  }
}

/** 参考資料の一覧。記述の根拠リンク（`#source-{id}`）の飛び先になる。 */
export function SourceList({ sources }: { sources: Source[] }) {
  if (sources.length === 0) return <p>参考資料はありません</p>
  return (
    <ul aria-label="参考資料" className="source-list">
      {sources.map((source) => (
        <li key={source.id} id={`source-${source.id}`}>
          <strong>{source.title}</strong> <span>出典: {source.origin}</span>{' '}
          <time dateTime={source.retrieved_at}>
            取得 {new Date(source.retrieved_at).toLocaleString('ja-JP')}
          </time>
          {source.excerpt && <blockquote>{source.excerpt}</blockquote>}
          {source.url &&
            (isOpenableUrl(source.url) ? (
              <a href={source.url} target="_blank" rel="noopener noreferrer">
                {source.url}
              </a>
            ) : (
              <span>{source.url}</span>
            ))}
        </li>
      ))}
    </ul>
  )
}
