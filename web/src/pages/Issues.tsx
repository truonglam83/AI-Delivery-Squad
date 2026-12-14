import { useMemo, useState } from 'react'
import { STATUSES, type Status } from '../api'
import { TaskTable } from '../components/TaskTable'
import { useIssues, useTick } from '../state/hooks'
import { useSession } from '../state/session'

export function Issues() {
  useTick()
  const { me } = useSession()
  const { issues, runs } = useIssues()
  const [q, setQ] = useState('')
  const [status, setStatus] = useState<Status | ''>('')
  const [type, setType] = useState<'' | 'task' | 'bug'>('')
  const [person, setPerson] = useState('')
  const [milestone, setMilestone] = useState('')
  const [mine, setMine] = useState(false)
  const [confirm, setConfirm] = useState(false)

  const people = useMemo(() => [...new Set(issues.flatMap((i) => [i.assignee, i.reviewer, i.tester]).filter(Boolean) as string[])].sort(), [issues])
  const milestones = useMemo(() => [...new Set(issues.map((i) => i.milestone).filter(Boolean) as string[])], [issues])

  const rel = (login: string) => (i: (typeof issues)[number]) => i.assignee === login || i.reviewer === login || i.tester === login
  const shown = issues
    .filter((i) => !q || `#${i.number} ${i.title}`.toLowerCase().includes(q.toLowerCase()))
    .filter((i) => !status || i.status === status)
    .filter((i) => !type || i.type === type)
    .filter((i) => !milestone || i.milestone === milestone)
    .filter((i) => !person || rel(person)(i))
    .filter((i) => !mine || (me && rel(me.login)(i)))
    .filter((i) => !confirm || i.needsConfirm)
    .sort((a, b) => STATUSES.indexOf(a.status) - STATUSES.indexOf(b.status) || a.number - b.number)

  return (
    <div className="stack">
      <h1>Task &amp; Bug</h1>
      <div className="filters">
        <input placeholder="Tìm theo # hoặc tiêu đề" value={q} onChange={(e) => setQ(e.target.value)} />
        <select value={status} onChange={(e) => setStatus(e.target.value as Status | '')}>
          <option value="">Mọi trạng thái</option>
          {STATUSES.map((s) => <option key={s}>{s}</option>)}
        </select>
        <select value={type} onChange={(e) => setType(e.target.value as '' | 'task' | 'bug')}>
          <option value="">Task + Bug</option>
          <option value="task">Task</option>
          <option value="bug">Bug</option>
        </select>
        <select value={person} onChange={(e) => setPerson(e.target.value)}>
          <option value="">Mọi người</option>
          {people.map((p) => <option key={p}>{p}</option>)}
        </select>
        <select value={milestone} onChange={(e) => setMilestone(e.target.value)}>
          <option value="">Mọi milestone</option>
          {milestones.map((m) => <option key={m}>{m}</option>)}
        </select>
        <label className="small"><input type="checkbox" checked={mine} onChange={(e) => setMine(e.target.checked)} /> Liên quan tới tôi</label>
        <label className="small"><input type="checkbox" checked={confirm} onChange={(e) => setConfirm(e.target.checked)} /> Chỉ need: confirm</label>
        <span className="muted small">{shown.length} / {issues.length}</span>
      </div>
      <section className="card">
        <TaskTable issues={shown} runs={runs} empty="Không có issue khớp bộ lọc." />
      </section>
    </div>
  )
}
