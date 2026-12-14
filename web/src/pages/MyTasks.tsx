import { Link } from 'react-router-dom'
import type { Issue, ProjectRun, RunState } from '../api'
import { ProjectGate } from '../components/ProjectGate'
import { StartProject } from '../components/StartProject'
import { Spinner } from '../components/common'
import { TaskTable } from '../components/TaskTable'
import { ago, useIssues, useTick } from '../state/hooks'
import { ROLE_LABEL, useSession } from '../state/session'
import { useBase, useWs } from '../state/workspace'

const STAGE_LABEL: Record<ProjectRun['stage'], string> = {
  ingest: 'Agent đang đọc tài liệu',
  debate: 'Hội đồng agent đang debate',
  g1: 'Hội đồng leo thang: chờ người chốt yêu cầu (G1)',
  tech_lead: 'Tech Lead Agent đang lập task',
  plan_debate: 'Hội đồng agent debate kế hoạch',
  g1b: 'Hội đồng leo thang: chờ Lead chốt kế hoạch (G1b)',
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
  const { me, has, login, user } = useSession()
  const { ws, api } = useWs()
  const base = useBase()
  const { issues, runs, projectRuns, reload } = useIssues()
  if (!me || me.roles.length === 0)
    return (
      <p className="muted">
        {user
          ? `Bạn là collaborator của repo ${ws.repo} nhưng chưa có role trong workspace ${ws.name}. Nhờ người tạo workspace (@${ws.createdBy}) gán role ở trang Repo & thành viên.`
          : `Bạn (${login}) không phải thành viên workspace ${ws.name}. Đổi người ở thanh trên hoặc thêm thành viên trong cài đặt workspace.`}
      </p>
    )
  const open = issues.filter((i) => i.status !== 'Done')
  const waitingMe = open.filter((i) => runs[i.number]?.status === 'waiting' && runs[i.number]?.waitingFor === me.login)
  // need: confirm = agent dừng hỏi người; còn lại chỉ là nút bấm bắt đầu (khi dự án bật manual_*_start)
  const confirmMe = waitingMe.filter((i) => !!runs[i.number]?.confirm)
  const startMe = waitingMe.filter((i) => !runs[i.number]?.confirm)
  const mineAny = (i: Issue) => [i.assignee, i.reviewer, i.tester].includes(me.login)

  return (
    <div className="stack">
      <div className="hello">
        <h1>Xin chào {me.name}</h1>
        <p className="muted small">Workspace {ws.name} · repo {ws.repo}</p>
        <p className="muted">
          Vai trò: {me.roles.map((r) => ROLE_LABEL[r]).join(', ')} ·{' '}
          {confirmMe.length ? <strong className="accent">{confirmMe.length} việc need: confirm đang chờ bạn chốt</strong> : 'Không có việc nào cần bạn chốt, agent đang tự chạy'}
        </p>
        <p className="principle small">Agent và sub-agent làm việc chính (phân tích, viết code, review, test). Hội đồng agent tự debate và tự chốt; người chỉ vào khi hội đồng leo thang (bất đồng, tin cậy thấp, rủi ro cao), và Lead review evidence trên git rồi approve thì task mới Done.</p>
      </div>

      {has('pm', 'ba', 'lead') && (projectRuns.length > 0 || (has('pm') && !!api.startProject)) && (
        <section className="card">
          <div className="card-head">
            <h2>Tài liệu và yêu cầu</h2>
            <span className="muted small">Tầng Dự án: tài liệu → debate → G1 → Tech Lead → issue</span>
          </div>
          {has('pm') && <StartProject api={api} login={me.login} onDone={reload} />}
          {projectRuns.length > 0 && <table className="tasks">
            <thead>
              <tr><th>Tài liệu</th><th>Giai đoạn</th><th>Debate</th><th>Cập nhật</th><th></th></tr>
            </thead>
            <tbody>
              {projectRuns.map((p) => {
                const mine = p.waitingFor === me.login || (!!p.waitingRole && me.roles.includes(p.waitingRole))
                return [
                  <tr key={p.id} className={mine ? 'need-me' : ''}>
                    <td>📄 {p.document}</td>
                    <td>
                      {p.running ? <Spinner label={`${STAGE_LABEL[p.stage] ?? 'Agent đang chạy'}… trang tự cập nhật`} /> : p.gate && !STAGE_LABEL[p.stage] ? p.gate : STAGE_LABEL[p.stage]}
                      {p.error && <div className="danger small">Lỗi: {p.error}</div>}
                    </td>
                    <td className="muted">{p.debateRound} vòng</td>
                    <td className="muted small">{ago(p.updatedAt)}</td>
                    <td>{p.gate && !p.draft && mine && <span className="muted small">Đang chờ bạn chốt</span>}</td>
                  </tr>,
                  p.gate && !p.running && p.draft !== undefined ? (
                    <tr key={`${p.id}-gate`}>
                      <td colSpan={5}>
                        <ProjectGate run={p} onDone={reload} />
                      </td>
                    </tr>
                  ) : null,
                ]
              })}
            </tbody>
          </table>}
        </section>
      )}

      <Section
        title="Cần bạn chốt (need: confirm)"
        hint="Chỉ những chỗ agent dừng lại hỏi: hội đồng không tự chốt được, Lead duyệt evidence cuối, hoặc vượt số vòng"
        issues={confirmMe.sort((a, b) => a.number - b.number)}
        runs={runs}
        empty="Không có gì cần bạn chốt lúc này."
      />
      {startMe.length > 0 && (
        <Section
          title="Chờ bạn bấm bắt đầu"
          hint="Dự án đang bật manual_task_start / manual_test_start"
          issues={startMe.sort((a, b) => a.number - b.number)}
          runs={runs}
          empty=""
        />
      )}
      <Section
        title="Agent đang làm"
        hint="Agent và sub-agent đang chạy trên việc của bạn, bấm vào để xem tới bước nào"
        issues={open.filter((i) => runs[i.number]?.status === 'running' && mineAny(i))}
        runs={runs}
        empty="Không có agent nào đang chạy trên việc của bạn."
      />
      {has('dev', 'tester') && (
        <Section
          title="Việc khác của tôi"
          hint="Đang ở bước của người khác hoặc chờ tới lượt"
          issues={open.filter((i) => mineAny(i) && !waitingMe.includes(i) && runs[i.number]?.status !== 'running')}
          runs={runs}
          empty="Không còn việc nào khác."
        />
      )}
      {has('lead') && (
        <Section
          title="Đang chờ người khác chốt (toàn workspace)"
          hint="Theo dõi để nhắc người chốt, gắn needs: lead khi lặp quá 3 lần"
          issues={open.filter((i) => runs[i.number]?.status === 'waiting' && !!runs[i.number]?.confirm && runs[i.number]?.waitingFor !== me.login && !!runs[i.number]?.waitingFor)}
          runs={runs}
          empty="Không có cổng nào đang chờ."
        />
      )}

      {has('pm', 'ba') && !has('dev', 'tester') && (
        <p className="muted">
          Xem toàn cảnh tiến độ ở <Link to={`${base}/overview`}>PM Overview</Link>.
        </p>
      )}
    </div>
  )
}
