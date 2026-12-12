import { useState } from 'react'
import { ROLE_LABEL } from '../state/session'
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
          <dt>Loại</dt><dd>{ws.sshKey.type} · {ws.sshKey.source === 'generated' ? 'server tạo, dùng làm deploy key' : 'private key người dùng tải lên'}</dd>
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
      <section className="card">
        <h2>Thành viên</h2>
        <table className="tasks">
          <thead><tr><th>Login</th><th>Tên</th><th>Role</th></tr></thead>
          <tbody>
            {project.members.map((m) => (
              <tr key={m.login}><td>{m.login}</td><td>{m.name}</td><td>{m.roles.map((r) => ROLE_LABEL[r]).join(', ')}</td></tr>
            ))}
          </tbody>
        </table>
      </section>
      <section className="card">
        <h2>Chạy thử project</h2>
        <pre className="artifact-body">{[project.preview.install, project.preview.command].filter(Boolean).join('\n')}</pre>
      </section>
    </div>
  )
}
