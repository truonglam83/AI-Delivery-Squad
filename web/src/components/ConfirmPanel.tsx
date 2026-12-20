import { useState } from 'react'
import type { Issue, RunState } from '../api'
import { useSession } from '../state/session'
import { useProject } from '../state/project'
import { nodeLabel, Person, Spinner } from './common'
import { AutoTextarea, parseResult, ResultHint, withResultLine } from './ReviewText'

/** Nhãn nút theo cổng: [chốt đi tiếp, yêu cầu sửa]. */
const BUTTONS: Record<string, [string, string]> = {
  g_solution_review: ['✓ Chốt hướng xử lý', '✎ Yêu cầu đổi hướng'],
  g3_peer_review: ['✓ Chốt MR, chuyển test', '↩ Yêu cầu sửa code'],
  g4_test_signoff: ['✓ Chốt pass', '🐞 Xác nhận bug'],
  g_evidence: ['✓ Approve evidence, merge', '↩ Change request: test lại, log bug nếu có'],
  escalate: ['▶ Cho chạy tiếp, gỡ blocked', '✎ Đổi hướng rồi chạy tiếp'],
}

/**
 * Khối "Agent cần bạn chốt": chỉ hiện khi task có label need: confirm (đang dừng ở cổng người).
 * Hiện câu hỏi, lý do agent không tự chạy tiếp, các điểm hội đồng chưa thống nhất kèm đề xuất,
 * và nhận xét agent soạn sẵn để người sửa rồi bấm chốt. Không có label thì task tự chạy, khối này không hiện.
 */
export function ConfirmPanel({ issue, run }: { issue: Issue; run: RunState }) {
  const { me } = useSession()
  const { api } = useProject()
  const c = run.confirm!
  const [text, setText] = useState(() => withResultLine(c.draft ?? "", c.recommendation ?? undefined))
  const [busy, setBusy] = useState<'approve' | 'reject'>()
  const [err, setErr] = useState<string>()
  const mine = !!me && run.waitingFor === me.login
  const [ok, no] = BUTTONS[c.gate] ?? ['✓ Chốt', '↩ Yêu cầu sửa']
  const result = parseResult(text)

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
            Nhận xét gửi kèm (agent soạn sẵn, bạn sửa trực tiếp). Dòng "Kết quả:" quyết định nút Submit: Approve thì chốt, Change request thì agent làm theo đúng nội dung này.
          </label>
          <AutoTextarea id="confirm-text" value={text} onChange={setText} />
          <div className="actions">
            <button
              className={result === 'change_request' ? 'btn warn-btn' : 'btn primary'}
              disabled={!!busy || !result}
              onClick={() => decide(result === 'approve' ? 'approve' : 'reject')}
            >
              {busy ? <Spinner label="Đang gửi…" /> : result === 'change_request' ? no : ok}
            </button>
            <ResultHint result={result} />
            {err && <span className="error small">{err}</span>}
          </div>
        </div>
      ) : (
        <p className="muted small">Đang chờ <Person login={run.waitingFor} /> chốt. Bạn xem được nhưng không chốt thay.</p>
      )}
    </section>
  )
}
