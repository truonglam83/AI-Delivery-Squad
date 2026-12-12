import { useState } from 'react'
import { Link } from 'react-router-dom'
import type { Issue, RunState, Status } from '../api'
import { useWs } from '../state/workspace'
import { TASK_WORKFLOW } from '../api/workflow'
import { useSession } from '../state/session'
import { allowedAt, CHECK_GATES, parseDecision } from '../api/decision'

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

  if (CHECK_GATES.includes(gate.id) && !compact) return <GateCheck issue={issue} gateId={gate.id} me={me.login} />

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

const NEXT: Record<string, [string, string]> = {
  g_solution_review: ['Test Writer viết test, rồi Dev Agent code', 'Solution Agent đề xuất lại hướng xử lý'],
  g2_dev_accept: ['Review Agent review MR', 'Dev Agent sửa code'],
  g3_peer_review: ['Merge MR, chuyển Need test và assign tester', 'Dev Agent sửa code theo nhận xét'],
  g4_test_signoff: ['Xuất xlsx test case, đóng issue', 'Log bug, Dev Agent sửa'],
  escalate: ['Cho agent sửa tiếp', 'Dừng task'],
}

/** Cổng duyệt bằng Check: agent viết nhận xét vào ô lớn, người đọc rồi Submit. Dòng đầu quyết định đi tiếp hay quay lại. */
function GateCheck({ issue, gateId, me }: { issue: Issue; gateId: string; me: string }) {
  const { api } = useWs()
  const [text, setText] = useState<string>()
  const [checking, setChecking] = useState(false)
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState<string>()
  const parsed = text !== undefined ? parseDecision(text) : undefined
  const decision = parsed && allowedAt(gateId).includes(parsed) ? parsed : undefined
  const [okNext, backNext] = NEXT[gateId] ?? ['Đi tiếp', 'Quay lại']

  const check = async () => {
    setChecking(true)
    setErr(undefined)
    try {
      setText(await api.checkGate(issue.number, gateId, me))
    } catch (e) {
      setErr((e as Error).message)
    } finally {
      setChecking(false)
    }
  }
  const submit = async () => {
    if (!decision || text === undefined) return
    setBusy(true)
    setErr(undefined)
    try {
      await api.decideGate(issue.number, gateId, decision, me, text)
    } catch (e) {
      setErr((e as Error).message)
      setBusy(false)
    }
  }

  if (text === undefined)
    return (
      <div className="gate-check">
        <button className="btn primary" disabled={checking} onClick={check}>
          {checking ? 'Agent đang check…' : '🔍 Check'}
        </button>
        <span className="muted small">{checking ? 'Review Assistant đang đọc nội dung ở trên và viết nhận xét' : 'Agent đọc nội dung ở trên và viết nhận xét, bạn đọc rồi Submit.'}</span>
        {err && <span className="error small">{err}</span>}
      </div>
    )

  return (
    <div className="gate-check open">
      <div className="row between wrap">
        <strong>Nhận xét của Review Assistant</strong>
        <span className="small">
          Kết quả:{' '}
          {decision === 'approve' ? (
            <span className="badge dec-ok">Approve → {okNext}</span>
          ) : decision ? (
            <span className="badge dec-back">{decision === 'reject' ? 'Reject' : 'Change request'} → {backNext}</span>
          ) : (
            <span className="badge warn">Dòng đầu cần là "Kết quả: {allowedAt(gateId).map((d) => (d === 'approve' ? 'Approve' : d === 'reject' ? 'Reject' : 'Change request')).join(' / ')}"</span>
          )}
        </span>
      </div>
      <textarea className="check-text" value={text} onChange={(e) => setText(e.target.value)} rows={Math.min(24, Math.max(10, text.split('\n').length + 1))} />
      <div className="row end">
        {err && <span className="error small">{err}</span>}
        <button className="btn primary" disabled={!decision || busy} onClick={submit}>Submit</button>
      </div>
    </div>
  )
}
