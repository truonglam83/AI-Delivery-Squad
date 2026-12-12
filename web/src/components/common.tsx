import { useState } from 'react'
import { Link } from 'react-router-dom'
import type { Issue, RunState, Status } from '../api'
import { useWs } from '../state/workspace'
import { TASK_WORKFLOW } from '../api/workflow'
import { useSession } from '../state/session'

export const STATUS_CLASS: Record<Status, string> = {
  Todo: 'st-todo',
  'In progress': 'st-progress',
  'In review': 'st-review',
  'Need test': 'st-ready',
  Testing: 'st-testing',
  Done: 'st-done',
}

export function StatusBadge({ s }: { s: Status }) {
  return <span className={`badge ${STATUS_CLASS[s]}`}>{s}</span>
}

export function TypeBadge({ t }: { t: Issue['type'] }) {
  return <span className={`badge type-${t}`}>{t === 'bug' ? 'Bug' : 'Task'}</span>
}

export function Person({ login, label }: { login?: string; label?: string }) {
  if (!login) return <span className="muted">—</span>
  return (
    <span className="person" title={label ? `${label}: ${login}` : login}>
      <span className="avatar">{login.slice(0, 1).toUpperCase()}</span>
      {login}
    </span>
  )
}

export const nodeLabel = (id?: string) => TASK_WORKFLOW.nodes.find((n) => n.id === id)?.label ?? id ?? ''

/** Mô tả bước hiện tại + agent đang chạy. */
export function StepCell({ run }: { run?: RunState }) {
  if (!run) return null
  if (run.status === 'running')
    return (
      <span className="step running">
        <span className="pulse" /> {nodeLabel(run.currentNode)} đang chạy
      </span>
    )
  if (run.status === 'waiting')
    return (
      <span className="step waiting" title={run.waitingNote}>
        ⏸ {run.waitingNote ?? nodeLabel(run.currentNode)}
      </span>
    )
  if (run.status === 'done') return <span className="step done">✓ Hoàn tất</span>
  return <span className="muted">Chưa chạy</span>
}

/**
 * Nút hành động đúng người, đúng bước:
 *  - Run Dev Agent (dev được giao, Todo / được yêu cầu sửa)
 *  - Run QA Runner (tester, Need test)
 *  - Duyệt cổng G2/G3/G4 (người được chờ)
 */
export function ActionButtons({ issue, run, compact }: { issue: Issue; run?: RunState; compact?: boolean }) {
  const { me } = useSession()
  const { api, ws } = useWs()
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState<string>()
  const [rejecting, setRejecting] = useState(false)
  const [comment, setComment] = useState('')
  if (!me || !run) return null

  const act = async (f: () => Promise<void>) => {
    setBusy(true)
    setErr(undefined)
    try {
      await f()
      setRejecting(false)
      setComment('')
    } catch (e) {
      setErr((e as Error).message)
    } finally {
      setBusy(false)
    }
  }

  const isMine = run.waitingFor === me.login
  const node = run.currentNode
  const gate = TASK_WORKFLOW.nodes.find((n) => n.id === node && n.kind === 'gate')

  if (run.status === 'running') return compact ? null : <span className="muted small">Agent đang chạy…</span>
  if (!isMine || run.status !== 'waiting' || !gate) return null

  if (gate.gateMode === 'trigger') {
    const label = gate.gateRole === 'tester' ? '▶ Run QA Runner' : '▶ Run Dev Agent'
    const blocked = run.waitingNote?.startsWith('Chờ bug')
    if (blocked) return compact ? null : <span className="muted small">{run.waitingNote}</span>
    return (
      <span className="actions">
        <button className="btn primary" disabled={busy} onClick={() => act(() => api.startRun(issue.number, me.login))}>
          {label}
        </button>
        {err && <span className="error small">{err}</span>}
      </span>
    )
  }

  const texts: Record<string, [string, string, string]> = {
    g2_dev_accept: ['✓ Duyệt code trên MR', '✎ Yêu cầu Dev Agent sửa', 'Dev Agent cần sửa gì?'],
    g3_peer_review: ['✓ Approve và merge', '↩ Request changes', 'Cần sửa gì?'],
    g4_test_signoff: ['✓ Pass hết', '🐞 Xác nhận bug', 'Mô tả bug (sẽ tạo Bug issue)'],
    escalate: ['▶ Cho chạy tiếp', '■ Dừng issue', 'Lý do dừng'],
    g_solution_review: ['✓ Duyệt hướng xử lý', '✎ Yêu cầu đổi hướng', 'Hướng xử lý cần đổi thế nào?'],
  }
  const [ok, no, ph] = texts[gate.id] ?? ['Duyệt', 'Từ chối', 'Lý do']

  if (compact)
    return (
      <Link className="btn primary" to={`/w/${ws.id}/tasks/${issue.number}`}>
        Duyệt →
      </Link>
    )

  return (
    <span className="actions">
      <button className="btn primary" disabled={busy} onClick={() => act(() => api.decideGate(issue.number, gate.id, 'approve', me.login))}>
        {ok}
      </button>
      {!rejecting ? (
        <button className="btn" disabled={busy} onClick={() => setRejecting(true)}>
          {no}
        </button>
      ) : (
        <span className="reject-box">
          <input autoFocus placeholder={ph} value={comment} onChange={(e) => setComment(e.target.value)} />
          <button
            className="btn danger"
            disabled={busy || !comment.trim()}
            onClick={() => act(() => api.decideGate(issue.number, gate.id, 'reject', me.login, comment.trim()))}
          >
            Gửi
          </button>
          <button className="btn ghost" onClick={() => setRejecting(false)}>
            Huỷ
          </button>
        </span>
      )}
      {err && <span className="error small">{err}</span>}
    </span>
  )
}
