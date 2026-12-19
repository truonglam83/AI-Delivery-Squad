import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { system, type Member, type RepoEntry, type Role } from '../api'
import { ROLE_LABEL, useSession } from '../state/session'

const ROLES: Role[] = ['pm', 'ba', 'lead', 'dev', 'tester']

/**
 * Chưa có dự án: chọn một repo để mở dự án. Hệ thống chạy một dự án một lúc;
 * mọi dự án dùng chung workflow, agent và skill, chỉ khác repo, thành viên và tài liệu.
 */
export function NewProject({ onOpened }: { onOpened: () => Promise<void> }) {
  const { login, has, user } = useSession()
  // Bản thật: ai có quyền ghi repo đều mở được dự án và thành PM. Bản demo: chỉ người có role PM.
  const canOpen = !!user || has('pm')
  const [repos, setRepos] = useState<RepoEntry[]>()
  const [picked, setPicked] = useState<RepoEntry>()
  const [err, setErr] = useState<string>()
  const [refreshing, setRefreshing] = useState(false)

  const load = async (refresh = false) => {
    setErr(undefined)
    try {
      setRepos(await system.listRepos(login, refresh))
    } catch (e) {
      setErr((e as Error).message)
    }
  }
  useEffect(() => {
    if (canOpen) load()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [login, canOpen])

  return (
    <div className="stack narrow">
      <div>
        <h1>Mở dự án</h1>
        <p className="muted">
          Hệ thống chạy <strong>một dự án một lúc</strong>. Chọn repo của dự án, gán role cho team, rồi tải tài liệu yêu cầu lên là agent chạy
          nguyên workflow: debate yêu cầu, kế hoạch, tạo issue, code, review, test, evidence. Dự án sau cũng dùng đúng workflow này.
        </p>
      </div>
      {!canOpen ? (
        <section className="card">
          <p>Chưa có dự án nào đang chạy. Nhờ PM mở dự án.</p>
        </section>
      ) : (
        <section className="card">
          <div className="row between wrap">
            <h2>1. Chọn repo</h2>
            <button
              className="btn small"
              disabled={refreshing}
              onClick={async () => {
                setRefreshing(true)
                await load(true)
                setRefreshing(false)
              }}
            >
              {refreshing ? 'Đang tải…' : '↻ Tải lại'}
            </button>
          </div>
          {err && <p className="danger small">{err}</p>}
          {!repos ? (
            <p className="muted small">Đang đọc repo bạn có quyền…</p>
          ) : repos.length === 0 ? (
            <p className="muted small">Bạn chưa có quyền trên repo nào.</p>
          ) : (
            <table className="tasks">
              <thead>
                <tr><th>Repo</th><th>Quyền của bạn</th><th></th></tr>
              </thead>
              <tbody>
                {repos.map((r) => (
                  <tr key={r.fullName} className={picked?.fullName === r.fullName ? 'picked' : ''}>
                    <td>
                      <strong>{r.fullName}</strong> {r.private && <span className="badge">private</span>}
                      {r.description && <div className="small muted">{r.description}</div>}
                    </td>
                    <td className="small">{r.canWrite ? <span className="ok">✓ Đọc + ghi</span> : <span className="warn">Chỉ đọc (không mở được)</span>}</td>
                    <td style={{ textAlign: 'right' }}>
                      {r.canWrite && (
                        <button className="btn small" onClick={() => setPicked(picked?.fullName === r.fullName ? undefined : r)}>
                          {picked?.fullName === r.fullName ? 'Bỏ chọn' : 'Chọn'}
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </section>
      )}
      {canOpen && picked && <SetupForm key={picked.fullName} repo={picked} onOpened={onOpened} />}
    </div>
  )
}

function SetupForm({ repo, onOpened }: { repo: RepoEntry; onOpened: () => Promise<void> }) {
  const nav = useNavigate()
  const { login, people } = useSession()
  const [members, setMembers] = useState<Member[]>()
  const [name, setName] = useState(repo.description || repo.fullName.split('/')[1])
  const [command, setCommand] = useState('npm run dev')
  const [port, setPort] = useState(5173)
  const [err, setErr] = useState<string>()
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    const byLogin = new Map(people.map((p) => [p.login.toLowerCase(), p]))
    system
      .listCollaborators(repo.fullName)
      .then((logins) => {
        const all = logins.some((l) => l.toLowerCase() === login.toLowerCase()) ? logins : [login, ...logins]
        setMembers(
          all.map((l) => {
            const known = byLogin.get(l.toLowerCase())
            // người mở dự án mặc định là PM
            const roles: Role[] = l.toLowerCase() === login.toLowerCase() ? [...new Set<Role>(['pm', ...(known?.roles ?? [])])] : known?.roles ?? []
            return { login: l, name: known?.name ?? l, roles }
          }),
        )
      })
      .catch((e) => setErr((e as Error).message))
  }, [repo.fullName, login, people])

  const toggleRole = (l: string, r: Role) =>
    setMembers((ms) => ms?.map((m) => (m.login !== l ? m : { ...m, roles: m.roles.includes(r) ? m.roles.filter((x) => x !== r) : [...m.roles, r] })))

  const submit = async () => {
    setErr(undefined)
    setBusy(true)
    try {
      await system.openProject(
        { fullName: repo.fullName, name, members: (members ?? []).filter((m) => m.roles.length > 0), preview: { install: 'npm ci', command, port } },
        login,
      )
      nav('/')
      await onOpened()
    } catch (e) {
      setErr((e as Error).message)
      setBusy(false)
    }
  }

  return (
    <section className="card stack">
      <h2>2. Thông tin dự án · {repo.fullName}</h2>
      <div className="row wrap enable-form">
        <label className="field">Tên dự án <input value={name} onChange={(e) => setName(e.target.value)} /></label>
        <label className="field">Lệnh chạy thử <input value={command} onChange={(e) => setCommand(e.target.value)} /></label>
        <label className="field">Cổng <input type="number" value={port} onChange={(e) => setPort(Number(e.target.value))} style={{ width: 90 }} /></label>
      </div>
      <h2>3. Gán role</h2>
      <div className="small muted">
        Gán role cho collaborator của repo. Người không có role nào sẽ không vào team. Cần ít nhất một PM và một Dev. Bạn là người mở dự án nên sau này chỉ bạn sửa được role và kết thúc dự án.
      </div>
      {!members ? (
        <p className="muted small">Đang đọc collaborator…</p>
      ) : (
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
      )}
      {err && <p className="danger small">{err}</p>}
      <div><button className="btn primary" onClick={submit} disabled={busy || !members}>{busy ? 'Đang mở dự án…' : 'Mở dự án'}</button></div>
    </section>
  )
}
