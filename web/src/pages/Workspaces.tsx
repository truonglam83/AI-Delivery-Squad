import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { registry, type Workspace } from '../api'
import { ago } from '../state/hooks'
import { useSession } from '../state/session'

export function Workspaces() {
  const { login } = useSession()
  const [list, setList] = useState<Workspace[]>()
  useEffect(() => {
    registry.listWorkspaces().then(setList)
  }, [])
  if (!list) return <p className="muted">Đang tải…</p>
  const mine = (w: Workspace) => w.members.some((m) => m.login === login)
  return (
    <div className="stack">
      <div className="row between wrap">
        <div>
          <h1>Workspace</h1>
          <p className="muted">Mỗi workspace gắn với một repo git. Vào workspace nào chỉ thấy task, bug của repo đó.</p>
        </div>
        <Link className="btn primary" to="/new">+ Tạo workspace</Link>
      </div>
      {list.length === 0 && (
        <section className="card">
          <p>Chưa có workspace nào. Tạo workspace đầu tiên bằng cách gắn một repo git qua SSH.</p>
        </section>
      )}
      <div className="ws-grid">
        {list.map((w) => (
          <Link key={w.id} to={`/w/${w.id}`} className={`card ws-card ${mine(w) ? '' : 'not-member'}`}>
            <div className="row between">
              <h2>{w.name}</h2>
              {!mine(w) && <span className="badge">Không phải thành viên</span>}
            </div>
            <div className="small repo-line">
              <span className="muted">Repo</span> <code>{w.repoUrl}</code>
            </div>
            <div className="small muted">
              Nhánh {w.defaultBranch} · key {w.sshKey.type} {w.sshKey.fingerprint.slice(0, 18)}…
            </div>
            <div className="ws-stats">
              <span><strong>{w.stats?.open ?? 0}</strong> issue mở</span>
              <span><strong>{w.stats?.waiting ?? 0}</strong> chờ người</span>
              <span className={w.stats?.running ? 'accent' : ''}><strong>{w.stats?.running ?? 0}</strong> agent đang chạy</span>
            </div>
            <div className="small muted">{w.members.length} thành viên · tạo {ago(w.createdAt)}</div>
          </Link>
        ))}
      </div>
    </div>
  )
}
