import { Link } from 'react-router-dom'
import type { Issue, RunState } from '../api'
import { ago } from '../state/hooks'
import { useSession } from '../state/session'
import { useBase } from '../state/workspace'
import { ActionButtons, Person, StatusBadge, StepCell, TypeBadge } from './common'

export function TaskTable({ issues, runs, empty, showPeople = true }: { issues: Issue[]; runs: Record<number, RunState>; empty?: string; showPeople?: boolean }) {
  const { me } = useSession()
  const base = useBase()
  if (!issues.length) return <p className="muted empty">{empty ?? 'Không có gì ở đây.'}</p>
  return (
    <table className="tasks">
      <thead>
        <tr>
          <th>#</th>
          <th>Tiêu đề</th>
          <th>Trạng thái</th>
          <th>Bước workflow / agent</th>
          {showPeople && <th>Dev</th>}
          {showPeople && <th>Reviewer</th>}
          {showPeople && <th>Tester</th>}
          <th>Cập nhật</th>
          <th></th>
        </tr>
      </thead>
      <tbody>
        {issues.map((i) => {
          const r = runs[i.number]
          const mine = r?.waitingFor === me?.login && r?.status === 'waiting'
          return (
            <tr key={i.number} className={mine ? 'need-me' : ''}>
              <td className="num">#{i.number}</td>
              <td>
                <Link to={`${base}/tasks/${i.number}`} className="title">{i.title}</Link>
                <div className="row gap small">
                  <TypeBadge t={i.type} />
                  {i.parent && <span className="muted">của #{i.parent}</span>}
                  {i.needsConfirm && <span className="badge warn">need: confirm</span>}
                  {i.needsLead && <span className="badge warn">needs: lead</span>}
                  {i.labels.includes('blocked') && <span className="badge block">blocked</span>}
                  <span className="muted">{i.points} pt</span>
                </div>
              </td>
              <td><StatusBadge s={i.status} /></td>
              <td><StepCell run={r} /></td>
              {showPeople && <td><Person login={i.assignee} label="Dev" /></td>}
              {showPeople && <td><Person login={i.reviewer} label="Reviewer" /></td>}
              {showPeople && <td><Person login={i.tester} label="Tester" /></td>}
              <td className="muted small nowrap">{ago(i.statusChangedAt)}</td>
              <td className="nowrap"><ActionButtons issue={i} run={r} compact /></td>
            </tr>
          )
        })}
      </tbody>
    </table>
  )
}
