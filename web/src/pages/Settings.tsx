import { useState } from 'react'
import { system, type Member, type Role } from '../api'
import { ROLE_LABEL, useSession } from '../state/session'
import { useProject } from '../state/project'

export function Settings() {
  const { info, project } = useProject()
  return (
    <div className="stack narrow">
      <h1>Repo &amp; thành viên</h1>
      <section className="card">
        <h2>Repo</h2>
        <dl className="kv">
          <dt>URL SSH</dt><dd><code>{info.repoUrl}</code></dd>
          <dt>Repo</dt><dd>{info.webBase ? <a href={info.webBase} target="_blank" rel="noreferrer">{info.repo} ↗</a> : info.repo}</dd>
          <dt>Nhánh mặc định</dt><dd>{info.defaultBranch}</dd>
        </dl>
      </section>
      <MembersCard />
      <section className="card">
        <h2>Chạy thử project</h2>
        <pre className="artifact-body">{[project.preview.install, project.preview.command].filter(Boolean).join('\n')}</pre>
      </section>
    </div>
  )
}

const ROLES: Role[] = ['pm', 'ba', 'lead', 'dev', 'tester']

/** Role từng thành viên. PM của dự án sửa được; người khác chỉ xem. */
function MembersCard() {
  const { project, refresh } = useProject()
  const { login, has } = useSession()
  const canEdit = has('pm')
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
        {canEdit ? 'Bạn là PM nên sửa được role.' : 'Chỉ PM của dự án mới sửa được role.'} Bỏ hết role thì người đó ra khỏi team. Danh sách ban đầu lấy từ file cấu hình dự án.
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
