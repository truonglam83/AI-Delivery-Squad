import type { Issue, ReviewPacket, RunState } from '../api'
import { ActionButtons, nodeLabel, Person } from './common'
import { TASK_WORKFLOW } from '../api/workflow'

/** Nội dung đầy đủ (hướng xử lý, review, báo cáo test) agent đã post lên git.
 *  Workspace chỉ hiện tóm tắt, link sang git và nút Check / Submit. */
export function ReviewPanel({ review, issue, run }: { review: ReviewPacket; issue: Issue; run: RunState }) {
  const isTrigger = TASK_WORKFLOW.nodes.find((x) => x.id === review.gate)?.gateMode === 'trigger'
  return (
    <section className="card review">
      <div className="card-head">
        <h2>{isTrigger ? 'Cần bạn làm' : 'Cần duyệt'} · {nodeLabel(review.gate)}</h2>
        <span className="small">
          {isTrigger ? 'người cần làm' : 'người duyệt'}: <Person login={run.waitingFor} />
          {review.request && <> · gửi từ <Person login={review.request.from} /></>}
        </span>
      </div>
      <p className="ask">{review.ask}</p>

      {review.summary && review.summary.length > 0 && (
        <ul className="rv-summary">{review.summary.map((l, k) => <li key={k}>{l}</li>)}</ul>
      )}

      {review.links && review.links.length > 0 && (
        <div className="rv-block mr-link">
          {review.links.map((l) => (
            <a key={l.label} className="btn" href={l.url} target="_blank" rel="noreferrer">Xem {l.label.charAt(0).toLowerCase() + l.label.slice(1)} ↗</a>
          ))}
          <span className="muted small">Nội dung đầy đủ và thảo luận nằm trên git.</span>
        </div>
      )}

      <div className="rv-actions">
        <ActionButtons issue={issue} run={run} />
      </div>
    </section>
  )
}
