import { Link, useParams } from 'react-router-dom'
import { useState } from 'react'
import { API_MODE, type Issue } from '../api'
import { useSession } from '../state/session'
import { useBase, useWs } from '../state/workspace'
import { ActionButtons, Person, StatusBadge, StepCell, TypeBadge } from '../components/common'
import { ConfirmPanel } from '../components/ConfirmPanel'
import { Artifacts, LogPanel, PreviewPanel, Timeline } from '../components/Panels'
import { WorkflowDiagram } from '../components/WorkflowDiagram'
import { DebatePanel } from '../components/DebatePanel'
import { ago, useIssues, useRun, useTick, useWorkflow } from '../state/hooks'

function ReviewerField({ issue, reviewDone }: { issue: Issue; reviewDone: boolean }) {
  const { project, api } = useWs()
  const { me } = useSession()
  const [err, setErr] = useState<string>()
  const canEdit = me?.login === issue.assignee && !reviewDone && issue.status !== 'Done'
  const options = project.members.filter((m) => m.login !== issue.assignee && (m.roles.includes('dev') || m.roles.includes('lead')))
  if (!canEdit)
    return (
      <span>
        Reviewer: <Person login={issue.reviewer} />
      </span>
    )
  return (
    <span className="row gap">
      Reviewer:
      <select
        value={issue.reviewer}
        title="Assigner gợi ý, dev có thể đổi. Reviewer được add vào MR sau khi Review Agent đạt"
        onChange={(e) => api.setReviewer(issue.number, e.target.value, me!.login).then(() => setErr(undefined), (x: Error) => setErr(x.message))}
      >
        {options.map((m) => (
          <option key={m.login} value={m.login}>{m.login}</option>
        ))}
      </select>
      <span className="muted">(gợi ý, bạn đổi được)</span>
      {err && <span className="error">{err}</span>}
    </span>
  )
}

export function TaskDetail() {
  const { project } = useWs()
  const base = useBase()
  useTick(10000)
  const n = Number(useParams().n)
  const [debate, setDebate] = useState<string>()
  const { run, issue } = useRun(n)
  const wf = useWorkflow('task')
  const { issues } = useIssues()
  if (!issue || !run || !wf) return <p className="muted">Đang tải #{n}…</p>

  const names = Object.fromEntries(project.members.map((m) => [m.login, m.name]))
  const children = issues.filter((b) => b.parent === n)
  const totalTokens = run.steps.reduce((s, x) => s + (x.tokens ?? 0), 0)
  // Chỉ dừng ở chỗ có label need: confirm; còn lại agent tự chạy tiếp
  const confirm = run.status === 'waiting' && !!run.confirm
  // Mặc định mở biên bản của hội đồng vừa gọi người (cổng đang chờ), không thì hội đồng chạy gần nhất
  const GATE_DEBATE: Record<string, string> = { g_solution_review: 'debate_solution', g3_peer_review: 'debate_code', g4_test_signoff: 'debate_test' }
  const defaultDebate = (run.currentNode && GATE_DEBATE[run.currentNode]) || run.debates?.[run.debates.length - 1]?.nodeId

  return (
    <div className="stack">
      <div className="crumbs small">
        <Link to={base}>My Tasks</Link> / <Link to={`${base}/issues`}>Task &amp; Bug</Link> / #{n}
      </div>

      <section className="card detail-head">
        <div className="row gap wrap">
          <TypeBadge t={issue.type} />
          <StatusBadge s={issue.status} />
          {issue.labels.filter((l) => l.startsWith('need')).map((l) => <span key={l} className="badge warn">{l}</span>)}
          {issue.labels.includes('blocked') && <span className="badge block">blocked</span>}
          <span className="muted small">{issue.milestone}</span>
        </div>
        <h1>
          <span className="muted">#{issue.number}</span> {issue.title}
        </h1>
        {issue.description && <p>{issue.description}</p>}
        <div className="people row gap wrap small">
          <span>Dev: <Person login={issue.assignee} /></span>
          <ReviewerField issue={issue} reviewDone={run.nodeStates['g3_peer_review'] === 'done'} />
          <span>Tester: <Person login={issue.tester} />{!issue.testerAssigned && <span className="muted"> (dự kiến, assign khi merge)</span>}</span>
          <span>{issue.points} point</span>
          {issue.branch && <span>Branch: <code>{issue.branch}</code></span>}
          {issue.prNumber && (
            <a href={project.webBase ? `${project.webBase}/pull/${issue.prNumber}` : undefined} target="_blank" rel="noreferrer">PR #{issue.prNumber} ↗</a>
          )}
          <span>Review: lần {issue.reviewRound + 1}/{project.loopLimit}</span>
          <span>Bug: {issue.bugRound}</span>
          {issue.parent && <span>Bug của <Link to={`${base}/tasks/${issue.parent}`}>#{issue.parent}</Link>{issue.prNumber ? ` · MR #${issue.prNumber} link về #${issue.parent}` : ''}</span>}
        </div>
        {!confirm && (
          <div className="now">
            <div>
              <div className="muted small">
                {run.status === 'running' ? 'Agent đang tự chạy, không cần người' : run.status === 'waiting' ? (run.waitingFor ? 'Chờ bấm bắt đầu' : 'Xếp hàng, agent sẽ tự chạy') : 'Trạng thái'}
              </div>
              <StepCell run={run} />
              {run.waitingFor && run.status === 'waiting' && <span className="small"> · người bấm: <Person login={run.waitingFor} /></span>}
            </div>
            <ActionButtons issue={issue} run={run} />
          </div>
        )}
      </section>

      {confirm && <ConfirmPanel key={`${run.confirm!.gate}-${run.steps.length}`} issue={issue} run={run} />}

      <section className="card">
        <div className="card-head">
          <h2>Workflow</h2>
          <span className="muted small">workflows/task.yaml · repo {project.repo} · {totalTokens.toLocaleString('vi-VN')} token đã dùng</span>
        </div>
        <WorkflowDiagram def={wf} run={run} names={names} selected={debate ?? defaultDebate} onSelect={(id) => {
          setDebate(id)
          document.getElementById('debate-minutes')?.scrollIntoView({ behavior: 'smooth', block: 'nearest' })
        }} />
      </section>

      <DebatePanel def={wf} debates={run.debates ?? []} selected={debate ?? defaultDebate} onSelect={setDebate} />

      <div className="grid2">
        <section className="card">
          <div className="card-head"><h2>Log trực tiếp</h2></div>
          <LogPanel logs={run.logs} live={run.status === 'running'} />
        </section>
        <section className="card">
          <div className="card-head"><h2>Timeline</h2></div>
          <Timeline steps={run.steps} />
        </section>
      </div>

      <div className="grid2">
        <section className="card">
          <div className="card-head"><h2>Artifact</h2></div>
          <Artifacts items={run.artifacts} />
          {children.length > 0 && (
            <>
              <h3>Bug con</h3>
              <p className="muted small">
                Mỗi bug có MR sửa riêng, link về issue này. Issue chỉ đóng khi mọi bug đã đóng
                {children.some((b) => b.status !== 'Done') ? ` (còn ${children.filter((b) => b.status !== 'Done').length} bug mở).` : '.'}
              </p>
              <ul className="plain">
                {children.map((b) => (
                  <li key={b.number}>
                    <Link to={`${base}/tasks/${b.number}`}>#{b.number} {b.title}</Link> <StatusBadge s={b.status} />
                    {b.prNumber && (
                      <>
                        {' '}<a className="small" href={project.webBase ? `${project.webBase}/pull/${b.prNumber}` : undefined} target="_blank" rel="noreferrer">MR #{b.prNumber} ↗</a>
                      </>
                    )}
                    {' '}<span className="muted small">{ago(b.statusChangedAt)}</span>
                  </li>
                ))}
              </ul>
            </>
          )}
        </section>
        <section className="card">
          <div className="card-head"><h2>Chạy thử project</h2></div>
          <PreviewPanel issue={issue} project={project} mock={API_MODE === 'mock'} />
        </section>
      </div>
    </div>
  )
}
