import { useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import { STATUSES, type Issue, type RunState } from '../api'
import { useBase, useWs } from '../state/workspace'
import { nodeLabel, Person, StatusBadge, StepCell, TypeBadge } from '../components/common'
import { ago, useIssues, useTick } from '../state/hooks'
import { AutomationMetrics } from '../components/AutomationMetrics'

const DAY = 86400_000
const GATES = ['g_solution_review', 'g3_peer_review', 'g4_test_signoff', 'g_evidence', 'escalate']

function isStuck(i: Issue, r?: RunState) {
  if (i.status === 'Done') return false
  const since = Date.now() - new Date(i.statusChangedAt).getTime()
  const gateWait = r?.status === 'waiting' && GATES.includes(r.currentNode ?? '')
  return since > 2 * DAY || (gateWait && since > DAY)
}

/* ---------- Biểu đồ cột theo ngày (một series, có tooltip) ---------- */

function DailyBars({ title, data, color, unit, stock }: { title: string; data: { day: Date; v: number }[]; color: string; unit: string; stock?: boolean }) {
  const [hover, setHover] = useState<number>()
  const W = 420
  const H = 150
  const padL = 26
  const padB = 22
  const padT = 10
  const max = Math.max(1, ...data.map((d) => d.v))
  const ticks = max <= 4 ? Array.from({ length: max + 1 }, (_, k) => k) : [0, Math.round(max / 2), max]
  const bw = (W - padL) / data.length
  const barW = Math.min(16, Math.max(4, bw * 0.55))
  const y = (v: number) => padT + (H - padT - padB) * (1 - v / max)
  const fmt = (d: Date) => d.toLocaleDateString('vi-VN', { day: '2-digit', month: '2-digit' })
  const total = data.reduce((s, d) => s + d.v, 0)
  const h = hover !== undefined ? data[hover] : undefined

  return (
    <figure className="chart">
      <figcaption>
        <strong>{title}</strong> <span className="muted small">14 ngày gần nhất</span>
      </figcaption>
      <div className="chart-box">
        <svg viewBox={`0 0 ${W} ${H}`} width="100%" role="img" aria-label={title} onMouseLeave={() => setHover(undefined)}>
          {ticks.map((t) => (
            <g key={t}>
              <line x1={padL} x2={W} y1={y(t)} y2={y(t)} className="grid" />
              <text x={padL - 6} y={y(t) + 4} textAnchor="end" className="axis">{t}</text>
            </g>
          ))}
          {data.map((d, k) => {
            const x = padL + k * bw + (bw - barW) / 2
            const top = y(d.v)
            const base = y(0)
            const r = Math.min(4, (base - top) / 2, barW / 2)
            const path = d.v
              ? `M${x},${base} L${x},${top + r} Q${x},${top} ${x + r},${top} L${x + barW - r},${top} Q${x + barW},${top} ${x + barW},${top + r} L${x + barW},${base} Z`
              : ''
            return (
              <g key={k} onMouseEnter={() => setHover(k)}>
                <rect x={padL + k * bw} y={padT} width={bw} height={H - padT - padB} fill="transparent" />
                {path && <path d={path} fill={color} opacity={hover === undefined || hover === k ? 1 : 0.45} />}
                {(k % 3 === 0 || k === data.length - 1) && (
                  <text x={x + barW / 2} y={H - 6} textAnchor="middle" className="axis">{fmt(d.day)}</text>
                )}
              </g>
            )
          })}
        </svg>
        {h && hover !== undefined && (
          <div className="tooltip" style={{ left: `${((padL + hover * bw + bw / 2) / W) * 100}%` }}>
            <div className="muted small">{fmt(h.day)}</div>
            <strong>{h.v}</strong> {unit}
          </div>
        )}
      </div>
      <div className="muted small">{stock ? `Hiện tại: ${data[data.length - 1]?.v ?? 0} ${unit}` : `Tổng: ${total} ${unit}`}</div>
    </figure>
  )
}

/* ---------- Trang ---------- */

export function Overview() {
  const { project } = useWs()
  const base = useBase()
  useTick()
  const { issues, runs } = useIssues()
  const [milestone, setMilestone] = useState('')
  const [person, setPerson] = useState('')
  const [type, setType] = useState('')

  const milestones = useMemo(() => [...new Set(issues.map((i) => i.milestone).filter(Boolean) as string[])], [issues])
  const filtered = issues
    .filter((i) => !milestone || i.milestone === milestone)
    .filter((i) => !type || i.type === type)
    .filter((i) => !person || [i.assignee, i.reviewer, i.tester].includes(person))

  const count = (f: (i: Issue) => boolean) => filtered.filter(f).length
  const done = count((i) => i.status === 'Done')
  const kpis = [
    { label: 'Tổng issue', v: filtered.length },
    { label: 'Hoàn thành', v: filtered.length ? `${Math.round((done / filtered.length) * 100)}%` : '—', sub: `${done} Done` },
    { label: 'Đang làm', v: count((i) => i.status === 'In progress') },
    { label: 'Chờ review', v: count((i) => i.status === 'In review') },
    { label: 'Chờ test / đang test', v: count((i) => i.status === 'Need test' || i.status === 'Testing') },
    { label: 'Bug mở', v: count((i) => i.type === 'bug' && i.status !== 'Done') },
    { label: 'Bị kẹt', v: count((i) => isStuck(i, runs[i.number])), warn: true, sub: '>2 ngày hoặc cổng chờ >24h' },
  ]

  const days = useMemo(() => {
    const today = new Date()
    today.setHours(0, 0, 0, 0)
    return Array.from({ length: 14 }, (_, k) => new Date(today.getTime() - (13 - k) * DAY))
  }, [])
  const doneSeries = days.map((d) => ({
    day: d,
    v: filtered.filter((i) => i.doneAt && new Date(i.doneAt) >= d && new Date(i.doneAt).getTime() < d.getTime() + DAY).length,
  }))
  const bugSeries = days.map((d) => {
    const end = d.getTime() + DAY
    return {
      day: d,
      v: filtered.filter((i) => i.type === 'bug' && new Date(i.createdAt).getTime() < end && (!i.doneAt || new Date(i.doneAt).getTime() >= end)).length,
    }
  })

  const load = project.members
    .filter((m) => m.roles.includes('dev') || m.roles.includes('tester'))
    .map((m) => {
      const open = issues.filter((i) => i.status !== 'Done')
      const dev = open.filter((i) => i.assignee === m.login && ['Todo', 'In progress', 'In review'].includes(i.status))
      return {
        m,
        devTasks: dev.length,
        points: dev.reduce((s, i) => s + i.points, 0),
        reviews: open.filter((i) => i.reviewer === m.login && i.status === 'In review').length,
        tests: open.filter((i) => i.tester === m.login && ['Need test', 'Testing'].includes(i.status)).length,
      }
    })
  const maxPts = Math.max(1, ...load.map((l) => l.points))

  const active = issues.filter((i) => runs[i.number]?.status === 'running' || (runs[i.number]?.status === 'waiting' && i.status !== 'Done'))
  const running = active.filter((i) => runs[i.number]?.status === 'running')

  return (
    <div className="stack">
      <div className="row between wrap">
        <h1>PM Overview <span className="muted small">{project.repo}</span></h1>
        <div className="filters">
          <select value={milestone} onChange={(e) => setMilestone(e.target.value)}>
            <option value="">Mọi milestone</option>
            {milestones.map((m) => <option key={m}>{m}</option>)}
          </select>
          <select value={person} onChange={(e) => setPerson(e.target.value)}>
            <option value="">Mọi người</option>
            {project.members.map((m) => <option key={m.login} value={m.login}>{m.name}</option>)}
          </select>
          <select value={type} onChange={(e) => setType(e.target.value)}>
            <option value="">Task + Bug</option>
            <option value="task">Task</option>
            <option value="bug">Bug</option>
          </select>
        </div>
      </div>

      <div className="kpis">
        {kpis.map((k) => (
          <div key={k.label} className={`kpi ${k.warn && Number(k.v) > 0 ? 'kpi-warn' : ''}`}>
            <div className="muted small">{k.label}</div>
            <div className="kpi-v">{k.v}</div>
            {k.sub && <div className="muted small">{k.sub}</div>}
          </div>
        ))}
      </div>

      <AutomationMetrics runs={filtered.filter((i) => i.type === 'task').map((i) => runs[i.number]).filter(Boolean)} />

      <div className="grid2">
        <section className="card">
          <DailyBars title="Issue Done mỗi ngày" data={doneSeries} color="var(--series-1)" unit="issue Done" />
        </section>
        <section className="card">
          <DailyBars title="Bug đang mở cuối ngày" data={bugSeries} color="var(--series-2)" unit="bug mở" stock />
        </section>
      </div>

      <section className="card">
        <div className="card-head">
          <h2>Board</h2>
          <span className="muted small">Theo label status: * trên GitHub</span>
        </div>
        <div className="board">
          {STATUSES.map((s) => {
            const col = filtered.filter((i) => i.status === s)
            return (
              <div key={s} className="board-col">
                <div className="board-head">
                  <StatusBadge s={s} /> <span className="count">{col.length}</span>
                </div>
                {col.map((i) => {
                  const r = runs[i.number]
                  return (
                    <Link key={i.number} to={`${base}/tasks/${i.number}`} className={`board-card ${isStuck(i, r) ? 'stuck' : ''}`}>
                      <div className="row between small">
                        <span className="muted">#{i.number}</span>
                        <TypeBadge t={i.type} />
                      </div>
                      <div className="board-title">{i.title}</div>
                      <div className="small"><StepCell run={r} /></div>
                      <div className="row between small">
                        <Person login={i.assignee} />
                        {isStuck(i, r) && <span className="badge warn">kẹt {ago(i.statusChangedAt)}</span>}
                      </div>
                    </Link>
                  )
                })}
              </div>
            )
          })}
        </div>
      </section>

      <div className="grid2">
        <section className="card">
          <div className="card-head">
            <h2>Tải theo người</h2>
            <span className="muted small">Assigner chia dev theo point đang mở thấp nhất</span>
          </div>
          <table className="tasks">
            <thead>
              <tr><th>Người</th><th>Task dev</th><th>Point mở</th><th>PR chờ review</th><th>Chờ/đang test</th></tr>
            </thead>
            <tbody>
              {load.map((l) => (
                <tr key={l.m.login}>
                  <td><Person login={l.m.login} /> <span className="muted small">{l.m.roles.join(', ')}</span></td>
                  <td>{l.devTasks}</td>
                  <td>
                    <div className="meter"><span style={{ width: `${(l.points / maxPts) * 100}%` }} /></div>
                    <span className="small">{l.points}</span>
                  </td>
                  <td>{l.reviews}</td>
                  <td>{l.tests}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>

        <section className="card">
          <div className="card-head">
            <h2>Agent đang chạy <span className="count">{running.length}</span></h2>
            <span className="muted small">và {active.length - running.length} workflow đang chờ người</span>
          </div>
          <ul className="plain runs">
            {active
              .sort((a, b) => Number(runs[b.number]?.status === 'running') - Number(runs[a.number]?.status === 'running'))
              .map((i) => {
                const r = runs[i.number]
                return (
                  <li key={i.number}>
                    <Link to={`${base}/tasks/${i.number}`}>#{i.number} {i.title}</Link>
                    <div className="small row gap">
                      <StepCell run={r} />
                      {r?.status === 'waiting' && r.waitingFor && <span className="muted">· {r.waitingFor}</span>}
                      {r?.status === 'running' && <span className="muted">· {nodeLabel(r.currentNode)}</span>}
                    </div>
                  </li>
                )
              })}
            {!active.length && <li className="muted">Không có workflow nào đang chạy.</li>}
          </ul>
        </section>
      </div>
    </div>
  )
}
