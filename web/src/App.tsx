import { useEffect, useState } from 'react'
import { HashRouter, Route, Routes } from 'react-router-dom'
import { registry, type Member } from './api'
import { Shell, WorkspaceShell } from './components/Layout'
import { CreateWorkspace } from './pages/CreateWorkspace'
import { Issues } from './pages/Issues'
import { MyTasks } from './pages/MyTasks'
import { Overview } from './pages/Overview'
import { Settings } from './pages/Settings'
import { TaskDetail } from './pages/TaskDetail'
import { Workspaces } from './pages/Workspaces'
import { SessionProvider } from './state/session'

export default function App() {
  const [people, setPeople] = useState<Member[]>()
  useEffect(() => {
    registry.listWorkspaces().then((ws) => {
      const all = new Map<string, Member>()
      ws.flatMap((w) => w.members).forEach((m) => all.set(m.login, m))
      setPeople([...all.values()])
    })
  }, [])
  if (!people) return <p className="muted" style={{ padding: 24 }}>Đang tải…</p>
  return (
    <SessionProvider people={people}>
      <HashRouter>
        <Routes>
          <Route element={<Shell />}>
            <Route index element={<Workspaces />} />
            <Route path="new" element={<CreateWorkspace />} />
            <Route path="w/:wsId" element={<WorkspaceShell />}>
              <Route index element={<MyTasks />} />
              <Route path="issues" element={<Issues />} />
              <Route path="tasks/:n" element={<TaskDetail />} />
              <Route path="overview" element={<Overview />} />
              <Route path="settings" element={<Settings />} />
            </Route>
          </Route>
        </Routes>
      </HashRouter>
    </SessionProvider>
  )
}
