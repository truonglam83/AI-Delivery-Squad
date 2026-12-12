import { HashRouter, Route, Routes } from 'react-router-dom'
import { Layout } from './components/Layout'
import { Issues } from './pages/Issues'
import { MyTasks } from './pages/MyTasks'
import { Overview } from './pages/Overview'
import { TaskDetail } from './pages/TaskDetail'
import { useProject } from './state/hooks'
import { SessionProvider } from './state/session'

export default function App() {
  const project = useProject()
  if (!project) return <p className="muted" style={{ padding: 24 }}>Đang tải…</p>
  return (
    <SessionProvider project={project}>
      <HashRouter>
        <Routes>
          <Route element={<Layout project={project} />}>
            <Route index element={<MyTasks />} />
            <Route path="issues" element={<Issues />} />
            <Route path="tasks/:n" element={<TaskDetail project={project} />} />
            <Route path="overview" element={<Overview project={project} />} />
          </Route>
        </Routes>
      </HashRouter>
    </SessionProvider>
  )
}
