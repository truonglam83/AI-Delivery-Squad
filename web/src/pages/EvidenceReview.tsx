import { useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import type { Issue, RunState } from '../api'
import { useSession } from '../state/session'
import { useBase, useWs } from '../state/workspace'
import { Person, Spinner } from '../components/common'
import { ago, useIssues } from '../state/hooks'

const OUTCOME: Record<string, string> = { consensus: 'đồng thuận', revise: 'cần sửa', escalate: 'gọi người' }

/** Thời điểm task bắt đầu chờ ở cổng: bước cuối cùng trước khi dừng. */
function waitingSince(r: RunState): string | undefined {
  const done = r.steps.filter((s) => s.endedAt)
  return done[done.length - 1]?.endedAt
}

/**
 * Trang của Lead: mọi task đang chờ duyệt evidence (H11). Lead mở link evidence trên git, xem nhanh kết quả 3 hội đồng
 * debate và phần còn thiếu, rồi approve một hoặc nhiều task một lượt. Task thiếu evidence không được chọn sẵn.
 */
export function EvidenceReview() {
  const { me } = useSession()
  const { api } = useWs()
  const base = useBase()
  const { issues, runs, reload } = useIssues()
  const [picked, setPicked] = useState<Set<number>>()
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState<string>()

  const rows = useMemo(
    () =>
      issues
        .filter((i) => runs[i.number]?.status === 'waiting' && runs[i.number]?.currentNode === 'g_evidence')
        .map((i) => ({ i, r: runs[i.number], missing: (runs[i.number].confirm?.reasons ?? []).filter((x) => x.startsWith('Thiếu')) })),
    [issues, runs],
  )
  const mine = (r: RunState) => !!me && r.waitingFor === me.login
  const chosen = picked ?? new Set(rows.filter((x) => mine(x.r) && x.missing.length === 0).map((x) => x.i.number))
  const toggle = (n: number) => {
    const s = new Set(chosen)
    if (s.has(n)) s.delete(n)
    else s.add(n)
    setPicked(s)
  }

  const approve = async (ns: number[]) => {
    setBusy(true)
    setErr(undefined)
    try {
      for (const n of ns) await api.decideGate(n, 'g_evidence', 'approve', me!.login, 'Lead đã review evidence, approve Done')
      setPicked(new Set())
      await reload()
    } catch (e) {
      setErr((e as Error).message)
    } finally {
      setBusy(false)
    }
  }

  const ready = [...chosen].filter((n) => rows.some((x) => x.i.number === n && mine(x.r)))
  return (
    <div className="stack">
      <div className="hello">
        <h1>Duyệt evidence</h1>
        <p className="muted small">
          Đầu ra cuối luôn là người: tester đã chốt H8, evidence đã đẩy lên git. Lead mở link xem, approve thì task mới Done.
          Thiếu evidence thì mở task để yêu cầu chạy lại test.
        </p>
      </div>
      <section className="card">
        <div className="card-head">
          <h2>Chờ Lead duyệt ({rows.length})</h2>
          <button className="btn primary" disabled={busy || ready.length === 0} onClick={() => approve(ready)}>
            {busy ? <Spinner /> : '✓'} Approve {ready.length} task đã chọn
          </button>
        </div>
        {err && <p className="danger small">{err}</p>}
        {rows.length === 0 ? (
          <p className="muted">Không có task nào chờ duyệt evidence.</p>
        ) : (
          <table className="tasks evidence-table">
            <thead>
              <tr>
                <th />
                <th>Task</th>
                <th>Evidence</th>
                <th>Hội đồng debate</th>
                <th>Còn thiếu</th>
                <th>Chờ</th>
                <th />
              </tr>
            </thead>
            <tbody>
              {rows.map(({ i, r, missing }) => (
                <Row key={i.number} i={i} r={r} missing={missing} base={base} mine={mine(r)} checked={chosen.has(i.number)}
                  onToggle={() => toggle(i.number)} onApprove={() => approve([i.number])} busy={busy} />
              ))}
            </tbody>
          </table>
        )}
      </section>
    </div>
  )
}

function Row({ i, r, missing, base, mine, checked, onToggle, onApprove, busy }: {
  i: Issue; r: RunState; missing: string[]; base: string; mine: boolean; checked: boolean; onToggle: () => void; onApprove: () => void; busy: boolean
}) {
  const since = waitingSince(r)
  return (
    <tr className={missing.length ? 'warn-row' : ''}>
      <td><input type="checkbox" aria-label={`Chọn #${i.number}`} checked={checked} disabled={!mine} onChange={onToggle} /></td>
      <td>
        <Link to={`${base}/tasks/${i.number}`}>#{i.number} {i.title}</Link>
        <div className="small muted">dev <Person login={i.assignee} /> · tester <Person login={i.tester} />{i.prNumber ? ` · MR #${i.prNumber}` : ''}</div>
      </td>
      <td>
        {r.confirm?.evidenceUrl ? <a href={r.confirm.evidenceUrl} target="_blank" rel="noreferrer">📦 Mở trên git ↗</a> : <span className="muted small">chưa có link</span>}
        {r.confirm?.summary && <div className="small muted">{r.confirm.summary}</div>}
      </td>
      <td className="small">
        {(r.debates ?? []).map((d) => (
          <div key={d.nodeId}><span className={`outcome ${d.outcome}`}>{OUTCOME[d.outcome] ?? d.outcome}</span> {d.nodeId.replace('debate_', '')}{d.confidence != null ? ` · ${d.confidence.toFixed(2)}` : ''}</div>
        ))}
      </td>
      <td className="small">{missing.length ? missing.map((m) => <div key={m}>{m}</div>) : <span className="muted">đủ</span>}</td>
      <td className="small muted nowrap">{since ? ago(since) : ''}</td>
      <td>
        {mine ? <button className="btn" disabled={busy} onClick={onApprove}>✓ Approve</button> : <span className="small muted">chờ <Person login={r.waitingFor} /></span>}
      </td>
    </tr>
  )
}
