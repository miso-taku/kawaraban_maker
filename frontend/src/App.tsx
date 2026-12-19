import { NavLink, Route, Routes } from 'react-router'

import { CommentaryPage } from './pages/CommentaryPage'
import { NewWorkPage } from './pages/NewWorkPage'
import { NotFoundPage } from './pages/NotFoundPage'
import { WorkListPage } from './pages/WorkListPage'
import { WorkVersionPage } from './pages/WorkVersionPage'

/** 画面のルート定義と共通レイアウト。 */
export function App() {
  return (
    <>
      <header className="app-header">
        <span className="app-name">時空報知堂</span>
        <nav aria-label="メインメニュー">
          <NavLink to="/" end>
            新規生成
          </NavLink>
          <NavLink to="/works">生成履歴</NavLink>
        </nav>
      </header>
      <main className="app-main">
        <Routes>
          <Route path="/" element={<NewWorkPage />} />
          <Route path="/works" element={<WorkListPage />} />
          <Route path="/works/:workId/versions/:number" element={<WorkVersionPage />} />
          <Route path="/works/:workId/versions/:number/commentary" element={<CommentaryPage />} />
          <Route path="*" element={<NotFoundPage />} />
        </Routes>
      </main>
    </>
  )
}
