import { useState } from 'react'
import type { Issue, RunState } from '../api'
import { useSession } from '../state/session'
import { useWs } from '../state/workspace'
import { nodeLabel, Person, Spinner } from './common'

/** Nhãn nút theo cổng: [chốt đi tiếp, yêu cầu sửa]. */
const BUTTONS: Record<string, [string, string]> = {
  g_solution_review: ['✓ Chốt hướng xử lý', '✎ Yêu cầu đổi hướng'],
  g3_peer_review: ['✓ Chốt merge', '↩ Yêu cầu sửa code'],
  g4_test_signoff: ['✓ Chốt pass', '🐞 Xác nhận bug'],
  g_evidence: ['✓ Approve evidence, Done', '↩ Thiếu evidence, chạy lại test'],
  escalate: ['▶ Cho chạy tiếp', '■ Dừng task'],
}

/**
 * Khối "Agent cần bạn chốt": chỉ hiện khi task có label need: confirm (đang dừng ở cổng người).
 * Hiện câu hỏi, lý do agent không tự chạy tiếp, các điểm hội đồng chưa thống nhất kèm đề xuất,
 * và nhận xét agent soạn sẵn để người sửa rồi bấm chốt. Không có label thì task tự chạy, khối này không hiện.
 */
export function ConfirmPanel({ issue, run }: { issue: Issue; run: RunState }) {
  const { me } = useSession()
  const { api } = useWs()
  const c = run.confirm!
  const [text, setText] = useState(c.draft ?? '')
  const [busy, setBusy] = useState<'approve' | 'reject'>()
  const [err, setErr] = useState<string>()
  const mine = !!me && run.waitingFor === me.login
  const [ok, no] = BUTTONS[c.gate] ?? ['✓ Chốt', '↩ Yêu cầu sửa']

  const decide = async (d: 'approve' | 'reject') => {
    setBusy(d)
    setErr(undefined)
    try {
      await api.decideGate(issue.number, c.gate, d, me!.login, text.trim() || undefined)
    } catch (e) {
      setErr((e as Error).message)
    } finally {
      setBusy(undefined)
    }
  }

  return (
    <section className="card confirm">
      <div className="row gap wrap">
        <span className="badge warn">need: confirm</span>
        <strong>Agent cần bạn chốt · {nodeLabel(c.gate)}</strong>
        <span className="muted small">
          người chốt: <Person login={run.waitingFor} />
        </span>
      </div>
      <h3>{c.question}</h3>
      {c.reasons.length > 0 && (
        <>
          <div className="muted small">Vì sao agent không tự chạy tiếp</div>
          <ul className="reasons">
            {c.reasons.map((r) => (
              <li key={r}>{r}</li>
            ))}
          </ul>
        </>
      )}
      {c.summary && <p className="small">{c.summary}</p>}
      {c.gate === 'g_evidence' && (
        <p>
          {c.evidenceUrl ? (
            <a className="btn" href={c.evidenceUrl} target="_blank" rel="noreferrer">📦 Mở evidence trên git ↗</a>
          ) : (
            <span className="muted small">Chưa có link evidence trên git (chạy local): xem gói evidence trong comment của issue.</span>
          )}
        </p>
      )}
      {c.points.length > 0 && (
        <table className="tasks points">
          <thead>
            <tr>
              <th>Điểm</th>
              <th>Chỗ</th>
              <th>Vấn đề</th>
              <th>Agent đề xuất</th>
            </tr>
          </thead>
          <tbody>
            {c.points.map((p) => (
              <tr key={p.id}>
                <td className="nowrap">
                  {p.id} <span className={`badge ${p.severity === 'blocker' ? 'warn' : ''}`}>{p.severity}</span>
                </td>
                <td><code>{p.target}</code></td>
                <td>{p.claim}</td>
                <td>{p.suggestion}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      {c.recommendation && (
        <p className="small">
          Hội đồng nghiêng về: <strong>{c.recommendation === 'approve' ? 'chốt đi tiếp' : 'yêu cầu sửa'}</strong>
        </p>
      )}
      {mine ? (
        <div className="stack">
          <label className="muted small" htmlFor="confirm-text">
            Nhận xét gửi kèm (agent soạn sẵn, bạn sửa trực tiếp). Yêu cầu sửa thì agent làm theo đúng nội dung này.
          </label>
          <textarea id="confirm-text" rows={5} value={text} onChange={(e) => setText(e.target.value)} />
          <div className="actions">
            <button className="btn primary" disabled={!!busy} onClick={() => decide('approve')}>
              {busy === 'approve' ? <Spinner label="Đang gửi…" /> : ok}
            </button>
            <button className="btn" disabled={!!busy || !text.trim()} onClick={() => decide('reject')}>
              {busy === 'reject' ? <Spinner label="Đang gửi…" /> : no}
            </button>
            {err && <span className="error small">{err}</span>}
          </div>
        </div>
      ) : (
        <p className="muted small">Đang chờ <Person login={run.waitingFor} /> chốt. Bạn xem được nhưng không chốt thay.</p>
      )}
    </section>
  )
}
