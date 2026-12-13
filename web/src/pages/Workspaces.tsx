import { useCallback, useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { registry, type GitConnection, type Member, type RepoEntry, type Role, type Workspace } from '../api'
import { ago } from '../state/hooks'
import { ROLE_LABEL, useSession } from '../state/session'

const ROLES: Role[] = ['pm', 'ba', 'lead', 'dev', 'tester']

export function Workspaces() {
  const { login, people, has, user } = useSession()
  // Đăng nhập GitHub: ai có quyền ghi repo đều bật được workspace và thành PM của nó. Bản demo: chỉ PM.
  const isPm = has('pm') || !!user
  const [conn, setConn] = useState<GitConnection | null>()
  const [list, setList] = useState<Workspace[]>([])
  const [repos, setRepos] = useState<RepoEntry[]>([])
  const [syncing, setSyncing] = useState(false)
  const [enabling, setEnabling] = useState<string>()

  const load = useCallback(async () => {
    const c = await registry.getConnection()
    setConn(c ?? null)
    if (!c) return
    const [w, r] = await Promise.all([registry.listWorkspaces(login), registry.listRepos(login)])
    setList(w)
    setRepos(r)
  }, [login])
  useEffect(() => {
    load()
  }, [load])

  if (conn === undefined) return <p className="muted">Đang tải…</p>

  if (conn === null)
    return (
      <div className="stack">
        <h1>Workspace</h1>
        <section className="card">
          <p>Hệ thống chưa kết nối git. Workspace sẽ tự hiện từ những repo mà hệ thống vào được bằng SSH và bạn là collaborator.</p>
          {isPm ? (
            <Link className="btn primary" to="/connect">Kết nối GitHub / GitLab</Link>
          ) : (
            <p className="muted small">Nhờ PM kết nối git một lần cho cả hệ thống.</p>
          )}
        </section>
      </div>
    )

  const others = repos.filter((r) => !r.workspaceId)
  const sync = async () => {
    setSyncing(true)
    await registry.syncRepos()
    await load()
    setSyncing(false)
  }

  return (
    <div className="stack">
      <div>
        <h1>Workspace</h1>
        <p className="muted">
          {user
            ? 'Mỗi repo bật lên là một workspace. Bạn thấy workspace của mọi repo mà bạn là collaborator trên GitHub. Mỗi repo chỉ bật một lần; người bật là PM và gán role cho người khác.'
            : 'Mỗi repo bật lên là một workspace. Bạn chỉ thấy repo mà mình là collaborator, và chỉ repo hệ thống vào được bằng SSH mới bật được.'}
        </p>
      </div>

      <section className="card conn-bar row between wrap">
        <div className="small">
          <strong>{conn.provider === 'github' ? 'GitHub' : 'GitLab'} · {user ? `@${conn.account}` : conn.account}</strong>{' '}
          {user ? (
            <span className="muted">(đăng nhập GitHub) · repo bạn có quyền ghi thì bật được workspace · đồng bộ {ago(conn.lastSyncAt)}</span>
          ) : (
            <span className="muted">
              ({conn.mode === 'app' ? 'GitHub App' : `token …${conn.tokenHint}`}) · SSH key {conn.sshKey.type} {conn.sshKey.fingerprint.slice(0, 20)}… · đồng bộ {ago(conn.lastSyncAt)}
            </span>
          )}
        </div>
        {isPm && (
          <div className="row">
            <button className="btn" onClick={sync} disabled={syncing}>{syncing ? 'Đang đồng bộ…' : '↻ Đồng bộ repo'}</button>
            {!user && <Link className="btn" to="/connect">Cài đặt kết nối</Link>}
          </div>
        )}
      </section>

      <h2>Workspace của bạn</h2>
      {list.length === 0 && (
        <p className="muted">
          {user ? 'Chưa có workspace nào. Bật một repo ở danh sách bên dưới để tạo workspace, collaborator của repo đó sẽ thấy khi đăng nhập.' : 'Chưa có workspace nào bạn tham gia.'}
        </p>
      )}
      <div className="ws-grid">
        {list.map((w) => {
          const mine = w.members.some((m) => m.login === login)
          return (
            <Link key={w.id} to={`/w/${w.id}`} className={`card ws-card ${mine ? '' : 'not-member'}`}>
              <div className="row between">
                <h2>{w.name}</h2>
                {!mine && <span className="badge">Collaborator, chưa trong team</span>}
              </div>
              <div className="small repo-line">
                <span className="muted">Repo</span> <code>{w.repoUrl}</code>
              </div>
              <div className="small muted">Nhánh {w.defaultBranch}</div>
              <div className="ws-stats">
                <span><strong>{w.stats?.open ?? 0}</strong> issue mở</span>
                <span><strong>{w.stats?.waiting ?? 0}</strong> chờ người</span>
                <span className={w.stats?.running ? 'accent' : ''}><strong>{w.stats?.running ?? 0}</strong> agent đang chạy</span>
              </div>
              <div className="small muted">{w.members.length} thành viên · bật {ago(w.createdAt)}</div>
            </Link>
          )
        })}
      </div>

      {others.length > 0 && (
        <>
          <h2>Repo khác bạn có quyền</h2>
          <section className="card">
            <table className="tasks">
              <thead>
                <tr><th>Repo</th><th>{user ? 'Quyền của bạn' : 'SSH'}</th><th>Collaborator</th><th></th></tr>
              </thead>
              <tbody>
                {others.map((r) => (
                  <RepoRow key={r.fullName} repo={r} isPm={isPm} people={people} login={login} open={enabling === r.fullName}
                    onToggle={() => setEnabling(enabling === r.fullName ? undefined : r.fullName)} />
                ))}
              </tbody>
            </table>
          </section>
        </>
      )}
    </div>
  )
}

function RepoRow({ repo, isPm, people, login, open, onToggle }: { repo: RepoEntry; isPm: boolean; people: Member[]; login: string; open: boolean; onToggle: () => void }) {
  const { user } = useSession()
  const ssh = user
    ? repo.canWrite ? <span className="ok">✓ Đọc + ghi</span> : <span className="warn">Chỉ đọc (không bật được)</span>
    : !repo.sshAccess
    ? <span className="danger">✗ Key chưa vào được</span>
    : repo.canWrite ? <span className="ok">✓ Đọc + ghi</span> : <span className="warn">⚠ Chỉ đọc (agent không push được)</span>
  return (
    <>
      <tr>
        <td>
          <strong>{repo.fullName}</strong> {repo.private && <span className="badge">private</span>}
          {repo.description && <div className="small muted">{repo.description}</div>}
        </td>
        <td className="small">{ssh}</td>
        <td className="small muted">{repo.collaborators.length} người</td>
        <td style={{ textAlign: 'right' }}>
          {isPm && repo.sshAccess && (
            <button className="btn" onClick={onToggle}>{open ? 'Đóng' : 'Bật workspace'}</button>
          )}
        </td>
      </tr>
      {open && (
        <tr>
          <td colSpan={4}><EnableForm repo={repo} people={people} login={login} /></td>
        </tr>
      )}
    </>
  )
}

function EnableForm({ repo, people, login }: { repo: RepoEntry; people: Member[]; login: string }) {
  const nav = useNavigate()
  const byLogin = new Map(people.map((p) => [p.login, p]))
  const [members, setMembers] = useState<Member[]>(
    // người bật workspace mặc định là PM
    repo.collaborators.map((l) => ({ login: l, name: byLogin.get(l)?.name ?? l, roles: l.toLowerCase() === login.toLowerCase() ? ['pm'] : byLogin.get(l)?.roles ?? [] })),
  )
  const [name, setName] = useState(repo.fullName.split('/')[1])
  const [command, setCommand] = useState('npm run dev')
  const [port, setPort] = useState(5173)
  const [err, setErr] = useState<string>()
  const [busy, setBusy] = useState(false)

  const toggleRole = (login: string, r: Role) =>
    setMembers((ms) => ms.map((m) => (m.login !== login ? m : { ...m, roles: m.roles.includes(r) ? m.roles.filter((x) => x !== r) : [...m.roles, r] })))

  const submit = async () => {
    setErr(undefined)
    setBusy(true)
    try {
      const w = await registry.enableRepo({
        fullName: repo.fullName,
        name,
        members: members.filter((m) => m.roles.length > 0),
        preview: { install: 'npm ci', command, port },
      }, login)
      nav(`/w/${w.id}`)
    } catch (e) {
      setErr((e as Error).message)
      setBusy(false)
    }
  }

  return (
    <div className="stack enable-form">
      <div className="row wrap">
        <label className="field">Tên workspace <input value={name} onChange={(e) => setName(e.target.value)} /></label>
        <label className="field">Lệnh chạy thử <input value={command} onChange={(e) => setCommand(e.target.value)} /></label>
        <label className="field">Cổng <input type="number" value={port} onChange={(e) => setPort(Number(e.target.value))} style={{ width: 90 }} /></label>
      </div>
      <div className="small muted">Gán role cho collaborator của repo. Người không có role nào sẽ không vào team. Cần ít nhất một PM và một Dev. Bạn là người tạo nên sau này chỉ bạn sửa được role.</div>
      <table className="tasks small">
        <tbody>
          {members.map((m) => (
            <tr key={m.login}>
              <td><strong>{m.name}</strong> <span className="muted">@{m.login}</span></td>
              <td>
                {ROLES.map((r) => (
                  <label key={r} className="chk">
                    <input type="checkbox" checked={m.roles.includes(r)} onChange={() => toggleRole(m.login, r)} /> {ROLE_LABEL[r]}
                  </label>
                ))}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      {err && <p className="danger small">{err}</p>}
      <div><button className="btn primary" onClick={submit} disabled={busy}>Bật workspace</button></div>
    </div>
  )
}
