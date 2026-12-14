import type { RunState } from '../api'
import { nodeLabel } from './common'

const DEBATES: Record<string, string> = { debate_solution: 'Hướng xử lý', debate_code: 'Code', debate_test: 'Kết quả test' }
const HOUR = 3600_000

const human = (summary?: string) => !!summary && !summary.startsWith('Tự qua')
const hours = (ms: number) => (ms < HOUR ? `${Math.max(1, Math.round(ms / 60000))} phút` : `${(ms / HOUR).toFixed(1)} giờ`)

/**
 * Đo hiệu quả tự động hoá từ các run: hội đồng nào hay phải gọi người, độ tin cậy, chi phí token mỗi debate,
 * người phải chốt bao nhiêu lần mỗi task và chờ bao lâu ở từng cổng. Có số liệu thì mới chỉnh được luật autonomy.
 */
export function AutomationMetrics({ runs }: { runs: RunState[] }) {
  const debates = runs.flatMap((r) => r.debates ?? [])
  const byNode = Object.keys(DEBATES).map((id) => {
    const ds = debates.filter((d) => d.nodeId === id)
    const steps = runs.flatMap((r) => r.steps.filter((s) => s.nodeId === id && s.tokens))
    const conf = ds.filter((d) => d.confidence != null)
    return {
      id, n: ds.length,
      escalated: ds.filter((d) => d.outcome === 'escalate').length,
      rounds: ds.length ? ds.reduce((s, d) => s + d.rounds.length, 0) / ds.length : 0,
      confidence: conf.length ? conf.reduce((s, d) => s + (d.confidence ?? 0), 0) / conf.length : undefined,
      tokens: steps.length ? steps.reduce((s, x) => s + (x.tokens ?? 0), 0) / steps.length : undefined,
    }
  })
  // Thời gian chờ người ở mỗi cổng: từ bước xong ngay trước đến lúc người chốt
  const waits: Record<string, number[]> = {}
  let touches = 0
  for (const r of runs) {
    r.steps.forEach((s, k) => {
      if (!s.nodeId.startsWith('g') && s.nodeId !== 'escalate') return
      if (!human(s.summary) || !s.endedAt) return
      touches += 1
      const prev = r.steps.slice(0, k).reverse().find((x) => x.endedAt)
      if (prev?.endedAt) (waits[s.nodeId] ??= []).push(new Date(s.endedAt).getTime() - new Date(prev.endedAt).getTime())
    })
  }
  const tasks = runs.length || 1
  const total = debates.length
  const esc = debates.filter((d) => d.outcome === 'escalate').length
  const gates = Object.entries(waits).sort((a, b) => b[1].reduce((x, y) => x + y, 0) / b[1].length - a[1].reduce((x, y) => x + y, 0) / a[1].length)

  return (
    <section className="card">
      <div className="card-head">
        <h2>Hiệu quả tự động hoá</h2>
        <span className="muted small">{runs.length} task · {total} lượt hội đồng debate</span>
      </div>
      <div className="kpis">
        <div className="kpi"><div className="muted small">Debate tự chốt</div><div className="kpi-v">{total ? `${Math.round(((total - esc) / total) * 100)}%` : '—'}</div><div className="muted small">{esc} lần phải gọi người</div></div>
        <div className="kpi"><div className="muted small">Người chốt mỗi task</div><div className="kpi-v">{(touches / tasks).toFixed(1)}</div><div className="muted small">lần, kể cả Lead duyệt evidence</div></div>
        <div className="kpi"><div className="muted small">Chờ người lâu nhất</div><div className="kpi-v">{gates[0] ? nodeLabel(gates[0][0]).split(' · ')[0] : '—'}</div><div className="muted small">{gates[0] ? `trung bình ${hours(gates[0][1].reduce((x, y) => x + y, 0) / gates[0][1].length)}` : 'chưa có'}</div></div>
      </div>
      <div className="grid2">
        <table className="tasks">
          <thead><tr><th>Hội đồng</th><th>Lượt</th><th>Gọi người</th><th>Vòng TB</th><th>Tin cậy TB</th><th>Token TB</th></tr></thead>
          <tbody>
            {byNode.map((d) => (
              <tr key={d.id}>
                <td>⚖ {DEBATES[d.id]}</td>
                <td>{d.n}</td>
                <td>{d.n ? `${d.escalated} (${Math.round((d.escalated / d.n) * 100)}%)` : '—'}</td>
                <td>{d.n ? d.rounds.toFixed(1) : '—'}</td>
                <td>{d.confidence != null ? d.confidence.toFixed(2) : '—'}</td>
                <td>{d.tokens != null ? Math.round(d.tokens).toLocaleString('vi-VN') : '—'}</td>
              </tr>
            ))}
          </tbody>
        </table>
        <table className="tasks">
          <thead><tr><th>Cổng người</th><th>Số lần chốt</th><th>Chờ trung bình</th></tr></thead>
          <tbody>
            {gates.length === 0 && <tr><td colSpan={3} className="muted">Chưa có lần nào người phải chốt</td></tr>}
            {gates.map(([g, ws]) => (
              <tr key={g}><td>{nodeLabel(g)}</td><td>{ws.length}</td><td>{hours(ws.reduce((x, y) => x + y, 0) / ws.length)}</td></tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  )
}
