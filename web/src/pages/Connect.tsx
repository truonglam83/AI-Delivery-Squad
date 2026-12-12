import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { registry, type GeneratedKey, type GitConnection } from '../api'
import { looksLikePrivateKey } from '../api/repoUrl'
import { ago } from '../state/hooks'
import { useSession } from '../state/session'

/** Kết nối git cấp hệ thống (PM làm một lần): API để liệt kê repo + SSH key để agent clone/push. */
export function Connect() {
  const nav = useNavigate()
  const { has } = useSession()
  const [current, setCurrent] = useState<GitConnection>()
  const [provider, setProvider] = useState<'github' | 'gitlab'>('github')
  const [mode, setMode] = useState<'app' | 'token'>('app')
  const [appInstalled, setAppInstalled] = useState(false)
  const [account, setAccount] = useState('')
  const [token, setToken] = useState('')
  const [keyMode, setKeyMode] = useState<'generate' | 'paste'>('generate')
  const [genKey, setGenKey] = useState<GeneratedKey>()
  const [privKey, setPrivKey] = useState('')
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState<string>()
  const [copied, setCopied] = useState(false)

  useEffect(() => {
    registry.getConnection().then((c) => {
      setCurrent(c)
      if (c) {
        setProvider(c.provider)
        setMode(c.mode)
        setAccount(c.account)
      }
    })
  }, [])

  const apiReady = mode === 'app' ? (provider === 'github' ? appInstalled || current?.mode === 'app' : false) : token.trim().length > 0
  const keyReady = keyMode === 'generate' ? !!genKey : looksLikePrivateKey(privKey)
  const ready = account.trim() && apiReady && keyReady

  const submit = async () => {
    setBusy(true)
    setErr(undefined)
    try {
      await registry.connect({
        provider,
        mode,
        account,
        token: mode === 'token' ? token : undefined,
        ...(keyMode === 'generate' ? { keyId: genKey?.keyId } : { sshPrivateKey: privKey }),
      })
      nav('/')
    } catch (e) {
      setErr((e as Error).message)
    } finally {
      setBusy(false)
    }
  }

  if (!has('pm')) return <p className="muted">Chỉ PM được cài đặt kết nối git.</p>
  return (
    <div className="stack narrow">
      <h1>Kết nối git</h1>
      <p className="muted">
        Làm một lần cho cả hệ thống. API dùng để lấy danh sách repo và biết ai có quyền trên repo nào. SSH key dùng để agent clone, tạo branch, push và mở MR. Workspace sẽ tự hiện từ các repo SSH key vào được.
      </p>
      {current && (
        <p className="principle small">
          Đang kết nối {current.provider === 'github' ? 'GitHub' : 'GitLab'} · {current.account} · {current.mode === 'app' ? 'GitHub App' : `token …${current.tokenHint}`} · key {current.sshKey.fingerprint.slice(0, 20)}… · từ {ago(current.connectedAt)}. Lưu lại bên dưới sẽ thay kết nối này, workspace đã bật vẫn giữ.
        </p>
      )}

      <section className="card form">
        <h2>1. Nơi chứa repo</h2>
        <div className="seg">
          <label className={provider === 'github' ? 'on' : ''}><input type="radio" checked={provider === 'github'} onChange={() => setProvider('github')} /> GitHub</label>
          <label className={provider === 'gitlab' ? 'on' : ''}><input type="radio" checked={provider === 'gitlab'} onChange={() => { setProvider('gitlab'); setMode('token') }} /> GitLab</label>
        </div>
        <label>
          Org / group hoặc user
          <input value={account} onChange={(e) => setAccount(e.target.value)} placeholder="demo-org" />
        </label>
      </section>

      <section className="card form">
        <h2>2. Quyền đọc danh sách repo (API)</h2>
        <div className="seg">
          {provider === 'github' && (
            <label className={mode === 'app' ? 'on' : ''}><input type="radio" checked={mode === 'app'} onChange={() => setMode('app')} /> GitHub App (khuyên dùng)</label>
          )}
          <label className={mode === 'token' ? 'on' : ''}><input type="radio" checked={mode === 'token'} onChange={() => setMode('token')} /> Access token</label>
        </div>
        {mode === 'app' ? (
          <div className="row gap wrap">
            <button className="btn" onClick={() => setAppInstalled(true)}>{appInstalled || current?.mode === 'app' ? '✓ Đã cài App vào org' : 'Cài GitHub App vào org'}</button>
            <span className="muted small">Chọn repo cho App trên GitHub. App chỉ cần quyền đọc metadata, issue, pull request và collaborator.</span>
          </div>
        ) : (
          <label>
            Access token (chỉ cần quyền đọc repo và collaborator)
            <input type="password" value={token} onChange={(e) => setToken(e.target.value)} placeholder="ghp_… hoặc glpat-…" autoComplete="off" />
            <span className="muted small">Server mã hoá khi lưu, chỉ hiện lại 4 ký tự cuối.</span>
          </label>
        )}
      </section>

      <section className="card form">
        <h2>3. SSH key cho agent</h2>
        <div className="seg">
          <label className={keyMode === 'generate' ? 'on' : ''}><input type="radio" checked={keyMode === 'generate'} onChange={() => setKeyMode('generate')} /> Tạo key mới (khuyên dùng)</label>
          <label className={keyMode === 'paste' ? 'on' : ''}><input type="radio" checked={keyMode === 'paste'} onChange={() => setKeyMode('paste')} /> Dùng private key có sẵn</label>
        </div>
        {keyMode === 'generate' ? (
          <div className="stack-s">
            {!genKey ? (
              <button className="btn" onClick={() => registry.generateKey().then(setGenKey)}>Tạo cặp key ed25519</button>
            ) : (
              <>
                <div className="small">
                  Thêm public key này vào <strong>tài khoản máy (machine user)</strong> có quyền ghi trên các repo cần làm. Deploy key của GitHub chỉ gắn được một repo, nên không dùng cho nhiều repo.
                </div>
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
                  {provider === 'github' && <a href="https://github.com/settings/ssh/new" target="_blank" rel="noreferrer">Mở trang thêm SSH key ↗</a>}
                  <span className="muted">Fingerprint {genKey.fingerprint}</span>
                </div>
              </>
            )}
          </div>
        ) : (
          <label>
            Private key (OpenSSH hoặc PEM)
            <textarea rows={5} value={privKey} onChange={(e) => setPrivKey(e.target.value)} spellCheck={false} placeholder={'-----BEGIN OPENSSH PRIVATE KEY-----\n...\n-----END OPENSSH PRIVATE KEY-----'} />
            {privKey && !looksLikePrivateKey(privKey) && <span className="error small">Không đúng định dạng private key</span>}
            <span className="muted small">Chỉ gửi một lần, server mã hoá lưu, không trả lại.</span>
          </label>
        )}
      </section>

      <div className="row gap wrap">
        <button className="btn primary" disabled={!ready || busy} onClick={submit}>{busy ? 'Đang kết nối và kiểm tra repo…' : 'Kết nối và lấy danh sách repo'}</button>
        {!ready && <span className="muted small">Cần org/user, quyền API và SSH key.</span>}
        {err && <span className="error small">{err}</span>}
      </div>
    </div>
  )
}
