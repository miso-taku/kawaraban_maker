import { Link } from 'react-router'

/** 該当する画面がないとき。 */
export function NotFoundPage() {
  return (
    <>
      <h1>ページが見つかりません</h1>
      <Link to="/">新規生成へ戻る</Link>
    </>
  )
}
