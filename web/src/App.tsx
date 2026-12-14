import { useEffect, useState } from 'react'
import { HashRouter, Route, Routes } from 'react-router-dom'
import { registry, type Member } from './api'
import { Shell, WorkspaceShell } from './components/Layout'
import { Connect } from './pages/Connect'
import { Issues } from './pages/Issues'
import { MyTasks } from './pages/MyTasks'
import { EvidenceReview } from './pages/EvidenceReview'
import { Overview } from './pages/Overview'
import { Settings } from './pages/Settings'
import { TaskDetail } from './pages/TaskDetail'
import { Workspaces } from './pages/Workspaces'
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
        if (a.mode === 'demo' || a.user) return registry.listPeople().then(setPeople)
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
            <Route index element={<Workspaces />} />
            <Route path="connect" element={<Connect />} />
            <Route path="w/:wsId" element={<WorkspaceShell />}>
              <Route index element={<MyTasks />} />
              <Route path="issues" element={<Issues />} />
              <Route path="tasks/:n" element={<TaskDetail />} />
              <Route path="overview" element={<Overview />} />
              <Route path="evidence" element={<EvidenceReview />} />
              <Route path="settings" element={<Settings />} />
            </Route>
          </Route>
        </Routes>
      </HashRouter>
    </SessionProvider>
  )
}
