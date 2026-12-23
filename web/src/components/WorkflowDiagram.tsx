import { useState } from 'react'
import type { NodeState, RunState, WorkflowDef, WorkflowNode } from '../api'
import { TASK_GROUPS, lanesFit, type WorkflowGroup } from '../api/workflow'
import { useTick } from '../state/hooks'
import { stepProgress } from './common'
import { WorkflowFlow } from './WorkflowFlow'

/**
 * Vẽ sơ đồ workflow từ định nghĩa (workflows/task.yaml) và tô màu theo RunState.
 *  xanh lá = xong, xanh dương nhấp nháy = agent đang chạy, vàng = đang chờ người, xám = chưa tới.
 * Flow task được gom thành khối 1 đến 3 bước (TASK_GROUPS): mỗi khối chỉ ghi tên và một hàng chấm, mỗi chấm là một bước
 * tô màu theo trạng thái. Hover hoặc focus vào khối thì hiện danh sách bước bên trong.
 */
const COL_W = 176
const ROW_H = 96
const BOX_W = 150
const BOX_H = 50
const PAD_X = 44
const PAD_Y = 76

type Box = { x: number; y: number; cx: number; cy: number; n: WorkflowNode; members: WorkflowNode[] }

const STATE_WORD: Record<string, string> = { done: 'xong', running: 'đang chạy', waiting: 'chờ người', failed: 'lỗi', pending: 'chưa tới' }

/** Gom node theo nhóm nếu mọi node của workflow đều có nhóm; không thì vẽ từng node như cũ. */
function grouping(def: WorkflowDef): WorkflowGroup[] | undefined {
  if (def.id !== 'task') return undefined
  const ids = new Set(TASK_GROUPS.flatMap((g) => g.nodes))
  if (!def.nodes.every((n) => ids.has(n.id))) return undefined
  return TASK_GROUPS.map((g) => ({ ...g, nodes: g.nodes.filter((id) => def.nodes.some((n) => n.id === id)) }))
}


const OUTCOME: Record<string, string> = { consensus: 'đồng thuận', revise: 'cần sửa', escalate: 'gọi người chốt' }

type DiagramProps = {
  def: WorkflowDef; run?: RunState; names?: Record<string, string>
  /** Hội đồng debate đang mở biên bản; onSelect khi bấm khối ⚖. */
  selected?: string; onSelect?: (debateNodeId: string) => void
}

const VIEW_KEY = 'ads.workflowView'

/**
 * Workflow task mặc định hiện dạng chặng (WorkflowFlow, React Flow): đường chính liền, đường quay lại mờ. Nút "Sơ đồ đầy đủ" mở lại
 * sơ đồ mũi tên với mọi đường quay lại. Workflow khác (flow dự án) luôn vẽ sơ đồ.
 */
export function WorkflowDiagram(props: DiagramProps) {
  useTick(1000)
  const [view, setView] = useState<'lanes' | 'graph'>(() => (localStorage.getItem(VIEW_KEY) === 'graph' ? 'graph' : 'lanes'))
  if (!lanesFit(props.def)) return <WorkflowGraph {...props} />
  const pick = (v: 'lanes' | 'graph') => { setView(v); localStorage.setItem(VIEW_KEY, v) }
  return (
    <div>
      <div className="wf-switch" role="group" aria-label="Kiểu hiển thị workflow">
        <button type="button" className={view === 'lanes' ? 'on' : ''} aria-pressed={view === 'lanes'} onClick={() => pick('lanes')}>Theo chặng</button>
        <button type="button" className={view === 'graph' ? 'on' : ''} aria-pressed={view === 'graph'} onClick={() => pick('graph')}>Sơ đồ đầy đủ</button>
      </div>
      {view === 'lanes' ? <><WorkflowFlow {...props} /><Legend lanes /></> : <WorkflowGraph {...props} />}
    </div>
  )
}

function Legend({ grouped, lanes }: { grouped?: boolean; lanes?: boolean }) {
  return (
    <div className="wf-legend">
      <span><i className="lg s-done" /> Xong</span>
      <span><i className="lg s-running" /> Agent đang chạy</span>
      <span><i className="lg s-waiting" /> Chờ người</span>
      <span><i className="lg s-pending" /> Chưa tới</span>
      <span><i className="lg kind-debate" /> ⚖ Hội đồng debate</span>
      {lanes && <span className="muted">· nét đậm là đường chính, đỏ là nhánh bug/leo thang, nét mờ là đường quay lại; kéo để di chuyển, nút +/− để phóng to</span>}
      {grouped && <span className="muted">· mỗi chấm là một bước, rê chuột vào khối để xem, bấm khối ⚖ để đọc biên bản</span>}
    </div>
  )
}

function WorkflowGraph({ def, run, names, selected, onSelect }: DiagramProps) {
  const [hover, setHover] = useState<string>()
  const byId = Object.fromEntries(def.nodes.map((n) => [n.id, n]))
  const groups = grouping(def)
  const blockOf: Record<string, string> = {}
  const boxes: Record<string, Box> = {}
  const place = (id: string, n: WorkflowNode, members: WorkflowNode[], [c, r]: [number, number]) => {
    const x = PAD_X + c * COL_W
    const y = PAD_Y + r * ROW_H
    boxes[id] = { x, y, cx: x + BOX_W / 2, cy: y + BOX_H / 2, n, members }
    members.forEach((m) => (blockOf[m.id] = id))
  }
  if (groups) {
    groups.forEach((g) => {
      const members = g.nodes.map((id) => byId[id])
      // khối một node giữ kind của node (cổng nét đứt, end bo tròn); khối nhiều bước vẽ như agent
      const one = members.length === 1 ? members[0] : undefined
      place(g.id, { ...(one ?? { kind: 'agent' as const }), id: g.id, label: g.label }, members, g.pos)
    })
  } else {
    def.nodes.forEach((n, k) => place(n.id, n, [n], n.pos ?? [k, 1]))
  }
  const cols = Math.max(...Object.values(boxes).map((b) => b.x)) + BOX_W + 16
  const rows = Math.max(...Object.values(boxes).map((b) => b.y)) + BOX_H + 30

  const nodeState = (id: string): NodeState => {
    const s = run?.nodeStates[id] ?? 'pending'
    if (run?.currentNode === id && run.status === 'waiting') return 'waiting'
    return s
  }
  /** Trạng thái khối: đang chờ / đang chạy / lỗi nếu có bước như vậy; đã chạm tới và run đã đi tiếp thì xong. */
  const stateOf = (id: string): NodeState => {
    const st = (boxes[id]?.members ?? []).map((m) => nodeState(m.id))
    for (const k of ['waiting', 'running', 'failed'] as const) if (st.includes(k)) return k
    return st.includes('done') ? 'done' : 'pending'
  }

  const subCount = (id: string) => [...(run?.steps ?? [])].reverse().find((s) => blockOf[s.nodeId] === id && s.status === 'running')?.subagents?.length ?? 0

  let backLane = 0
  let gutter = 0
  const seen = new Set<string>()
  const blockEdges = def.edges
    .map((e) => ({ ...e, from: blockOf[e.from] ?? e.from, to: blockOf[e.to] ?? e.to }))
    .filter((e) => boxes[e.from] && boxes[e.to] && e.from !== e.to && !seen.has(`${e.from}>${e.to}`) && seen.add(`${e.from}>${e.to}`))
  const hasEdge = (f: string, t: string) => blockEdges.some((e) => e.from === f && e.to === t)
  const edges = blockEdges.map((e, k) => {
    const a = boxes[e.from]
    const b = boxes[e.to]
    if (!a || !b) return null
    let d: string
    let lx: number
    let ly: number
    const gap = ROW_H - BOX_H
    if (a.y === b.y && b.x > a.x) {
      d = `M${a.x + BOX_W},${a.cy} L${b.x - 4},${b.cy}`
      lx = (a.x + BOX_W + b.x) / 2
      ly = a.cy - 6
    } else if (a.y === b.y && a.x - b.x === COL_W && !hasEdge(e.to, e.from)) {
      // sang trái một ô, không có cạnh ngược lại: nối thẳng
      d = `M${a.x},${a.cy} L${b.x + BOX_W + 4},${b.cy}`
      lx = (a.x + b.x + BOX_W) / 2
      ly = a.cy - 6
    } else if (a.y === b.y) {
      // quay lại cùng hàng: vòng phía trên
      const lane = a.y - 12 - (backLane++ % 2) * 14
      d = `M${a.cx - 14},${a.y} L${a.cx - 14},${lane} L${b.cx + 14},${lane} L${b.cx + 14},${b.y - 4}`
      lx = (a.cx + b.cx) / 2
      ly = lane - 3
    } else if (a.x === b.x) {
      d = a.y < b.y ? `M${a.cx},${a.y + BOX_H} L${b.cx},${b.y - 4}` : `M${a.cx},${a.y} L${b.cx},${b.y + BOX_H + 4}`
      lx = a.cx + 22
      ly = (Math.min(a.y, b.y) + BOX_H + Math.max(a.y, b.y)) / 2 + 4
    } else if (a.y < b.y) {
      // đi xuống: dọc tới khe ngay trên hàng đích, ngang, rồi xuống
      const mid = b.y - gap / 2
      d = `M${a.cx},${a.y + BOX_H} L${a.cx},${mid} L${b.cx},${mid} L${b.cx},${b.y - 4}`
      lx = (a.cx + b.cx) / 2
      ly = mid - 4
    } else if (a.y - b.y === ROW_H) {
      // lên một hàng: qua khe giữa hai hàng
      const mid = a.y - gap / 2
      d = `M${a.cx},${a.y} L${a.cx},${mid} L${b.cx + 10},${mid} L${b.cx + 10},${b.y + BOX_H + 4}`
      lx = (a.cx + b.cx) / 2
      ly = mid - 4
    } else {
      // lên nhiều hàng: xuống khe dưới node, sang lề trái, lên trên cùng, sang phải, vào đỉnh node đích
      const lane = gutter++ % 4
      const g = 30 - lane * 7
      const below = a.y + BOX_H + 10 + lane * 5
      const top = PAD_Y - 40 - lane * 8
      const bx = b.cx - 24 + lane * 8
      d = `M${a.cx - 20},${a.y + BOX_H} L${a.cx - 20},${below} L${g},${below} L${g},${top} L${bx},${top} L${bx},${b.y - 4}`
      lx = a.cx - 48
      ly = below + 12
    }
    const forward = b.y > a.y || (b.y === a.y && b.x > a.x) || (b.y === a.y && !hasEdge(e.to, e.from))
    const active = forward && stateOf(e.from) === 'done' && ['done', 'running', 'waiting'].includes(stateOf(e.to))
    return (
      <g key={k} className={`wf-edge ${active ? 'active' : ''}`}>
        <path d={d} markerEnd="url(#arrow)" />
        {e.label && (!groups || e.keepLabel || (forward && e.to !== 'escalate' && !(a.y < b.y && a.x !== b.x))) && (
          <text x={lx} y={ly} textAnchor="middle">
            {e.label}
          </text>
        )}
      </g>
    )
  })

  const tip = hover ? boxes[hover] : undefined
  return (
    <div className="wf-wrap">
      <div className="wf-canvas" style={{ maxWidth: cols, minWidth: Math.min(cols, 900) }}>
      <svg viewBox={`0 0 ${cols} ${rows}`} width="100%" className="wf" role="img" aria-label={`Sơ đồ ${def.name}`}>
        <defs>
          <marker id="arrow" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
            <path d="M0,0 L10,5 L0,10 z" className="wf-arrow" />
          </marker>
        </defs>
        {edges}
        {Object.entries(boxes).map(([id, { x, y, n, members }]) => {
          const st = stateOf(id)
          const waitingGate = members.find((m) => nodeState(m.id) === 'waiting')
          const who = waitingGate && run?.waitingFor ? (names?.[run.waitingFor] ?? run.waitingFor) : undefined
          const stopWord = waitingGate?.gateMode === 'trigger' ? 'chờ bấm Run' : 'need: confirm'
          const subs = subCount(id)
          const dotsW = (members.length - 1) * 13
          const debate = members.length === 1 && members[0].kind === 'debate' ? members[0] : undefined
          const minutes = debate && run?.debates?.find((d) => d.nodeId === debate.id)
          const debateSub = !debate ? undefined
            : st === 'running' ? `● đang debate${stepProgress(run, debate.id) ? ' · ' + stepProgress(run, debate.id) : ''}`
            : minutes ? `${OUTCOME[minutes.outcome] ?? minutes.outcome}${minutes.confidence != null ? ` · ${minutes.confidence.toFixed(2)}` : ''}`
            : `${debate.panel?.filter((p) => !p.reserve).length ?? 0} agent + trọng tài`
          const pick = debate && onSelect ? () => onSelect(debate.id) : undefined
          return (
            <g key={id} className={`wf-node kind-${n.kind} s-${st}${pick ? ' pickable' : ''}${debate && selected === debate.id ? ' sel' : ''}`} transform={`translate(${x},${y})`} tabIndex={0}
              onMouseEnter={() => setHover(id)} onClick={() => (pick ? pick() : setHover(hover === id ? undefined : id))}
              onKeyDown={(e) => { if (pick && (e.key === 'Enter' || e.key === ' ')) { e.preventDefault(); pick() } }} onMouseLeave={() => setHover(undefined)} onFocus={() => setHover(id)} onBlur={() => setHover(undefined)}
              aria-label={`${n.label}: ${members.map((m) => `${m.label} ${STATE_WORD[nodeState(m.id)]}`).join(', ')}`}>
              <rect width={BOX_W} height={BOX_H} rx={n.kind === 'end' ? 25 : n.kind === 'gate' ? 4 : 10} />
              {debate && <rect className="wf-debate-inner" x={4} y={4} width={BOX_W - 8} height={BOX_H - 8} rx={7} />}
              <text x={BOX_W / 2} y={n.kind === 'end' && members.length === 1 ? 30 : 22} textAnchor="middle" className="wf-label">
                {n.label}
              </text>
              {debateSub && <text x={BOX_W / 2} y={39} textAnchor="middle" className="wf-sub">{debateSub}</text>}
              {!debate && !(n.kind === 'end' && members.length === 1) && members.map((m, k) => (
                <circle key={m.id} className={`wf-dot s-${nodeState(m.id)}`} cx={BOX_W / 2 - dotsW / 2 + k * 13} cy={36} r={4} />
              ))}
              {subs > 0 && (
                <text x={BOX_W - 8} y={40} textAnchor="end" className="wf-sub">×{subs}</text>
              )}
              {who && (
                <text x={BOX_W / 2} y={BOX_H + 14} textAnchor="middle" className="wf-who">
                  ⏸ {stopWord} · {who}
                </text>
              )}
            </g>
          )
        })}
      </svg>
      {tip && (
        <div className="wf-tip" role="tooltip" style={{ left: `${((tip.x + BOX_W / 2) / cols) * 100}%`, top: `${((tip.y + BOX_H + 6) / rows) * 100}%` }}>
          <div className="wf-tip-title">{tip.n.label}</div>
          {tip.members[0]?.kind === 'debate' && tip.members[0].panel && (
            <div className="wf-tip-sub">Hội đồng: {tip.members[0].panel.map((p) => p.agent + (p.reserve ? ' (dự bị)' : '')).join(', ')} · trọng tài {tip.members[0].judge}{onSelect ? ' · bấm để xem biên bản' : ''}</div>
          )}
          <ul>
            {tip.members.map((m) => {
              const s = nodeState(m.id)
              return (
                <li key={m.id} className={`s-${s}`}>
                  <i className={`dot s-${s}`} />
                  <span>{m.label}</span>
                  {s !== 'pending' && s !== 'done' && <em> · {STATE_WORD[s]}{s === 'running' && stepProgress(run, m.id) ? ` ${stepProgress(run, m.id)}` : ''}</em>}
                  {m.kind === 'gate' && m.gateMode === 'escalation' && s === 'pending' && <em> · dừng khi agent hỏi</em>}
                  {m.kind === 'gate' && m.gateMode === 'approval' && s === 'pending' && <em> · luôn cần người</em>}
                </li>
              )
            })}
          </ul>
        </div>
      )}
      </div>
      <Legend grouped={!!groups} />
    </div>
  )
}
