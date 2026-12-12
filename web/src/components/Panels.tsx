import { useEffect, useMemo, useRef, useState } from 'react'
import type { Artifact, Issue, LogLine, ProjectConfig, RunStep } from '../api'
import { useWs } from '../state/workspace'
import { ago, usePreview } from '../state/hooks'
import { nodeLabel } from './common'

const time = (s?: string) => (s ? new Date(s).toLocaleTimeString('vi-VN', { hour: '2-digit', minute: '2-digit', second: '2-digit' }) : '')
const dur = (a: string, b?: string) => {
  if (!b) return ''
  const s = Math.max(0, (new Date(b).getTime() - new Date(a).getTime()) / 1000)
  return s < 1 ? '' : s < 90 ? `${Math.round(s)}s` : s < 5400 ? `${Math.round(s / 60)} phút` : `${Math.round(s / 3600)} giờ`
}

export function Timeline({ steps }: { steps: RunStep[] }) {
  if (!steps.length) return <p className="muted">Chưa có bước nào chạy.</p>
  return (
    <ol className="timeline">
      {[...steps].reverse().map((s) => (
        <li key={s.id} className={`tl-${s.status} ${s.agent ? 'tl-agent' : 'tl-gate'}`}>
          <div className="tl-head">
            <strong>{s.label}</strong>
            {s.model && <span className="chip">{s.model}</span>}
            <span className="muted small">
              {ago(s.startedAt)}
              {s.endedAt && s.agent && dur(s.startedAt, s.endedAt) ? ` · ${dur(s.startedAt, s.endedAt)}` : ''}
              {s.tokens ? ` · ${s.tokens.toLocaleString('vi-VN')} token` : ''}
            </span>
          </div>
          <div className="small">{s.status === 'running' ? <em>Đang chạy…</em> : s.summary}</div>
          {s.subagents && (
            <ul className="subagents">
              {s.subagents.map((x) => (
                <li key={x.id} className={`sa-${x.status}`}>
                  <span className="sa-dot" /> <code>{x.name}</code> {x.status === 'running' ? <em className="muted">đang chạy</em> : <span className="muted">{x.summary}</span>}
                </li>
              ))}
            </ul>
          )}
        </li>
      ))}
    </ol>
  )
}

export function LogPanel({ logs, live }: { logs: LogLine[]; live: boolean }) {
  const [node, setNode] = useState('all')
  const box = useRef<HTMLDivElement>(null)
  const nodes = useMemo(() => [...new Set(logs.map((l) => l.nodeId).filter((n) => n !== '_feedback'))], [logs])
  const shown = logs.filter((l) => node === 'all' || l.nodeId === node)
  useEffect(() => {
    const el = box.current
    if (el) el.scrollTop = el.scrollHeight
  }, [shown.length])
  return (
    <div>
      <div className="row gap">
        <select value={node} onChange={(e) => setNode(e.target.value)}>
          <option value="all">Tất cả bước</option>
          {nodes.map((n) => (
            <option key={n} value={n}>
              {nodeLabel(n)}
            </option>
          ))}
        </select>
        {live && (
          <span className="step running small">
            <span className="pulse" /> live
          </span>
        )}
      </div>
      <div className="log" ref={box}>
        {shown.map((l, k) => (
          <div key={k} className={l.nodeId === '_feedback' ? 'log-fb' : ''}>
            <span className="log-ts">{time(l.ts)}</span>
            <span className="log-node">[{l.nodeId === '_feedback' ? 'góp ý' : l.nodeId}]</span> {l.text}
          </div>
        ))}
        {!shown.length && <div className="muted">Chưa có log.</div>}
      </div>
    </div>
  )
}

const ARTIFACT_ICON: Record<Artifact['kind'], string> = {
  spec: '📄',
  test_cases: '🧪',
  code: '💻',
  pr: '🔀',
  review: '📝',
  test_result: '✅',
  test_report: '📊',
  bug: '🐞',
}

export function Artifacts({ items, onExport }: { items: Artifact[]; onExport?: (a: Artifact) => void }) {
  const [open, setOpen] = useState<number>()
  if (!items.length) return <p className="muted">Chưa có artifact.</p>
  return (
    <ul className="artifacts">
      {items.map((a, k) => (
        <li key={k}>
          <div className="row gap">
            <span>{ARTIFACT_ICON[a.kind]}</span>
            {a.url ? (
              <a href={a.url} target="_blank" rel="noreferrer">
                {a.title}
              </a>
            ) : (
              <span>{a.title}</span>
            )}
            <span className="muted small">{ago(a.createdAt)}</span>
            {a.kind === 'test_report' && !a.url && onExport && (
              <button className="btn small" onClick={() => onExport(a)}>⬇ Tải .xlsx</button>
            )}
            {a.body && a.kind !== 'test_report' && (
              <button className="btn ghost small" onClick={() => setOpen(open === k ? undefined : k)}>
                {open === k ? 'Ẩn' : 'Xem'}
              </button>
            )}
          </div>
          {open === k && <pre className="artifact-body">{a.body}</pre>}
        </li>
      ))}
    </ul>
  )
}

/** Chạy project lên để check code đã xong (branch của PR, hoặc main sau khi merge). */
export function PreviewPanel({ issue, project, mock }: { issue: Issue; project: ProjectConfig; mock: boolean }) {
  const p = usePreview(issue.number)
  const { api } = useWs()
  const [copied, setCopied] = useState(false)
  const [err, setErr] = useState<string>()
  const merged = ['Need test', 'Testing', 'Done'].includes(issue.status)
  const branch = merged ? project.defaultBranch : issue.branch
  if (!branch) return <p className="muted">Chưa có code để chạy. Dev Agent cần chạy xong trước.</p>

  const port = project.preview.port + (issue.number % 100)
  const cmd = project.preview.command.replace(String(project.preview.port), String(port))
  const script = [
    `git fetch origin ${branch}`,
    `git worktree add .preview/${issue.number} origin/${branch}`,
    `cd .preview/${issue.number}`,
    project.preview.install,
    cmd,
  ]
    .filter(Boolean)
    .join('\n')
  const running = p && (p.status === 'starting' || p.status === 'running')

  return (
    <div className="preview">
      <p className="small">
        Chạy code của <code>{branch}</code> trong <code>{project.repo}</code> {merged ? '(đã merge)' : `(PR #${issue.prNumber ?? '—'})`} trên máy để kiểm tra trước khi duyệt.
      </p>
      <div className="row gap">
        {!running ? (
          <button
            className="btn primary"
            onClick={() => api.startPreview(issue.number).catch((e: Error) => setErr(e.message))}
          >
            ▶ Chạy project
          </button>
        ) : (
          <button className="btn" onClick={() => api.stopPreview(issue.number)}>
            ■ Dừng
          </button>
        )}
        {p?.status === 'running' && p.url && (
          <a className="btn" href={p.url} target="_blank" rel="noreferrer">
            Mở {p.url} ↗
          </a>
        )}
        {p?.status === 'starting' && (
          <span className="step running small">
            <span className="pulse" /> đang khởi động…
          </span>
        )}
        {err && <span className="error small">{err}</span>}
      </div>
      {mock && <p className="muted small">Bản mock chỉ mô phỏng log. Khi có server, nút này chạy thật trên máy chạy Workspace.</p>}
      {p && p.logs.length > 0 && <pre className="log term">{p.logs.join('\n')}</pre>}
      <details>
        <summary className="small">Hoặc tự chạy bằng lệnh</summary>
        <pre className="artifact-body">{script}</pre>
        <button
          className="btn ghost small"
          onClick={() => {
            navigator.clipboard?.writeText(script)
            setCopied(true)
            setTimeout(() => setCopied(false), 1500)
          }}
        >
          {copied ? 'Đã copy' : 'Copy lệnh'}
        </button>
      </details>
    </div>
  )
}
