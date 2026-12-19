import { useState } from 'react'
import { API_MODE, system, type Member, type Role } from '../api'
import { ROLE_LABEL, useSession } from '../state/session'
import { useProject } from '../state/project'
import { ago } from '../state/hooks'

/** Trang Dự án: repo, thành viên và role, lệnh chạy thử, kết thúc dự án để mở dự án mới. */
export function Settings() {
  const { info, project } = useProject()
  return (
    <div className="stack narrow">
      <h1>Dự án</h1>
      <section className="card">
        <h2>{info.name}</h2>
        <dl className="kv">
          <dt>Repo</dt><dd>{info.webBase ? <a href={info.webBase} target="_blank" rel="noreferrer">{info.repo} ↗</a> : info.repo}</dd>
          <dt>URL SSH</dt><dd><code>{info.repoUrl}</code></dd>
          <dt>Nhánh mặc định</dt><dd>{info.defaultBranch}</dd>
          <dt>Mở dự án</dt><dd>@{info.createdBy} · {ago(info.createdAt)}</dd>
          <dt>Workflow</dt><dd>Dùng chung cho mọi dự án: <code>workflows/project.yaml</code>, <code>workflows/task.yaml</code></dd>
        </dl>
      </section>
      <MembersCard />
      <section className="card">
        <h2>Chạy thử project</h2>
        <pre className="artifact-body">{[project.preview.install, project.preview.command].filter(Boolean).join('\n')}</pre>
      </section>
      <CloseCard />
    </div>
  )
}

/** Kết thúc dự án: hệ thống chạy một dự án một lúc, nên có dự án mới thì kết thúc dự án này trước. */
function CloseCard() {
  const { info, refresh } = useProject()
  const { login, user } = useSession()
  const [sure, setSure] = useState(false)
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState<string>()
  const canClose = info.createdBy.toLowerCase() === login.toLowerCase()
  const close = async () => {
    setBusy(true)
    setErr(undefined)
    try {
      await system.closeProject(login)
      await refresh()
    } catch (e) {
      setErr((e as Error).message)
      setBusy(false)
    }
  }
  return (
    <section className="card">
      <h2>Dự án mới</h2>
      <p className="small muted">
        Hệ thống chạy một dự án một lúc. Có dự án mới thì kết thúc dự án này, rồi chọn repo mới: agent chạy lại nguyên workflow cho dự án mới.{' '}
        {user
          ? 'Issue, branch, PR trên GitHub của dự án này giữ nguyên; dữ liệu run được lưu lại ở server.'
          : 'Bản demo: dữ liệu mẫu của dự án này bị xoá (bấm "Reset dữ liệu mẫu" để lấy lại).'}
      </p>
      {API_MODE === 'http' && !user ? (
        <p className="small muted">Chế độ local (chưa bật đăng nhập GitHub) chỉ có dự án mẫu. Bật đăng nhập GitHub để mở dự án thật từ repo của bạn.</p>
      ) : !canClose ? (
        <p className="small muted">Chỉ người mở dự án (@{info.createdBy}) được kết thúc dự án.</p>
      ) : !sure ? (
        <button className="btn" onClick={() => setSure(true)}>Kết thúc dự án…</button>
      ) : (
        <div className="row wrap">
          <span className="small">Kết thúc <strong>{info.name}</strong>?</span>
          <button className="btn danger" onClick={close} disabled={busy}>{busy ? 'Đang kết thúc…' : 'Kết thúc dự án'}</button>
          <button className="btn" onClick={() => setSure(false)} disabled={busy}>Huỷ</button>
        </div>
      )}
      {err && <p className="danger small">{err}</p>}
    </section>
  )
}

const ROLES: Role[] = ['pm', 'ba', 'lead', 'dev', 'tester']

/** Role từng thành viên. Chỉ người mở dự án được sửa; người khác chỉ xem. */
function MembersCard() {
  const { info, project, refresh } = useProject()
  const { login, people } = useSession()
  const canEdit = info.createdBy.toLowerCase() === login.toLowerCase()
  const owner = people.find((p) => p.login === info.createdBy)?.name ?? info.createdBy
  const [draft, setDraft] = useState<Member[]>()
  const [err, setErr] = useState<string>()
  const [saved, setSaved] = useState(false)
  const editing = draft !== undefined
  const rows = draft ?? project.members

  const toggle = (l: string, r: Role) =>
    setDraft((d) => (d ?? project.members).map((m) => (m.login !== l ? m : { ...m, roles: m.roles.includes(r) ? m.roles.filter((x) => x !== r) : [...m.roles, r] })))

  const save = async () => {
    setErr(undefined)
    try {
      await system.updateMembers(draft ?? project.members, login)
      await refresh()
      setDraft(undefined)
      setSaved(true)
      setTimeout(() => setSaved(false), 2000)
    } catch (e) {
      setErr((e as Error).message)
    }
  }

  return (
    <section className="card">
      <div className="row between wrap">
        <h2>Thành viên &amp; role</h2>
        <div className="row">
          {saved && <span className="ok small">✓ Đã lưu</span>}
          {canEdit && !editing && <button className="btn small" onClick={() => setDraft(project.members.map((m) => ({ ...m, roles: [...m.roles] })))}>Sửa role</button>}
        </div>
      </div>
      <p className="small muted">
        Người mở dự án (PM): <strong>{owner}</strong>. {canEdit ? 'Bạn mở dự án nên sửa được role.' : 'Chỉ người mở dự án mới sửa được role.'} Bỏ hết role thì người đó ra khỏi team.
      </p>
      <table className="tasks">
        <thead><tr><th>Login</th><th>Tên</th><th>Role</th></tr></thead>
        <tbody>
          {rows.map((m) => (
            <tr key={m.login}>
              <td>{m.login}</td>
              <td>{m.name}</td>
              <td>
                {editing
                  ? ROLES.map((r) => (
                      <label key={r} className="chk">
                        <input type="checkbox" checked={m.roles.includes(r)} onChange={() => toggle(m.login, r)} /> {ROLE_LABEL[r]}
                      </label>
                    ))
                  : m.roles.map((r) => ROLE_LABEL[r]).join(', ') || <span className="muted">không có role</span>}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      {err && <p className="danger small">{err}</p>}
      {editing && (
        <div className="row">
          <button className="btn primary small" onClick={save}>Lưu role</button>
          <button className="btn small" onClick={() => { setDraft(undefined); setErr(undefined) }}>Huỷ</button>
        </div>
      )}
    </section>
  )
}
