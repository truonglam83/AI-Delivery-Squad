import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { registry, type GeneratedKey, type Member, type RepoCheck, type Role } from '../api'
import { looksLikePrivateKey, parseRepoUrl } from '../api/repoUrl'
import { ROLE_LABEL, useSession } from '../state/session'

const ROLES: Role[] = ['pm', 'ba', 'lead', 'dev', 'tester']

export function CreateWorkspace() {
  const nav = useNavigate()
  const { login, people } = useSession()
  const [name, setName] = useState('')
  const [repoUrl, setRepoUrl] = useState('')
  const [branch, setBranch] = useState('main')
  const [keyMode, setKeyMode] = useState<'generate' | 'paste'>('generate')
  const [genKey, setGenKey] = useState<GeneratedKey>()
  const [privKey, setPrivKey] = useState('')
  const [check, setCheck] = useState<RepoCheck>()
  const [checking, setChecking] = useState(false)
  const [members, setMembers] = useState<Member[]>(() => {
    const me = people.find((p) => p.login === login)
    return [{ login, name: me?.name ?? login, roles: ['pm', 'lead'] }]
  })
  const [install, setInstall] = useState('')
  const [command, setCommand] = useState('npm run dev')
  const [port, setPort] = useState(3000)
  const [err, setErr] = useState<string>()
  const [copied, setCopied] = useState(false)

  const parsed = parseRepoUrl(repoUrl)
  const urlError = repoUrl && !parsed ? 'Chỉ nhận URL SSH, ví dụ git@github.com:owner/repo.git' : undefined
  const key = keyMode === 'generate' ? { keyId: genKey?.keyId } : { sshPrivateKey: privKey }
  const keyReady = keyMode === 'generate' ? !!genKey : looksLikePrivateKey(privKey)
  const devCount = members.filter((m) => m.roles.includes('dev')).length
  const canCreate = name.trim() && parsed && keyReady && check?.ok && devCount > 0

  const resetCheck = () => setCheck(undefined)
  const runCheck = async () => {
    setChecking(true)
    setCheck(await registry.checkRepo(repoUrl, key).catch((e: Error) => ({ ok: false, message: e.message })))
    setChecking(false)
  }
  const create = async () => {
    setErr(undefined)
    try {
      const ws = await registry.createWorkspace({
        name,
        repoUrl,
        defaultBranch: branch,
        ...key,
        members: members.filter((m) => m.login.trim()),
        preview: { install: install || undefined, command, port },
      })
      nav(`/w/${ws.id}`)
    } catch (e) {
      setErr((e as Error).message)
    }
  }
  const setMember = (k: number, m: Partial<Member>) => setMembers((ms) => ms.map((x, j) => (j === k ? { ...x, ...m } : x)))

  return (
    <div className="stack narrow">
      <h1>Tạo workspace</h1>
      <p className="muted">Mỗi workspace gắn đúng một repo git. Agent dùng SSH key của workspace để clone, tạo branch, push và mở PR.</p>

      <section className="card form">
        <h2>1. Thông tin</h2>
        <label>
          Tên workspace
          <input value={name} onChange={(e) => setName(e.target.value)} placeholder="Ví dụ: Cổng nhân sự" />
        </label>
      </section>

      <section className="card form">
        <h2>2. Repo git (bắt buộc)</h2>
        <label>
          URL SSH của repo
          <input
            value={repoUrl}
            onChange={(e) => {
              setRepoUrl(e.target.value)
              resetCheck()
            }}
            placeholder="git@github.com:owner/repo.git"
            aria-invalid={!!urlError}
          />
          {urlError && <span className="error small">{urlError}</span>}
          {parsed && <span className="muted small">Host {parsed.host} · repo {parsed.path}</span>}
        </label>
        <label>
          Nhánh mặc định
          <input value={branch} onChange={(e) => setBranch(e.target.value)} />
        </label>
      </section>

      <section className="card form">
        <h2>3. SSH key để kết nối repo</h2>
        <div className="seg">
          <label className={keyMode === 'generate' ? 'on' : ''}>
            <input type="radio" checked={keyMode === 'generate'} onChange={() => { setKeyMode('generate'); resetCheck() }} /> Tạo key mới (khuyên dùng)
          </label>
          <label className={keyMode === 'paste' ? 'on' : ''}>
            <input type="radio" checked={keyMode === 'paste'} onChange={() => { setKeyMode('paste'); resetCheck() }} /> Dùng private key có sẵn
          </label>
        </div>

        {keyMode === 'generate' ? (
          <div className="stack-s">
            {!genKey ? (
              <button className="btn" onClick={() => registry.generateKey().then(setGenKey)}>Tạo cặp key ed25519</button>
            ) : (
              <>
                <div className="small">Thêm public key này vào repo làm <strong>deploy key</strong> và bật <strong>Allow write access</strong>:</div>
                <pre className="artifact-body">{genKey.publicKey}</pre>
                <div className="row gap wrap small">
                  <button
                    className="btn small"
                    onClick={() => {
                      navigator.clipboard?.writeText(genKey.publicKey).catch(() => {})
                      setCopied(true)
                      setTimeout(() => setCopied(false), 1500)
                    }}
                  >
                    {copied ? 'Đã copy' : 'Copy public key'}
                  </button>
                  {parsed?.webBase && parsed.host === 'github.com' && (
                    <a href={`${parsed.webBase}/settings/keys/new`} target="_blank" rel="noreferrer">Mở trang thêm deploy key ↗</a>
                  )}
                  <span className="muted">Fingerprint {genKey.fingerprint}</span>
                </div>
                <div className="muted small">Private key được giữ trên server (mã hoá), không bao giờ hiện lại.</div>
              </>
            )}
          </div>
        ) : (
          <label>
            Private key (OpenSSH hoặc PEM)
            <textarea
              rows={5}
              value={privKey}
              onChange={(e) => {
                setPrivKey(e.target.value)
                resetCheck()
              }}
              placeholder={'-----BEGIN OPENSSH PRIVATE KEY-----\n...\n-----END OPENSSH PRIVATE KEY-----'}
              spellCheck={false}
            />
            {privKey && !looksLikePrivateKey(privKey) && <span className="error small">Không đúng định dạng private key</span>}
            <span className="muted small">Chỉ gửi một lần, server mã hoá lưu, không trả lại. Nên dùng key riêng cho repo này, không dùng key cá nhân.</span>
          </label>
        )}

        <div className="row gap wrap">
          <button className="btn" disabled={!parsed || !keyReady || checking} onClick={runCheck}>
            {checking ? 'Đang kiểm tra…' : 'Kiểm tra kết nối'}
          </button>
          {check && <span className={check.ok ? 'ok small' : 'error small'}>{check.ok ? '✓ ' : '✗ '}{check.message}</span>}
        </div>
      </section>

      <section className="card form">
        <h2>4. Thành viên và role</h2>
        <p className="muted small">Assigner chia task đều cho các dev, reviewer luôn khác người code. Cần ít nhất một dev.</p>
        <table className="tasks">
          <thead>
            <tr><th>GitHub login</th><th>Tên</th>{ROLES.map((r) => <th key={r}>{ROLE_LABEL[r]}</th>)}<th></th></tr>
          </thead>
          <tbody>
            {members.map((m, k) => (
              <tr key={k}>
                <td><input value={m.login} onChange={(e) => setMember(k, { login: e.target.value.trim() })} list="people" /></td>
                <td><input value={m.name} onChange={(e) => setMember(k, { name: e.target.value })} /></td>
                {ROLES.map((r) => (
                  <td key={r}>
                    <input
                      type="checkbox"
                      checked={m.roles.includes(r)}
                      onChange={(e) => setMember(k, { roles: e.target.checked ? [...m.roles, r] : m.roles.filter((x) => x !== r) })}
                      aria-label={`${m.login} là ${ROLE_LABEL[r]}`}
                    />
                  </td>
                ))}
                <td><button className="btn ghost small" onClick={() => setMembers((ms) => ms.filter((_, j) => j !== k))}>Xoá</button></td>
              </tr>
            ))}
          </tbody>
        </table>
        <datalist id="people">{people.map((p) => <option key={p.login} value={p.login}>{p.name}</option>)}</datalist>
        <div className="row gap">
          <button className="btn small" onClick={() => setMembers((ms) => [...ms, { login: '', name: '', roles: ['dev'] }])}>+ Thêm người</button>
          <span className="muted small">{devCount} dev · {members.filter((m) => m.roles.includes('tester')).length} tester</span>
        </div>
      </section>

      <section className="card form">
        <h2>5. Lệnh chạy thử project</h2>
        <div className="grid3">
          <label>Cài đặt (tuỳ chọn)<input value={install} onChange={(e) => setInstall(e.target.value)} placeholder="npm ci" /></label>
          <label>Chạy<input value={command} onChange={(e) => setCommand(e.target.value)} /></label>
          <label>Cổng<input type="number" value={port} onChange={(e) => setPort(Number(e.target.value))} /></label>
        </div>
      </section>

      <div className="row gap wrap">
        <button className="btn primary" disabled={!canCreate} onClick={create}>Tạo workspace</button>
        {!canCreate && <span className="muted small">Cần tên, repo SSH, SSH key, kiểm tra kết nối thành công và ít nhất một dev.</span>}
        {err && <span className="error small">{err}</span>}
      </div>
    </div>
  )
}
