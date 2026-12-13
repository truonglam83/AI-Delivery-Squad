import { useEffect, useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import { registry, type RepoEntry } from '../api'
import { ago } from '../state/hooks'
import { useSession } from '../state/session'

// Màu ngôn ngữ giống GitHub (một số ngôn ngữ hay gặp)
const LANG_COLOR: Record<string, string> = {
  Python: '#3572A5', TypeScript: '#3178c6', JavaScript: '#f1e05a', Java: '#b07219', Go: '#00ADD8', Kotlin: '#A97BFF',
  'C#': '#178600', PHP: '#4F5D95', Ruby: '#701516', Rust: '#dea584', Swift: '#F05138', Dart: '#00B4AB', HTML: '#e34c26',
  CSS: '#563d7c', Vue: '#41b883', Shell: '#89e051',
}

type Filter = 'all' | 'workspace' | 'private' | 'public'

/** Đăng nhập GitHub: danh sách repo của người dùng, trình bày như tab Repositories trên GitHub. */
export function RepoList() {
  const { user } = useSession()
  const [repos, setRepos] = useState<RepoEntry[]>()
  const [err, setErr] = useState<string>()
  const [q, setQ] = useState('')
  const [filter, setFilter] = useState<Filter>('all')
  useEffect(() => {
    registry.listRepos(user?.login ?? '').then(setRepos).catch((e) => setErr(String(e)))
  }, [user?.login])

  const shown = useMemo(() => {
    const s = q.trim().toLowerCase()
    return (repos ?? [])
      .filter((r) => !s || r.fullName.toLowerCase().includes(s) || (r.description ?? '').toLowerCase().includes(s))
      .filter((r) => filter === 'all' || (filter === 'workspace' ? !!r.workspaceId : filter === 'private' ? r.private : !r.private))
      .sort((a, b) => Number(!!b.workspaceId) - Number(!!a.workspaceId))
  }, [repos, q, filter])

  return (
    <div className="stack">
      <div className="row gh-profile">
        {user && <img className="gh-avatar" src={user.avatarUrl} alt="" width={64} height={64} />}
        <div>
          <h1>{user?.name}</h1>
          <div className="muted">@{user?.login}</div>
        </div>
      </div>

      <div className="gh-tabs">
        <span className="gh-tab active">Repositories <span className="count">{repos?.length ?? '…'}</span></span>
      </div>

      <div className="row wrap gh-filter">
        <input className="gh-search" placeholder="Tìm repo…" value={q} onChange={(e) => setQ(e.target.value)} aria-label="Tìm repo" />
        <select value={filter} onChange={(e) => setFilter(e.target.value as Filter)} aria-label="Lọc repo">
          <option value="all">Tất cả</option>
          <option value="workspace">Đã bật workspace</option>
          <option value="private">Private</option>
          <option value="public">Public</option>
        </select>
      </div>

      {err && <p className="danger">Không đọc được repo từ GitHub: {err}</p>}
      {!repos && !err && <p className="muted">Đang đọc repo từ GitHub…</p>}
      {repos && shown.length === 0 && <p className="muted">Không có repo nào khớp.</p>}

      <ul className="gh-repos">
        {shown.map((r) => (
          <li key={r.fullName} className="gh-repo">
            <div className="gh-repo-main">
              <div className="row wrap">
                {r.workspaceId ? (
                  <Link className="gh-name" to={`/w/${r.workspaceId}`}>{r.fullName}</Link>
                ) : (
                  <a className="gh-name" href={r.webUrl} target="_blank" rel="noreferrer">{r.fullName}</a>
                )}
                <span className="gh-vis">{r.private ? 'Private' : 'Public'}</span>
                {r.archived && <span className="gh-vis warn">Archived</span>}
              </div>
              {r.description && <p className="gh-desc">{r.description}</p>}
              <div className="gh-meta small">
                {r.language && (
                  <span><span className="lang-dot" style={{ background: LANG_COLOR[r.language] ?? '#8b949e' }} /> {r.language}</span>
                )}
                {!!r.stars && <span>☆ {r.stars}</span>}
                {r.updatedAt && <span>Cập nhật {ago(r.updatedAt)}</span>}
                <span>Nhánh {r.defaultBranch}</span>
                {!r.canWrite && <span className="warn">Chỉ đọc</span>}
              </div>
            </div>
            <div>
              {r.workspaceId ? (
                <Link className="btn primary" to={`/w/${r.workspaceId}`}>Mở workspace</Link>
              ) : (
                <span className="btn" aria-disabled="true" title="PM bật repo thành workspace bằng file cấu hình dự án (ADS_PROJECT_FILE)">
                  Chưa bật
                </span>
              )}
            </div>
          </li>
        ))}
      </ul>
    </div>
  )
}
