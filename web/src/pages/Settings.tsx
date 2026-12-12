import { useState } from 'react'
import { registry, type Member, type Role } from '../api'
import { ROLE_LABEL, useSession } from '../state/session'
import { useWs } from '../state/workspace'
import { ago } from '../state/hooks'

export function Settings() {
  const { ws, project } = useWs()
  const [copied, setCopied] = useState(false)
  return (
    <div className="stack narrow">
      <h1>Repo &amp; thành viên</h1>
      <section className="card">
        <h2>Repo</h2>
        <dl className="kv">
          <dt>URL SSH</dt><dd><code>{ws.repoUrl}</code></dd>
          <dt>Repo</dt><dd>{ws.webBase ? <a href={ws.webBase} target="_blank" rel="noreferrer">{ws.repo} ↗</a> : ws.repo}</dd>
          <dt>Nhánh mặc định</dt><dd>{ws.defaultBranch}</dd>
        </dl>
      </section>
      <section className="card">
        <h2>SSH key</h2>
        <dl className="kv">
          <dt>Loại</dt><dd>{ws.sshKey.type} · {ws.sshKey.source === 'generated' ? 'key chung của hệ thống (server tạo, gắn vào tài khoản máy)' : 'key chung của hệ thống (private key tải lên)'}</dd>
          <dt>Fingerprint</dt><dd><code>{ws.sshKey.fingerprint}</code></dd>
          <dt>Thêm lúc</dt><dd>{ago(ws.sshKey.addedAt)}</dd>
        </dl>
        <pre className="artifact-body">{ws.sshKey.publicKey}</pre>
        <button
          className="btn small"
          onClick={() => {
            navigator.clipboard?.writeText(ws.sshKey.publicKey).catch(() => {})
            setCopied(true)
            setTimeout(() => setCopied(false), 1500)
          }}
        >
          {copied ? 'Đã copy' : 'Copy public key'}
        </button>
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

/** Role từng thành viên. Chỉ PM tạo workspace được sửa; người khác chỉ xem. */
function MembersCard() {
  const { ws, project, refresh } = useWs()
  const { login, people } = useSession()
  const canEdit = ws.createdBy === login
  const owner = people.find((p) => p.login === ws.createdBy)?.name ?? ws.createdBy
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
      await registry.updateMembers(ws.id, draft ?? project.members, login)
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
        Người tạo (PM): <strong>{owner}</strong>. {canEdit ? 'Bạn là PM tạo workspace nên sửa được role.' : 'Chỉ PM tạo workspace mới sửa được role.'} Bỏ hết role thì người đó ra khỏi team.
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
