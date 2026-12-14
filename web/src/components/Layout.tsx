import { useEffect, useState } from 'react'
import { Link, NavLink, Outlet, useNavigate, useParams } from 'react-router-dom'
import { API_MODE, registry, type Workspace } from '../api'
import { logout } from '../api/auth'
import { ROLE_LABEL, useSession } from '../state/session'
import { WorkspaceProvider } from '../state/workspace'
import { useTheme } from '../state/theme'

/** Khung chung: logo, chọn workspace, chọn người. */
export function Shell() {
  const { login, people, setLogin, user } = useSession()
  const { theme, toggle } = useTheme()
  const [list, setList] = useState<Workspace[]>([])
  const { wsId } = useParams()
  const nav = useNavigate()
  useEffect(() => {
    registry.listWorkspaces(login).then(setList)
  }, [wsId, login])
  return (
    <div className="app">
      <header className="topbar">
        <Link to="/" className="brand">
          <span className="logo">◆</span> AI Delivery Squad
        </Link>
        <select className="ws-switch" value={wsId ?? ''} onChange={(e) => nav(e.target.value ? `/w/${e.target.value}` : '/')} aria-label="Chọn workspace">
          <option value="">Tất cả workspace</option>
          {list.map((w) => (
            <option key={w.id} value={w.id}>
              {w.name} · {w.repo}
            </option>
          ))}
        </select>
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
          Đang dùng <strong>dữ liệu mẫu</strong> (mock API, chưa nối backend). Agent và kết nối repo được mô phỏng.
          <button
            className="btn ghost small"
            onClick={() => {
              registry.reset?.()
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

/** Mở một workspace: nạp workspace + api của nó, thanh điều hướng riêng. */
export function WorkspaceShell() {
  const { wsId = '' } = useParams()
  const [ws, setWs] = useState<Workspace | null>()
  useEffect(() => {
    setWs(undefined)
    registry.getWorkspace(wsId).then((w) => setWs(w ?? null))
  }, [wsId])
  if (ws === undefined) return <p className="muted">Đang mở workspace…</p>
  if (ws === null)
    return (
      <p>
        Không có workspace "{wsId}". <Link to="/">Về danh sách workspace</Link>
      </p>
    )
  return <WorkspaceView key={ws.id} ws={ws} setWs={setWs} />
}

function WorkspaceView({ ws, setWs }: { ws: Workspace; setWs: (w: Workspace | null) => void }) {
  const api = registry.open(ws.id)
  const [project, setProject] = useState<Awaited<ReturnType<typeof api.getProject>>>()
  useEffect(() => {
    api.getProject().then(setProject)
  }, [api])
  if (!project) return <p className="muted">Đang tải…</p>
  const refresh = async () => {
    const [w, p] = await Promise.all([registry.getWorkspace(ws.id), api.getProject()])
    setProject({ ...p, members: [...p.members] })
    setWs(w ?? null)
  }
  return (
    <WorkspaceProvider value={{ ws, project, api, refresh }}>
      <WsNav />
      <Outlet />
    </WorkspaceProvider>
  )
}

function WsNav() {
  const { me, has } = useSession()
  const { wsId } = useParams()
  const b = `/w/${wsId}`
  return (
    <div className="wsnav">
      <nav>
        <NavLink to={b} end>My Tasks</NavLink>
        <NavLink to={`${b}/issues`}>Task &amp; Bug</NavLink>
        {has('lead') && <NavLink to={`${b}/evidence`}>Duyệt evidence</NavLink>}
        {has('pm', 'lead', 'ba') && <NavLink to={`${b}/overview`}>PM Overview</NavLink>}
        <NavLink to={`${b}/settings`}>Repo &amp; thành viên</NavLink>
      </nav>
      <span className="muted small">{me ? `Vai trò ở đây: ${me.roles.map((r) => ROLE_LABEL[r]).join(', ')}` : 'Không phải thành viên'}</span>
    </div>
  )
}
