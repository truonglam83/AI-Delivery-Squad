import { useEffect, useState } from 'react'
import { HashRouter, Route, Routes } from 'react-router-dom'
import { system, type Member } from './api'
import { NotFound, ProjectShell, Shell } from './components/Layout'
import { Issues } from './pages/Issues'
import { MyTasks } from './pages/MyTasks'
import { EvidenceReview } from './pages/EvidenceReview'
import { Overview } from './pages/Overview'
import { Settings } from './pages/Settings'
import { TaskDetail } from './pages/TaskDetail'
import { loadAuth, type AuthState } from './api/auth'
import { Login } from './pages/Login'
import { SessionProvider } from './state/session'

export default function App() {
  const [auth, setAuth] = useState<AuthState>()
  const [people, setPeople] = useState<Member[]>()
  const [err, setErr] = useState<string>()
  useEffect(() => {
    loadAuth()
      .then((a) => {
        setAuth(a)
        if (a.mode === 'demo' || a.user) return system.listPeople().then(setPeople)
      })
      .catch((e) => setErr(String(e)))
  }, [])
  if (err) return <p className="danger" style={{ padding: 24 }}>Không kết nối được server: {err}</p>
  if (auth?.mode === 'github' && !auth.user) return <Login />
  if (!auth || !people) return <p className="muted" style={{ padding: 24 }}>Đang tải…</p>
  return (
    <SessionProvider people={people} user={auth.mode === 'github' ? auth.user ?? undefined : undefined}>
      <HashRouter>
        <Routes>
          <Route element={<Shell />}>
            {/* Một dự án một lúc: mọi trang nằm thẳng dưới gốc, chưa có dự án thì ProjectShell hiện trang mở dự án */}
            <Route element={<ProjectShell />}>
              <Route index element={<MyTasks />} />
              <Route path="issues" element={<Issues />} />
              <Route path="tasks/:n" element={<TaskDetail />} />
              <Route path="overview" element={<Overview />} />
              <Route path="evidence" element={<EvidenceReview />} />
              <Route path="settings" element={<Settings />} />
              <Route path="*" element={<NotFound />} />
            </Route>
          </Route>
        </Routes>
      </HashRouter>
    </SessionProvider>
  )
}
