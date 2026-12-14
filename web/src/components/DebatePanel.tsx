import type { DebateMinutes, DebatePointView, WorkflowDef } from '../api'

const OUTCOME: Record<string, string> = { consensus: 'Đồng thuận', revise: 'Cần sửa', escalate: 'Gọi người chốt' }

function Point({ p }: { p: DebatePointView }) {
  return (
    <li>
      <span className={`sev ${p.severity}`}>{p.severity}</span>
      <b>{p.id}</b> <code>{p.target}</code>: {p.claim}
      <span className="muted"> → {p.suggestion}</span>
    </li>
  )
}

/**
 * Biên bản hội đồng debate: chọn hội đồng (hướng xử lý, code, kết quả test), xem từng vòng agent nào đồng ý hay phản đối,
 * điểm nêu ra, lời bác, kết luận trọng tài và điểm còn mở. Bấm khối ⚖ trên sơ đồ cũng mở đúng hội đồng ở đây.
 */
export function DebatePanel({ def, debates, selected, onSelect }: {
  def: WorkflowDef; debates: DebateMinutes[]; selected?: string; onSelect: (id: string) => void
}) {
  const nodes = def.nodes.filter((n) => n.kind === 'debate')
  const d = debates.find((x) => x.nodeId === selected) ?? debates[debates.length - 1]
  return (
    <section className="card" id="debate-minutes">
      <div className="card-head">
        <h2>⚖ Biên bản hội đồng debate</h2>
        <span className="muted small">agent tranh luận, trọng tài chấm; chỉ gọi người khi không tự chốt được</span>
      </div>
      <div className="debate-tabs" role="tablist">
        {nodes.map((n) => {
          const has = debates.some((x) => x.nodeId === n.id)
          return (
            <button key={n.id} role="tab" aria-selected={d?.nodeId === n.id} className={d?.nodeId === n.id ? 'on' : ''} disabled={!has} onClick={() => onSelect(n.id)}>
              {n.label}{has ? '' : ' · chưa chạy'}
            </button>
          )
        })}
      </div>
      {!d ? (
        <p className="muted">Chưa có hội đồng nào chạy cho task này.</p>
      ) : (
        <div>
          <div className="debate-head">
            <span className="debate-q">{d.question}</span>
            <span className={`outcome ${d.outcome}`}>{OUTCOME[d.outcome] ?? d.outcome}</span>
            {d.confidence != null && <span className="small muted">tin cậy {d.confidence.toFixed(2)}</span>}
            {d.risk && <span className="small muted">· rủi ro {d.risk}</span>}
          </div>
          <p>{d.summary}</p>
          {d.escalation && d.escalation.length > 0 && (
            <p className="small"><b>Vì sao gọi người:</b> {d.escalation.join('; ')}</p>
          )}
          {d.rounds.map((r) => (
            <div key={`${r.cycle ?? 1}-${r.round}`} className="debate-round">
              <h4>Vòng {r.round}{r.cycle && r.cycle > 1 ? ` · lượt ${r.cycle} (sau góp ý của người)` : ''}</h4>
              {r.speeches.map((s, k) => (
                <div key={k} className="speech">
                  <div className="speech-who">
                    {s.agent}<span className={`stance ${s.stance}`}>{s.stance === 'agree' ? 'đồng ý' : 'phản đối'}</span>
                    {s.lens && <span className="small muted">{s.lens}</span>}
                  </div>
                  <div>
                    {s.note}
                    {(s.points.length > 0 || (s.rebuttals?.length ?? 0) > 0) && (
                      <ul>
                        {s.points.map((p) => <Point key={p.id} p={p} />)}
                        {s.rebuttals?.map((b, j) => <li key={`r${j}`}>Bác <b>{b.ref}</b>: {b.reason}</li>)}
                      </ul>
                    )}
                  </div>
                </div>
              ))}
              {r.judgement && (
                <div className="judge">
                  <b>Trọng tài:</b> {r.judgement.summary}
                  {r.judgement.outcome && <span className="muted"> ({OUTCOME[r.judgement.outcome] ?? r.judgement.outcome}{r.judgement.confidence != null ? `, ${r.judgement.confidence.toFixed(2)}` : ''})</span>}
                </div>
              )}
            </div>
          ))}
          {d.unresolved.length > 0 && (
            <div className="debate-round">
              <h4>Điểm còn mở, chờ người chốt</h4>
              <ul>{d.unresolved.map((p) => <Point key={p.id} p={p} />)}</ul>
            </div>
          )}
        </div>
      )}
    </section>
  )
}
