import { useTick } from '../state/hooks'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import type { Issue, RunState, Status } from '../api'
import { useProject } from '../state/project'
import { TASK_WORKFLOW } from '../api/workflow'
import { useSession } from '../state/session'

/** Vòng xoay nhỏ khi chờ agent hoặc server. */
export function Spinner({ label }: { label?: string }) {
  return (
    <span className="spin-wrap" role="status" aria-live="polite">
      <span className="spinner" aria-hidden="true" />
      {label && <span>{label}</span>}
    </span>
  )
}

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
/** Tiến độ của bước đang chạy: "45%" khi biết thời gian dự kiến, không thì "12s". */
export function stepProgress(run: RunState | undefined, nodeId?: string): string | undefined {
  const st = [...(run?.steps ?? [])].reverse().find((x) => x.status === 'running' && (!nodeId || x.nodeId === nodeId))
  if (!st) return undefined
  const elapsed = Date.now() - Date.parse(st.startedAt)
  if (st.expectedMs) return `${Math.max(1, Math.min(99, Math.round((elapsed / st.expectedMs) * 100)))}%`
  return `${Math.max(0, Math.round(elapsed / 1000))}s`
}

export function StepCell({ run }: { run?: RunState }) {
  useTick(1000)
  if (!run) return null
  if (run.status === 'running') {
    const pct = stepProgress(run, run.currentNode)
    return (
      <span className="step running">
        <Spinner /> {nodeLabel(run.currentNode)} đang chạy{pct ? ` · ${pct}` : ''}
      </span>
    )
  }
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
 *  - Bắt đầu task / Bắt đầu test (chỉ khi dự án bật manual_task_start / manual_test_start)
 *  - Chốt cổng escalation H4/H6/H8 khi hội đồng debate leo thang, H9 khi vượt số vòng, bằng chứng thiếu (người được chờ)
 */
export function ActionButtons({ issue, run, compact }: { issue: Issue; run?: RunState; compact?: boolean }) {
  const { me } = useSession()
  const { api } = useProject()
  const [busy, setBusy] = useState<string>() // nút đang gửi: run | approve | reject
  const [err, setErr] = useState<string>()
  const [rejecting, setRejecting] = useState(false)
  const [comment, setComment] = useState('')
  if (!me || !run) return null

  const act = async (key: string, f: () => Promise<void>) => {
    setBusy(key)
    setErr(undefined)
    try {
      await f()
      setRejecting(false)
      setComment('')
    } catch (e) {
      setErr((e as Error).message)
    } finally {
      setBusy(undefined)
    }
  }

  const isMine = run.waitingFor === me.login
  const node = run.currentNode
  const gate = TASK_WORKFLOW.nodes.find((n) => n.id === node && n.kind === 'gate')

  if (run.status === 'running') return <span className="muted small"><Spinner label={compact ? 'Agent đang chạy' : `${nodeLabel(run.currentNode)} đang chạy… trang tự cập nhật khi xong`} /></span>
  if (!isMine || run.status !== 'waiting' || !gate) return null
  const lastErr = !compact && run.error ? <span className="error small">Lần chạy trước lỗi: {run.error}</span> : null

  if (gate.gateMode === 'trigger') {
    const label = gate.gateRole === 'tester' ? '▶ Bắt đầu test' : '▶ Bắt đầu task'
    const blocked = run.waitingNote?.startsWith('Chờ bug')
    if (blocked) return compact ? null : <span className="muted small">{run.waitingNote}</span>
    return (
      <span className="actions">
        <button className="btn primary" disabled={!!busy} onClick={() => act('run', () => api.startRun(issue.number, me.login))}>
          {busy === 'run' ? <Spinner label="Đang khởi động agent…" /> : label}
        </button>
        {lastErr}
        {err && <span className="error small">{err}</span>}
      </span>
    )
  }

  const texts: Record<string, [string, string, string]> = {
    g3_peer_review: ['✓ Chốt MR, chuyển test', '↩ Request changes', 'Cần sửa gì?'],
    g4_test_signoff: ['✓ Chốt pass', '🐞 Xác nhận bug', 'Mô tả bug (sẽ tạo Bug issue)'],
    escalate: ['▶ Cho chạy tiếp', '✎ Đổi hướng', 'Hướng làm tiếp?'],
    g_solution_review: ['✓ Chốt hướng xử lý', '✎ Yêu cầu đổi hướng', 'Hướng xử lý cần đổi thế nào?'],
    g_evidence: ['✓ Approve evidence, merge', '↩ Change request: test lại', 'Lead thấy sai gì?'],
  }
  const [ok, no, ph] = texts[gate.id] ?? ['Duyệt', 'Từ chối', 'Lý do']

  if (compact)
    return (
      <Link className="btn primary" to={`/tasks/${issue.number}`}>
        Chốt →
      </Link>
    )

  return (
    <span className="actions">
      <button className="btn primary" disabled={!!busy} onClick={() => act('approve', () => api.decideGate(issue.number, gate.id, 'approve', me.login))}>
        {busy === 'approve' ? <Spinner label="Đang gửi…" /> : ok}
      </button>
      {!rejecting ? (
        <button className="btn" disabled={!!busy} onClick={() => setRejecting(true)}>
          {no}
        </button>
      ) : (
        <span className="reject-box">
          <input autoFocus placeholder={ph} value={comment} onChange={(e) => setComment(e.target.value)} />
          <button
            className="btn danger"
            disabled={!!busy || !comment.trim()}
            onClick={() => act('reject', () => api.decideGate(issue.number, gate.id, 'reject', me.login, comment.trim()))}
          >
            {busy === 'reject' ? <Spinner label="Đang gửi…" /> : 'Gửi'}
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
