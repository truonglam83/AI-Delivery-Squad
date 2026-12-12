import { useState } from 'react'
import type { ChangedFile, Issue, ReviewFindingView, ReviewPacket, RunState } from '../api'
import { ActionButtons, nodeLabel, Person } from './common'
import { CHECK_GATES } from '../api/decision'
import { TASK_WORKFLOW } from '../api/workflow'

const CHANGE: Record<ChangedFile['change'], [string, string]> = {
  add: ['Thêm', 'ch-add'],
  modify: ['Sửa', 'ch-mod'],
  delete: ['Xoá', 'ch-del'],
}

function Diff({ text }: { text: string }) {
  return (
    <pre className="diff">
      {text.split('\n').map((l, k) => (
        <div key={k} className={l.startsWith('+') ? 'd-add' : l.startsWith('-') ? 'd-del' : l.startsWith('@@') ? 'd-hunk' : ''}>
          {l || ' '}
        </div>
      ))}
    </pre>
  )
}

function Files({ files, withDiff }: { files: ChangedFile[]; withDiff: boolean }) {
  return (
    <div className="files">
      {files.map((f, k) => {
        const head = (
          <>
            <span className={`ch ${CHANGE[f.change][1]}`}>{CHANGE[f.change][0]}</span>
            <code className="fpath">{f.path}</code>
            {f.additions !== undefined && (
              <span className="small"><span className="plus">+{f.additions}</span> <span className="minus">−{f.deletions}</span></span>
            )}
            {f.reason && <span className="muted small freason">{f.reason}</span>}
          </>
        )
        return withDiff && f.diff ? (
          <details key={f.path} className="file" open={k < 2}>
            <summary>{head}</summary>
            <Diff text={f.diff} />
          </details>
        ) : (
          <div key={f.path} className="file row-file">{head}</div>
        )
      })}
    </div>
  )
}

function Findings({ title, items }: { title: string; items: ReviewFindingView[] }) {
  return (
    <>
      <h4 className="small">{title}</h4>
      <table className="tasks small">
        <thead><tr><th>File</th><th>Vấn đề</th><th>Cách sửa</th></tr></thead>
        <tbody>
          {items.map((f, k) => (
            <tr key={k} className={f.severity === 'blocker' ? 'need-me' : ''}>
              <td><code>{f.file}{f.line ? `:${f.line}` : ''}</code></td>
              <td>{f.problem}</td>
              <td className="muted">{f.fix}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </>
  )
}

export function ReviewPanel({ review, issue, run }: { review: ReviewPacket; issue: Issue; run: RunState }) {
  const { solution, files, implementation, aiReview, testRun, testSpec, pullRequest, loops } = review
  const [zoom, setZoom] = useState<string>()
  const withDiff = !!files?.some((f) => f.diff)
  const isTrigger = TASK_WORKFLOW.nodes.find((x) => x.id === review.gate)?.gateMode === 'trigger'
  return (
    <section className="card review">
      <div className="card-head">
        <h2>{isTrigger ? 'Cần bạn làm' : 'Cần duyệt'} · {nodeLabel(review.gate)}</h2>
        <span className="small">
          {isTrigger ? 'người cần làm' : 'người duyệt'}: <Person login={run.waitingFor} />
          {pullRequest && (
            <>
              {' · '}
              <a href={pullRequest.url} target="_blank" rel="noreferrer">MR #{pullRequest.number} ↗</a> <code>{pullRequest.branch}</code>
            </>
          )}
        </span>
      </div>
      <p className="ask">{review.ask}</p>

      {review.request && (
        <div className="rv-block">
          <h3>Lời nhắn của <Person login={review.request.from} /></h3>
          <pre className="feedback request">{review.request.text}</pre>
        </div>
      )}

      {pullRequest && (review.gate === 'dev_fix' || review.gate === 'g3_peer_review') && (
        <div className="rv-block mr-link">
          <a className="btn" href={pullRequest.url ? `${pullRequest.url}/files` : undefined} target="_blank" rel="noreferrer">
            Xem file đã đổi trên MR #{pullRequest.number} ↗
          </a>
          <span className="muted small">Diff, comment từng dòng xem trực tiếp trên GitHub/GitLab.</span>
        </div>
      )}

      {review.feedback && (
        <div className="rv-block">
          <h3>Nhận xét của reviewer</h3>
          <pre className="feedback">{review.feedback}</pre>
        </div>
      )}

      {solution && (
        <div className="rv-block">
          <h3>Hướng xử lý</h3>
          <p>{solution.approach}</p>
          <p className="small">
            Ảnh hưởng: <span className={`badge ${solution.impact === 'high' ? 'warn' : ''}`}>{solution.impact === 'high' ? 'cao' : 'thấp'}</span>{' '}
            <span className="muted">{solution.impactReasons.join(' · ')}</span>
          </p>
          {solution.openQuestions.length > 0 && (
            <div className="small">
              <strong>Câu hỏi mở:</strong>
              <ul>{solution.openQuestions.map((q) => <li key={q}>{q}</li>)}</ul>
            </div>
          )}
        </div>
      )}

      {aiReview && (
        <div className="rv-block">
          <h3>
            Review Agent: <span className={aiReview.status === 'PASSED' ? 'ok' : 'danger'}>{aiReview.status === 'PASSED' ? '✓ Đạt' : '✗ Không đạt'}</span>
            <span className="muted small"> · {aiReview.checklist.filter((c) => c.pass).length}/{aiReview.checklist.length} mục đạt · {aiReview.blockers.length} lỗi chặn</span>
          </h3>
          <p className="small">{aiReview.summary}</p>
          <ul className="small check">
            {aiReview.checklist.map((c) => (
              <li key={c.id}>
                <span className={c.pass ? 'ok' : 'danger'}>{c.pass ? '✓' : '✗'}</span> {c.label} <code className="muted">{c.id}</code>
                {c.note && <span className="muted"> · {c.note}</span>}
              </li>
            ))}
          </ul>
          {aiReview.blockers.length > 0 && <Findings title="Lỗi chặn merge" items={aiReview.blockers} />}
          {aiReview.suggestions.length > 0 && <Findings title="Gợi ý (không chặn)" items={aiReview.suggestions} />}
        </div>
      )}

      {implementation && (
        <div className="rv-block">
          <h3>
            Test: <span className={implementation.testPassed ? 'ok' : 'danger'}>{implementation.testPassed ? '✓ pass' : '✗ fail'}</span>{' '}
            <code className="small">{implementation.testCommand}</code>
          </h3>
          <p className="small">{implementation.summary}</p>
          <table className="tasks small">
            <thead><tr><th>AC</th><th>Bằng chứng</th></tr></thead>
            <tbody>
              {implementation.acEvidence.map((a) => <tr key={a.ac}><td><code>{a.ac}</code></td><td>{a.evidence}</td></tr>)}
            </tbody>
          </table>
        </div>
      )}

      {testSpec && (
        <div className="rv-block">
          <h3>Test case dạng spec ({testSpec.length})</h3>
          <table className="tasks small">
            <thead><tr><th>Case</th><th>AC</th><th>Kỹ thuật</th><th>Các bước</th><th>Mong đợi</th><th>Ưu tiên</th></tr></thead>
            <tbody>
              {testSpec.map((c) => (
                <tr key={c.caseId}>
                  <td><code>{c.caseId}</code> {c.title}</td>
                  <td><code>{c.acIds.join(', ')}</code></td>
                  <td>{c.technique}</td>
                  <td><ol className="steps">{c.steps.map((x) => <li key={x}>{x}</li>)}</ol></td>
                  <td>{c.expected}</td>
                  <td>{c.priority}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <p className="muted small">Sau khi H8 Approve, agent W4 xuất file xlsx test case, ảnh chụp đã khoanh nằm ở cột Evidence.</p>
        </div>
      )}

      {testRun && (
        <div className="rv-block">
          <h3>
            Kết quả test: <span className={testRun.verdict === 'pass' ? 'ok' : 'danger'}>{testRun.verdict === 'pass' ? 'tất cả pass' : `${testRun.executions.filter((e) => e.result !== 'pass').length} case fail`}</span>
          </h3>
          <table className="tasks small">
            <thead><tr><th>Case</th><th>Kết quả</th><th>Mong đợi</th><th>Thực tế</th><th>Evidence</th></tr></thead>
            <tbody>
              {testRun.executions.map((e) => (
                <tr key={e.caseId} className={e.result !== 'pass' ? 'need-me' : ''}>
                  <td><code>{e.caseId}</code> {e.title}</td>
                  <td className={e.result === 'pass' ? 'ok' : 'danger'}>{e.result}</td>
                  <td>{e.expected}</td>
                  <td>{e.actual}</td>
                  <td>
                    {e.screenshots?.length ? (
                      e.screenshots.map((src, k) => (
                        <button key={k} className="shot" onClick={() => setZoom(src)} title="Bấm để phóng to">
                          <img src={src} alt={`Ảnh chụp ${e.caseId}`} />
                        </button>
                      ))
                    ) : (
                      <span className="muted">{e.evidence}</span>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          <p className="muted small">Ảnh do QA Runner chụp, khung đỏ là chỗ được test. Approve thì agent W4 xuất file xlsx test case, nằm ở "Kết quả agent".</p>
        </div>
      )}

      {zoom && (
        <div className="lightbox" onClick={() => setZoom(undefined)}>
          <img src={zoom} alt="Ảnh chụp" />
        </div>
      )}

      {loops && (
        <div className="rv-block">
          <h3>Các vòng đã lặp</h3>
          <ul className="small">{loops.map((l, k) => <li key={k}>{l}</li>)}</ul>
        </div>
      )}

      {files && files.length > 0 && (
        <div className="rv-block">
          <h3>{withDiff ? `File đã đổi (${files.length})` : `File sẽ đổi (${files.length})`}</h3>
          <Files files={files} withDiff={withDiff} />
        </div>
      )}

      {review.checklist.length > 0 && !CHECK_GATES.includes(review.gate) && (
        <div className="rv-block">
          <h3>Bạn nên tự kiểm tra</h3>
          <ul className="small check">{review.checklist.map((c) => <li key={c}>☐ {c}</li>)}</ul>
        </div>
      )}

      <div className="rv-actions">
        <ActionButtons issue={issue} run={run} />
      </div>
    </section>
  )
}
