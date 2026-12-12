import { Link } from 'react-router-dom'
import type { Issue, ProjectRun, RunState } from '../api'
import { TaskTable } from '../components/TaskTable'
import { ago, useIssues, useTick } from '../state/hooks'
import { ROLE_LABEL, useSession } from '../state/session'

const STAGE_LABEL: Record<ProjectRun['stage'], string> = {
  ingest: 'Đang đọc tài liệu',
  debate: 'PM ⇄ BA đang debate',
  g1: 'Chờ duyệt yêu cầu (G1)',
  tech_lead: 'Tech Lead Agent đang lập task',
  g1b: 'Chờ Lead duyệt danh sách task (G1b)',
  issues_created: 'Đã tạo issue',
}

function Section({ title, hint, issues, runs, empty }: { title: string; hint?: string; issues: Issue[]; runs: Record<number, RunState>; empty: string }) {
  return (
    <section className="card">
      <div className="card-head">
        <h2>
          {title} <span className="count">{issues.length}</span>
        </h2>
        {hint && <span className="muted small">{hint}</span>}
      </div>
      <TaskTable issues={issues} runs={runs} empty={empty} />
    </section>
  )
}

export function MyTasks() {
  useTick()
  const { me, has } = useSession()
  const { issues, runs, projectRuns } = useIssues()
  if (!me) return null
  const open = issues.filter((i) => i.status !== 'Done')
  const waitingMe = open.filter((i) => runs[i.number]?.status === 'waiting' && runs[i.number]?.waitingFor === me.login)
  const byPriority = (a: Issue, b: Issue) => Number(waitingMe.includes(b)) - Number(waitingMe.includes(a)) || a.number - b.number

  return (
    <div className="stack">
      <div className="hello">
        <h1>Xin chào {me.name}</h1>
        <p className="muted">
          Vai trò: {me.roles.map((r) => ROLE_LABEL[r]).join(', ')} ·{' '}
          {waitingMe.length ? <strong className="accent">{waitingMe.length} việc đang chờ bạn</strong> : 'Không có việc nào đang chờ bạn'}
        </p>
      </div>

      {has('pm', 'ba', 'lead') && (
        <section className="card">
          <div className="card-head">
            <h2>Tài liệu và yêu cầu</h2>
            <span className="muted small">Tầng Dự án: tài liệu → debate → G1 → Tech Lead → issue</span>
          </div>
          <table className="tasks">
            <thead>
              <tr><th>Tài liệu</th><th>Giai đoạn</th><th>Debate</th><th>Cập nhật</th><th></th></tr>
            </thead>
            <tbody>
              {projectRuns.map((p) => (
                <tr key={p.id} className={p.waitingFor === me.login ? 'need-me' : ''}>
                  <td>📄 {p.document}</td>
                  <td>{STAGE_LABEL[p.stage]}</td>
                  <td className="muted">{p.debateRound} vòng</td>
                  <td className="muted small">{ago(p.updatedAt)}</td>
                  <td>
                    {p.waitingFor === me.login && <span className="muted small">Duyệt ở graph Dự án (đang làm ở luồng agent/skill)</span>}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>
      )}

      {has('dev') && (
        <>
          <Section
            title="Task và bug được giao cho tôi"
            hint="Bấm Run để Dev Agent sinh code, sau đó bạn duyệt (G2)"
            issues={open.filter((i) => i.assignee === me.login && ['Todo', 'In progress', 'In review'].includes(i.status)).sort(byPriority)}
            runs={runs}
            empty="Chưa có task nào được giao."
          />
          <Section
            title="PR chờ tôi review"
            hint="Cổng G3, sau khi Review Agent chấm điểm"
            issues={open.filter((i) => i.reviewer === me.login && i.status === 'In review')}
            runs={runs}
            empty="Không có PR nào chờ bạn review."
          />
        </>
      )}

      {has('tester') && (
        <Section
          title="Chờ test và đang test"
          hint="Bấm Run QA Runner, xem kết quả rồi xác nhận Pass hoặc log bug (G4)"
          issues={open.filter((i) => i.tester === me.login && ['Ready for test', 'Testing'].includes(i.status)).sort(byPriority)}
          runs={runs}
          empty="Không có issue nào chờ bạn test."
        />
      )}

      {has('lead') && (
        <>
          <Section
            title="Cần Lead xử lý"
            hint="Gắn needs: lead khi review hoặc bug lặp quá 3 lần"
            issues={open.filter((i) => i.needsLead)}
            runs={runs}
            empty="Không có issue nào cần Lead."
          />
          <Section
            title="Đang chờ người (toàn dự án)"
            issues={open.filter((i) => runs[i.number]?.status === 'waiting' && runs[i.number]?.waitingFor && ['g2_dev_accept', 'g3_peer_review', 'g4_test_signoff'].includes(runs[i.number]?.currentNode ?? ''))}
            runs={runs}
            empty="Không có cổng nào đang chờ."
          />
        </>
      )}

      {has('pm', 'ba') && !has('dev', 'tester') && (
        <p className="muted">
          Xem toàn cảnh tiến độ ở <Link to="/overview">PM Overview</Link>.
        </p>
      )}
    </div>
  )
}
