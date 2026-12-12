import { Link, useParams } from 'react-router-dom'
import { API_MODE } from '../api'
import { useBase, useWs } from '../state/workspace'
import { ActionButtons, Person, StatusBadge, StepCell, TypeBadge } from '../components/common'
import { Artifacts, LogPanel, PreviewPanel, Timeline } from '../components/Panels'
import { WorkflowDiagram } from '../components/WorkflowDiagram'
import { ago, useIssues, useRun, useTick, useWorkflow } from '../state/hooks'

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
          <span>Reviewer: <Person login={issue.reviewer} /></span>
          <span>Tester: <Person login={issue.tester} /></span>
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
          <ActionButtons issue={issue} run={run} />
        </div>
      </section>

      <section className="card">
        <div className="card-head">
          <h2>Workflow</h2>
          <span className="muted small">workflows/task.yaml · repo {project.repo} · {totalTokens.toLocaleString('vi-VN')} token đã dùng</span>
        </div>
        <WorkflowDiagram def={wf} run={run} names={names} />
      </section>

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
    </div>
  )
}
