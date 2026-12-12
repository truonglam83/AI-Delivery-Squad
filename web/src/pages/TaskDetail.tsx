import { Link, useParams } from 'react-router-dom'
import { useState } from 'react'
import { API_MODE, type Issue } from '../api'
import { useSession } from '../state/session'
import { useBase, useWs } from '../state/workspace'
import { ActionButtons, Person, StatusBadge, StepCell, TypeBadge } from '../components/common'
import { Artifacts, LogPanel, PreviewPanel, Timeline } from '../components/Panels'
import { WorkflowDiagram } from '../components/WorkflowDiagram'
import { ReviewPanel } from '../components/Review'
import { downloadTestXlsx } from '../components/xlsx'
import { runCases, testSpec } from '../api/mock/testing'
import type { Artifact } from '../api'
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
  const { run, issue } = useRun(n)
  const wf = useWorkflow('task')
  const { issues } = useIssues()
  if (!issue || !run || !wf) return <p className="muted">Đang tải #{n}…</p>

  const names = Object.fromEntries(project.members.map((m) => [m.login, m.name]))
  const children = issues.filter((b) => b.parent === n)
  const totalTokens = run.steps.reduce((s, x) => s + (x.tokens ?? 0), 0)
  // Bản mock dựng lại file xlsx từ spec; backend thật trả URL file trong artifact
  const exportXlsx = (a: Artifact) => {
    const { failCase } = JSON.parse(a.body ?? '{}') as { failCase?: string }
    const spec = testSpec(issue)
    downloadTestXlsx(issue, project, runCases(issue, project, failCase), {
      acIds: Object.fromEntries(spec.map((c) => [c.caseId, c.acIds])),
      technique: Object.fromEntries(spec.map((c) => [c.caseId, c.technique])),
      priority: Object.fromEntries(spec.map((c) => [c.caseId, c.priority])),
    })
  }

  return (
    <div className="stack">
      <div className="crumbs small">
        <Link to={base}>My Tasks</Link> / <Link to={`${base}/issues`}>Task &amp; Bug</Link> / #{n}
      </div>

      <section className="card detail-head">
        <div className="row gap wrap">
          <TypeBadge t={issue.type} />
          <StatusBadge s={issue.status} />
          {issue.labels.filter((l) => l.startsWith('needs')).map((l) => <span key={l} className="badge warn">{l}</span>)}
          <span className="muted small">{issue.milestone}</span>
        </div>
        <h1>
          <span className="muted">#{issue.number}</span> {issue.title}
        </h1>
        {issue.description && <p>{issue.description}</p>}
        <div className="people row gap wrap small">
          <span>Dev: <Person login={issue.assignee} /></span>
          {issue.lead && <span>Lead: <Person login={issue.lead} /></span>}
          <ReviewerField issue={issue} reviewDone={run.nodeStates['g3_peer_review'] === 'done'} />
          <span>Tester: <Person login={issue.tester} />{!issue.testerAssigned && <span className="muted"> (dự kiến, assign khi merge)</span>}</span>
          <span>{issue.points} point</span>
          {issue.branch && <span>Branch: <code>{issue.branch}</code></span>}
          {issue.prNumber && (
            <a href={project.webBase ? `${project.webBase}/pull/${issue.prNumber}` : undefined} target="_blank" rel="noreferrer">PR #{issue.prNumber} ↗</a>
          )}
          <span>Review: lần {issue.reviewRound + 1}/{project.loopLimit}</span>
          <span>Bug: {issue.bugRound}</span>
          {issue.parent && <span>Bug của <Link to={`${base}/tasks/${issue.parent}`}>#{issue.parent}</Link></span>}
        </div>
        <div className="now">
          <div>
            <div className="muted small">{run.status === 'running' ? 'Agent đang làm' : run.status === 'waiting' ? 'Cần người' : 'Trạng thái'}</div>
            <StepCell run={run} />
            {run.waitingFor && run.status === 'waiting' && <span className="small"> · người cần làm: <Person login={run.waitingFor} /></span>}
          </div>
          {!(run.review && run.status === 'waiting') ? <ActionButtons issue={issue} run={run} /> : <a href="#review" className="small" onClick={(e) => { e.preventDefault(); document.querySelector('.card.review')?.scrollIntoView({ behavior: 'smooth' }) }}>Xem nội dung cần duyệt ↓</a>}
        </div>
      </section>

      {run.review && run.status === 'waiting' && <ReviewPanel review={run.review} issue={issue} run={run} />}

      <div className="grid2">
        <section className="card">
          <div className="card-head"><h2>Kết quả agent</h2></div>
          <Artifacts items={run.artifacts} onExport={API_MODE === 'mock' ? exportXlsx : undefined} />
          {children.length > 0 && (
            <>
              <h3>Bug con</h3>
              <ul className="plain">
                {children.map((b) => (
                  <li key={b.number}>
                    <Link to={`${base}/tasks/${b.number}`}>#{b.number} {b.title}</Link> <StatusBadge s={b.status} /> <span className="muted small">{ago(b.statusChangedAt)}</span>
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

      <section className="card">
        <div className="card-head">
          <h2>Workflow</h2>
          <span className="muted small">workflows/task.yaml · repo {project.repo} · {totalTokens.toLocaleString('vi-VN')} token đã dùng</span>
        </div>
        <WorkflowDiagram def={wf} run={run} names={names} />
      </section>

      <section className="card">
        <div className="card-head"><h2>Timeline</h2></div>
        <Timeline steps={run.steps} />
      </section>

      <section className="card">
        <div className="card-head"><h2>Log</h2><span className="muted small">để kiểm tra lại khi cần</span></div>
        <LogPanel logs={run.logs} live={run.status === 'running'} />
      </section>
    </div>
  )
}
