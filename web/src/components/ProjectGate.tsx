import { Spinner } from './common'
import { useState } from 'react'
import type { ProjectRun } from '../api'
import { useSession } from '../state/session'
import { useProject } from '../state/project'
import { AutoTextarea, parseResult, ResultHint, withResultLine } from './ReviewText'

const GATE_LABEL: Record<string, string> = {
  g1_requirements: 'H1 · Hội đồng agent cần người chốt bộ yêu cầu',
  g1b_plan: 'H2 · Hội đồng agent cần người chốt thiết kế và danh sách task',
  budget_limit: 'Chạm trần chi phí',
  skill_failed: 'Một bước của agent bị lỗi',
}

/** Duyệt cổng của tầng Dự án (H1, H2): xem kết quả, sửa bản review A8 soạn sẵn, Submit. */
export function ProjectGate({ run, onDone }: { run: ProjectRun; onDone: () => void }) {
  const { api } = useProject()
  const { me } = useSession()
  const [text, setText] = useState(() => withResultLine(run.draft ?? ''))
  const [open, setOpen] = useState<string>()
  const [data, setData] = useState<unknown>()
  const [busy, setBusy] = useState<string>()
  const [err, setErr] = useState<string>()
  if (!run.gate || !api.decideProjectGate || !me) return null
  const canAct = !run.waitingRole || me.roles.includes(run.waitingRole)
  const parsed = parseResult(text)
  const result = parsed === 'change_request' && !run.options?.includes('change_request') ? undefined : parsed

  const show = async (key: string) => {
    if (open === key) return setOpen(undefined)
    setOpen(key)
    setData(await api.getProjectData!(run.id, key))
  }
  const submit = async (decision: 'approve' | 'change_request' | 'reject') => {
    setBusy(decision)
    setErr(undefined)
    try {
      await api.decideProjectGate!(run.id, run.gate!, decision, me.login, text)
      onDone()
    } catch (e) {
      setErr((e as Error).message)
    } finally {
      setBusy(undefined)
    }
  }

  return (
    <div className="project-gate">
      <span className="badge warn">need: confirm</span> <strong>{GATE_LABEL[run.gate] ?? run.gate}</strong>
      {run.waitingRole && <span className="muted small"> · cần role {run.waitingRole}</span>}
      {run.budget ? <span className="muted small"> · đã tiêu {run.spent?.toFixed(2)}/{run.budget.toFixed(2)} USD</span> : null}
      {!!run.escalation?.length && (
        <ul className="small escalation">
          {run.escalation.map((r) => (
            <li key={r}>⚑ {r}</li>
          ))}
        </ul>
      )}
      {!!run.shows?.length && (
        <div className="small">
          Xem kết quả:{' '}
          {run.shows.map((k) => (
            <button key={k} className="btn ghost" onClick={() => show(k)}>
              {open === k ? '▾' : '▸'} {k}
            </button>
          ))}
        </div>
      )}
      {open && <pre className="json-view">{data === undefined ? 'Đang tải…' : JSON.stringify(data, null, 2)}</pre>}
      <AutoTextarea value={text} onChange={setText} disabled={!canAct} />
      {canAct ? (
        <span className="actions">
          <button
            className={result === 'change_request' ? 'btn warn-btn' : 'btn primary'}
            disabled={!!busy || !result}
            onClick={() => submit(result!)}
          >
            {busy && busy !== 'reject' ? <Spinner label="Đang gửi…" /> : result === 'change_request' ? '↩ Submit: yêu cầu sửa' : '✓ Submit: chốt'}
          </button>
          <ResultHint result={result} />
          {run.options?.includes('reject') && (
            <button className="btn danger" disabled={!!busy} onClick={() => submit('reject')}>{busy === 'reject' ? <Spinner label="Đang dừng…" /> : '■ Dừng'}</button>
          )}
          {err && <span className="error small">{err}</span>}
        </span>
      ) : (
        <p className="muted small">Bạn không có role {run.waitingRole} để duyệt cổng này.</p>
      )}
    </div>
  )
}
