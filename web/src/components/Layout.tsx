import { NavLink, Outlet } from 'react-router-dom'
import { api, API_MODE, type ProjectConfig } from '../api'
import { ROLE_LABEL, useSession } from '../state/session'

export function Layout({ project }: { project: ProjectConfig }) {
  const { me, setLogin, has } = useSession()
  return (
    <div className="app">
      <header className="topbar">
        <div className="brand">
          <span className="logo">◆</span> AI Delivery Squad
          <span className="muted small repo">{project.repo}</span>
        </div>
        <nav>
          <NavLink to="/" end>My Tasks</NavLink>
          <NavLink to="/issues">Task &amp; Bug</NavLink>
          {has('pm', 'lead', 'ba') && <NavLink to="/overview">PM Overview</NavLink>}
        </nav>
        <div className="me">
          <label className="small muted" htmlFor="login">Đăng nhập với</label>
          <select id="login" value={me?.login} onChange={(e) => setLogin(e.target.value)}>
            {project.members.map((m) => (
              <option key={m.login} value={m.login}>
                {m.name} · {m.roles.map((r) => ROLE_LABEL[r]).join(', ')}
              </option>
            ))}
          </select>
        </div>
      </header>
      {API_MODE === 'mock' && (
        <div className="mockbar small">
          Đang dùng <strong>dữ liệu mẫu</strong> (mock API, chưa nối backend). Agent được mô phỏng.
          <button className="btn ghost small" onClick={() => api.reset?.()}>Reset dữ liệu mẫu</button>
        </div>
      )}
      <main>
        <Outlet />
      </main>
    </div>
  )
}
