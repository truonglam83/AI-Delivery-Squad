import { useCallback, useEffect, useState } from 'react'
import { Link, NavLink, Outlet, useNavigate } from 'react-router-dom'
import { API_MODE, system, type ProjectConfig, type ProjectInfo } from '../api'
import { logout } from '../api/auth'
import { ROLE_LABEL, useSession } from '../state/session'
import { ProjectProvider } from '../state/project'
import { useTheme } from '../state/theme'

/** Khung chung: logo, chọn người (bản demo) hoặc người đăng nhập (bản thật). */
export function Shell() {
  const { login, people, setLogin, user } = useSession()
  const { theme, toggle } = useTheme()
  const nav = useNavigate()
  return (
    <div className="app">
      <header className="topbar">
        <Link to="/" className="brand">
          <span className="logo">◆</span> AI Delivery Squad
        </Link>
        <div className="spacer" />
        <button className="btn theme-btn" onClick={toggle} aria-label={theme === 'dark' ? 'Chuyển sang giao diện sáng' : 'Chuyển sang giao diện tối'} title={theme === 'dark' ? 'Giao diện sáng' : 'Giao diện tối'}>
          {theme === 'dark' ? '☀︎ Sáng' : '☾ Tối'}
        </button>
        {user ? (
          <div className="me">
            <img className="avatar-img" src={user.avatarUrl} alt="" width={24} height={24} />
            <span className="small"><strong>{user.name}</strong> <span className="muted">@{user.login}</span></span>
            <button className="btn ghost small" onClick={logout}>Đăng xuất</button>
          </div>
        ) : (
          <div className="me">
            <label className="small muted" htmlFor="login">Bản demo · đăng nhập với</label>
            <select id="login" value={login} onChange={(e) => setLogin(e.target.value)}>
              {people.map((m) => (
                <option key={m.login} value={m.login}>
                  {m.name}
                </option>
              ))}
            </select>
          </div>
        )}
      </header>
      {API_MODE === 'http' && !user && (
        <div className="mockbar small">
          Server chưa bật đăng nhập GitHub (thiếu <code>GITHUB_CLIENT_ID</code>, <code>GITHUB_CLIENT_SECRET</code>): đang chạy chế độ thử, chọn người ở thanh trên.
        </div>
      )}
      {API_MODE === 'mock' && (
        <div className="mockbar small">
          Đang dùng <strong>dữ liệu mẫu</strong> (mock API, chưa nối backend). Agent và GitHub được mô phỏng.
          <button
            className="btn ghost small"
            onClick={() => {
              system.reset?.()
              nav('/')
              location.reload()
            }}
          >
            Reset dữ liệu mẫu
          </button>
        </div>
      )}
      <main>
        <Outlet />
      </main>
    </div>
  )
}

/** Dự án của hệ thống (chỉ có một, khai trong cấu hình server): nạp dự án + api, thanh điều hướng. */
export function ProjectShell() {
  const [info, setInfo] = useState<ProjectInfo>()
  const [project, setProject] = useState<ProjectConfig>()
  const [err, setErr] = useState<string>()
  const load = useCallback(async () => {
    try {
      const [i, p] = await Promise.all([system.getProject(), system.project().getProject()])
      setInfo(i)
      setProject({ ...p, members: [...p.members] })
    } catch (e) {
      setErr((e as Error).message)
    }
  }, [])
  useEffect(() => {
    load()
  }, [load])
  if (err) return <p className="danger">Không mở được dự án: {err}</p>
  if (!info || !project) return <p className="muted">Đang tải…</p>
  return (
    <ProjectProvider value={{ info, project, api: system.project(), refresh: load }}>
      <ProjectNav />
      <Outlet />
    </ProjectProvider>
  )
}

function ProjectNav() {
  const { me, has } = useSession()
  return (
    <div className="wsnav">
      <nav>
        <NavLink to="/" end>My Tasks</NavLink>
        <NavLink to="/issues">Task &amp; Bug</NavLink>
        {has('lead') && <NavLink to="/evidence">Duyệt evidence</NavLink>}
        {has('pm', 'lead', 'ba') && <NavLink to="/overview">PM Overview</NavLink>}
        <NavLink to="/settings">Repo &amp; thành viên</NavLink>
      </nav>
      <span className="muted small">{me ? `Vai trò ở đây: ${me.roles.map((r) => ROLE_LABEL[r]).join(', ')}` : 'Không phải thành viên'}</span>
    </div>
  )
}

export function NotFound() {
  return (
    <p>
      Không có trang này. <Link to="/">Về My Tasks</Link>
    </p>
  )
}
