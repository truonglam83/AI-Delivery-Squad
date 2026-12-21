import { useState } from 'react'
import type { NodeState, RunState, WorkflowDef, WorkflowNode } from '../api'
import { SIDE_BLOCKS, TASK_GROUPS, TASK_PHASES } from '../api/workflow'
import { stepProgress } from './common'

/**
 * Workflow task dạng chặng: 5 cột đọc từ trái sang phải, trong cột đọc từ trên xuống, chỉ có đường chính.
 * Đường quay lại không vẽ thành mũi tên mà ghi "↩ về …" trên khối; nhánh bug và leo thang H9 đứng riêng bên dưới.
 * Hover hoặc focus vào khối thì hiện các bước bên trong và đủ mọi đường quay lại.
 */
const STATE_WORD: Record<NodeState, string> = { done: 'Xong', running: 'Agent đang chạy', waiting: 'Chờ người', failed: 'Lỗi', pending: 'Chưa tới' }
const OUTCOME: Record<string, string> = { consensus: 'đồng thuận', revise: 'cần sửa', escalate: 'gọi người chốt' }

type Block = { id: string; label: string; members: WorkflowNode[]; kind: WorkflowNode['kind'] }
type Back = { to: string; label?: string }
/** partial: chặng đã xong vài khối nhưng chưa hết, và không khối nào đang chạy hay chờ. */
type PhaseState = NodeState | 'partial'

export function WorkflowLanes({ def, run, names, selected, onSelect }: {
  def: WorkflowDef; run?: RunState; names?: Record<string, string>
  selected?: string; onSelect?: (debateNodeId: string) => void
}) {
  const [hover, setHover] = useState<string>()
  const byId = Object.fromEntries(def.nodes.map((n) => [n.id, n]))
  const blocks: Record<string, Block> = {}
  const blockOf: Record<string, string> = {}
  for (const g of TASK_GROUPS) {
    const members = g.nodes.map((id) => byId[id]).filter(Boolean)
    if (!members.length) continue
    blocks[g.id] = { id: g.id, label: g.label, members, kind: members.length === 1 ? members[0].kind : 'agent' }
    members.forEach((m) => (blockOf[m.id] = g.id))
  }
  // thứ tự đọc: chặng rồi vị trí trong chặng; nhánh phụ xếp sau cùng
  const order: Record<string, number> = {}
  TASK_PHASES.forEach((p, i) => p.blocks.forEach((b, j) => (order[b] = i * 10 + j)))
  SIDE_BLOCKS.forEach((s, i) => (order[s.id] = 100 + i))

  const nodeState = (id: string): NodeState => {
    if (run?.currentNode === id && run.status === 'waiting') return 'waiting'
    return run?.nodeStates[id] ?? 'pending'
  }
  const stateOf = (ids: string[]): PhaseState => {
    const st = ids.flatMap((id) => blocks[id]?.members ?? []).map((m) => nodeState(m.id))
    for (const k of ['waiting', 'running', 'failed'] as const) if (st.includes(k)) return k
    if (st.length && st.every((s) => s === 'done')) return 'done'
    return st.includes('done') ? 'partial' : 'pending'
  }
  const blockState = (id: string): NodeState => {
    const s = stateOf([id])
    return s === 'partial' ? 'done' : s
  }

  // đường quay lại theo khối: tới khối đứng trước, hoặc tới H9
  const backs: Record<string, Back[]> = {}
  const seen = new Set<string>()
  for (const e of def.edges) {
    const f = blockOf[e.from]
    const t = blockOf[e.to]
    if (!f || !t || f === t || seen.has(`${f}>${t}`)) continue
    seen.add(`${f}>${t}`)
    if (order[f] >= 100) continue
    if (order[t] < order[f] || t === 'escalate') (backs[f] ??= []).push({ to: t, label: e.label })
  }
  const shortName = (id: string) => (blocks[id]?.label ?? id).replace(/^⚖\s*/, '')

  const card = (id: string, hint?: string) => {
    const b = blocks[id]
    if (!b) return null
    const st = blockState(id)
    const waitingGate = b.members.find((m) => nodeState(m.id) === 'waiting')
    const who = waitingGate && run?.waitingFor ? (names?.[run.waitingFor] ?? run.waitingFor) : undefined
    const stopWord = waitingGate?.gateMode === 'trigger' ? 'chờ bấm Run' : 'cần xác nhận'
    const debate = b.members.length === 1 && b.kind === 'debate' ? b.members[0] : undefined
    const gate = b.members.length === 1 && b.kind === 'gate' ? b.members[0] : undefined
    const minutes = debate && run?.debates?.find((d) => d.nodeId === debate.id)
    const sub = debate
      ? st === 'running' ? `đang debate${stepProgress(run, debate.id) ? ' · ' + stepProgress(run, debate.id) : ''}`
        : minutes ? `${OUTCOME[minutes.outcome] ?? minutes.outcome}${minutes.confidence != null ? ` · ${minutes.confidence.toFixed(2)}` : ''}`
        : `${debate.panel?.filter((p) => !p.reserve).length ?? 0} agent + trọng tài`
      : gate ? (gate.gateMode === 'escalation' ? 'người chốt khi hội đồng không chốt' : gate.gateMode === 'trigger' ? 'người bấm Run' : 'luôn cần người')
      : undefined
    const running = b.members.find((m) => nodeState(m.id) === 'running')
    const progress = running ? stepProgress(run, running.id) : undefined
    const back = (backs[id] ?? []).filter((x) => x.to !== 'escalate')
    const backTargets = [...new Set(back.map((x) => shortName(x.to)))]
    const pick = debate && onSelect ? () => onSelect(debate.id) : undefined
    return (
      <div key={id} className={`wl-block kind-${b.kind} s-${st}${pick ? ' pickable' : ''}${debate && selected === debate.id ? ' sel' : ''}`}
        tabIndex={0} role={pick ? 'button' : undefined}
        onMouseEnter={() => setHover(id)} onMouseLeave={() => setHover(undefined)} onFocus={() => setHover(id)} onBlur={() => setHover(undefined)}
        onClick={pick} onKeyDown={(e) => { if (pick && (e.key === 'Enter' || e.key === ' ')) { e.preventDefault(); pick() } }}
        aria-label={`${b.label}: ${STATE_WORD[st]}. ${b.members.map((m) => `${m.label} ${STATE_WORD[nodeState(m.id)].toLowerCase()}`).join(', ')}`}>
        <div className="wl-top">
          <span className="wl-label">{b.label}</span>
          {b.members.length > 1 && (
            <span className="wl-dots" aria-hidden>{b.members.map((m) => <i key={m.id} className={`wf-dot-html s-${nodeState(m.id)}`} />)}</span>
          )}
        </div>
        {(sub || progress) && <div className="wl-sub">{sub ?? `${STATE_WORD[st]} · ${progress}`}</div>}
        {hint && <div className="wl-sub">{hint}</div>}
        {who && <div className="wl-who">⏸ {stopWord} · {who}</div>}
        {backTargets.length > 0 && <div className="wl-back">↩ về {backTargets.join(', ')}</div>}
        {hover === id && (
          <div className="wf-tip wl-tip" role="tooltip">
            <div className="wf-tip-title">{b.label}</div>
            {debate?.panel && (
              <div className="wf-tip-sub">Hội đồng: {debate.panel.map((p) => p.agent + (p.reserve ? ' (dự bị)' : '')).join(', ')} · trọng tài {debate.judge}{onSelect ? ' · bấm để xem biên bản' : ''}</div>
            )}
            <ul>
              {b.members.map((m) => {
                const s = nodeState(m.id)
                return (
                  <li key={m.id} className={`s-${s}`}>
                    <i className={`dot s-${s}`} />
                    <span>{m.label}</span>
                    {s !== 'pending' && s !== 'done' && <em> · {STATE_WORD[s].toLowerCase()}{s === 'running' && stepProgress(run, m.id) ? ` ${stepProgress(run, m.id)}` : ''}</em>}
                  </li>
                )
              })}
            </ul>
            {(backs[id] ?? []).length > 0 && (
              <div className="wl-tip-back">
                {(backs[id] ?? []).map((x) => <div key={x.to}>↩ {x.label ? `${x.label}: ` : ''}về {shortName(x.to)}</div>)}
              </div>
            )}
          </div>
        )}
      </div>
    )
  }

  return (
    <div className="wl">
      <ol className="wl-phases">
        {TASK_PHASES.map((p, i) => {
          const ids = p.blocks.filter((b) => blocks[b])
          const st = stateOf(ids)
          const done = ids.filter((b) => blockState(b) === 'done').length
          return (
            <li key={p.id} className={`wl-phase s-${st}`}>
              <div className="wl-head">
                <span className="wl-num">{st === 'done' ? '✓' : i + 1}</span>
                <span className="wl-name">{p.label}</span>
                <span className="wl-count">{done}/{ids.length}</span>
              </div>
              <div className="wl-bar"><span style={{ width: `${(done / Math.max(1, ids.length)) * 100}%` }} /></div>
              <div className="wl-list">{ids.map((b) => card(b))}</div>
            </li>
          )
        })}
      </ol>
      <div className="wl-side">
        <span className="wl-side-title">Nhánh phụ</span>
        {SIDE_BLOCKS.map((s) => card(s.id, s.hint))}
      </div>
    </div>
  )
}
