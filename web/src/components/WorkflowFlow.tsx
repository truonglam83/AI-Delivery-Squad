import { useState } from 'react'
import {
  BaseEdge, EdgeLabelRenderer, Handle, MarkerType, Position, ReactFlow, Controls,
  type Edge, type EdgeProps, type Node, type NodeProps,
} from '@xyflow/react'
import '@xyflow/react/dist/style.css'
import type { NodeState, RunState, WorkflowDef, WorkflowNode } from '../api'
import { SIDE_BLOCKS, TASK_GROUPS, TASK_PHASES } from '../api/workflow'
import { stepProgress } from './common'

/**
 * Workflow task vẽ bằng React Flow, bố cục cố định theo 5 chặng (cột), trong cột đọc từ trên xuống.
 * Đường chính là một đường liền: dọc trong chặng, cuối chặng nối sang đầu chặng sau.
 * Bug nằm dưới H8 (về lại Bắt đầu), H9 nằm dưới H4 (về Checkpoint); cả hai có đường vào ghi điều kiện và đường về.
 * Các đường quay lại khác vẽ mờ đi qua khe giữa các cột; rê chuột hoặc bấm vào khối thì đường của khối đó sáng lên.
 * Không dùng auto-layout (ELK/dagre): với hơn 20 vòng quay lại, auto-layout xếp lộn xộn và đường chồng chéo.
 */
const BW = 184
const BH = 70
const GAP = 100
const CW = BW + GAP
const TOP = 84
const RH = BH + 36
const SIDE_ROW = 4
const SIDE_DY = 26

const STATE_WORD: Record<NodeState, string> = { done: 'Xong', running: 'Agent đang chạy', waiting: 'Chờ người', failed: 'Lỗi', pending: 'Chưa tới' }
const OUTCOME: Record<string, string> = { consensus: 'đồng thuận', revise: 'cần sửa', escalate: 'gọi người chốt' }

type Pt = [number, number]
type Box = { id: string; col: number; row: number; x: number; y: number }
type EdgeKind = 'main' | 'branch' | 'back' | 'escalate'
type RouteData = { points: Pt[]; label?: string; kind: EdgeKind; lit: boolean; dim: boolean; labelAt: Pt; [k: string]: unknown }
type BlockData = {
  label: string; kind: WorkflowNode['kind']; state: NodeState; members: { id: string; label: string; state: NodeState }[]
  sub?: string; who?: string; lit: boolean; selected: boolean; pickable: boolean; onPick: () => void; [k: string]: unknown
}
type PhaseData = { num: number; label: string; done: number; total: number; state: string; [k: string]: unknown }

const SIDE_POS: Record<string, [number, number]> = { b_bug: [3, SIDE_ROW], escalate: [0, SIDE_ROW] }

function layout(): Record<string, Box> {
  const out: Record<string, Box> = {}
  TASK_PHASES.forEach((p, c) => p.blocks.forEach((id, r) => (out[id] = { id, col: c, row: r, x: c * CW, y: TOP + r * RH })))
  for (const s of SIDE_BLOCKS) {
    const [c, r] = SIDE_POS[s.id] ?? [0, SIDE_ROW]
    out[s.id] = { id: s.id, col: c, row: r, x: c * CW, y: TOP + r * RH + SIDE_DY }
  }
  return out
}

/** Đường gấp khúc vuông góc, bo góc nhẹ. */
function roundedPath(pts: Pt[], r = 8): string {
  let d = `M${pts[0][0]},${pts[0][1]}`
  for (let i = 1; i < pts.length; i++) {
    const [x, y] = pts[i]
    const next = pts[i + 1]
    if (!next) { d += ` L${x},${y}`; break }
    const [px, py] = pts[i - 1]
    const k1 = Math.min(r, Math.hypot(x - px, y - py) / 2)
    const k2 = Math.min(r, Math.hypot(next[0] - x, next[1] - y) / 2)
    const ax = x - Math.sign(x - px) * k1
    const ay = y - Math.sign(y - py) * k1
    const bx = x + Math.sign(next[0] - x) * k2
    const by = y + Math.sign(next[1] - y) * k2
    d += ` L${ax},${ay} Q${x},${y} ${bx},${by}`
  }
  return d
}

function RouteEdge({ id, data, markerEnd }: EdgeProps<Edge<RouteData>>) {
  if (!data) return null
  const cls = `wfx-edge k-${data.kind}${data.lit ? ' lit' : ''}${data.dim ? ' dim' : ''}`
  const showLabel = data.label && (data.kind === 'main' || data.kind === 'branch' || data.lit)
  return (
    <>
      <BaseEdge id={id} path={roundedPath(data.points)} markerEnd={markerEnd} className={cls} />
      {showLabel && (
        <EdgeLabelRenderer>
          <div className={`wfx-elabel k-${data.kind}${data.lit ? ' lit' : ''}${data.dim ? ' dim' : ''}`}
            style={{ transform: `translate(-50%, -50%) translate(${data.labelAt[0]}px, ${data.labelAt[1]}px)` }}>
            {data.label}
          </div>
        </EdgeLabelRenderer>
      )}
    </>
  )
}

const hidden = { opacity: 0, width: 1, height: 1, minWidth: 0, minHeight: 0, border: 0 }

function BlockNode({ data }: NodeProps<Node<BlockData>>) {
  return (
    <div className={`wfx-block kind-${data.kind} s-${data.state}${data.lit ? ' lit' : ''}${data.selected ? ' sel' : ''}${data.pickable ? ' pickable' : ''}`}
      title={data.members.map((m) => `${m.label}: ${STATE_WORD[m.state].toLowerCase()}`).join('\n')}
      role="button" tabIndex={0} onClick={data.onPick}
      onKeyDown={(e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); data.onPick() } }}>
      <Handle type="target" position={Position.Top} style={hidden} isConnectable={false} />
      <div className="wfx-top">
        <span className="wfx-label">{data.label}</span>
        {data.members.length > 1 && (
          <span className="wfx-dots">{data.members.map((m) => <i key={m.id} className={`wf-dot-html s-${m.state}`} />)}</span>
        )}
      </div>
      {data.sub && <div className="wfx-sub">{data.sub}</div>}
      {data.who && <div className="wfx-who">⏸ {data.who}</div>}
      <Handle type="source" position={Position.Bottom} style={hidden} isConnectable={false} />
    </div>
  )
}

function PhaseNode({ data }: NodeProps<Node<PhaseData>>) {
  return (
    <div className={`wfx-phase s-${data.state}`}>
      <div className="wfx-phase-head">
        <span className="wl-num">{data.state === 'done' ? '✓' : data.num}</span>
        <span className="wfx-phase-name">{data.label}</span>
        <span className="wl-count">{data.done}/{data.total}</span>
      </div>
      <div className="wl-bar"><span style={{ width: `${(data.done / Math.max(1, data.total)) * 100}%` }} /></div>
    </div>
  )
}

const box = layout()
const nodeTypes = { block: BlockNode, phase: PhaseNode }
const edgeTypes = { route: RouteEdge }

export function WorkflowFlow({ def, run, names, selected, onSelect }: {
  def: WorkflowDef; run?: RunState; names?: Record<string, string>
  selected?: string; onSelect?: (debateNodeId: string) => void
}) {
  const [hover, setHover] = useState<string>()
  const [pinned, setPinned] = useState<string>()
  const active = hover ?? pinned

  const byId = Object.fromEntries(def.nodes.map((n) => [n.id, n]))
  const blocks: Record<string, { label: string; members: WorkflowNode[]; kind: WorkflowNode['kind'] }> = {}
  const blockOf: Record<string, string> = {}
  for (const g of TASK_GROUPS) {
    const members = g.nodes.map((id) => byId[id]).filter(Boolean)
    if (!members.length || !box[g.id]) continue
    blocks[g.id] = { label: g.label, members, kind: members.length === 1 ? members[0].kind : 'agent' }
    members.forEach((m) => (blockOf[m.id] = g.id))
  }
  const nodeState = (id: string): NodeState => {
    if (run?.currentNode === id && run.status === 'waiting') return 'waiting'
    return run?.nodeStates[id] ?? 'pending'
  }
  const stateOf = (ids: string[]): NodeState | 'partial' => {
    const st = ids.flatMap((id) => blocks[id]?.members ?? []).map((m) => nodeState(m.id))
    for (const k of ['waiting', 'running', 'failed'] as const) if (st.includes(k)) return k
    if (st.length && st.every((s) => s === 'done')) return 'done'
    return st.includes('done') ? 'partial' : 'pending'
  }
  const blockState = (id: string): NodeState => { const s = stateOf([id]); return s === 'partial' ? 'done' : s }

  // ---- cạnh theo khối ----
  const pairs: { f: string; t: string; label?: string }[] = []
  const seen = new Set<string>()
  for (const e of def.edges) {
    const f = blockOf[e.from]
    const t = blockOf[e.to]
    if (!f || !t || f === t || seen.has(`${f}>${t}`)) continue
    seen.add(`${f}>${t}`)
    pairs.push({ f, t, label: e.label })
  }
  const mainPairs = new Set<string>()
  TASK_PHASES.forEach((p, i) => {
    p.blocks.forEach((b, j) => j > 0 && mainPairs.add(`${p.blocks[j - 1]}>${b}`))
    const next = TASK_PHASES[i + 1]
    if (next) mainPairs.add(`${p.blocks[p.blocks.length - 1]}>${next.blocks[0]}`)
  })

  const B = (id: string) => {
    const b = box[id]
    return { ...b, l: b.x, r: b.x + BW, t: b.y, b: b.y + BH, cx: b.x + BW / 2, cy: b.y + BH / 2 }
  }
  const colL = (c: number) => c * CW
  const colR = (c: number) => c * CW + BW
  const lane = { left: {} as Record<number, number>, right: {} as Record<number, number>, top: 0, esc: 0 }

  const route = (f: string, t: string): { pts: Pt[]; kind: EdgeKind; at: Pt } => {
    const a = B(f)
    const b = B(t)
    if (mainPairs.has(`${f}>${t}`)) {
      if (a.col === b.col) return { kind: 'main', pts: [[a.cx, a.b], [b.cx, b.t]], at: [a.cx + 16, (a.b + b.t) / 2] }
      const xg = colR(a.col) + GAP / 2 + 6
      return { kind: 'main', pts: [[a.r, a.cy], [xg, a.cy], [xg, b.cy], [b.l, b.cy]], at: [(a.r + xg) / 2, a.cy - 9] }
    }
    // nhánh bug: H8 xuống Bug, Bug về Code (đi dưới các chặng rồi lên khe bên phải cột Code)
    if (t === 'b_bug' && a.col === b.col) return { kind: 'branch', pts: [[a.cx, a.b], [b.cx, b.t]], at: [a.cx + 16, (a.b + b.t) / 2] }
    if (f === 'b_bug') {
      // về lại Bắt đầu (soạn lại test case) trên cùng MR: vòng dưới đáy sơ đồ rồi lên lề trái
      const y = a.b + 18
      const x = colL(b.col) - 44
      return { kind: 'branch', pts: [[a.cx, a.b], [a.cx, y], [x, y], [x, b.cy], [b.l, b.cy]], at: [(a.cx + x) / 2, y - 9] }
    }
    // H9: H4 xuống thẳng H9; H9 về Checkpoint bằng lề trái
    if (t === 'escalate' && a.col === b.col) return { kind: 'branch', pts: [[a.cx, a.b], [b.cx, b.t]], at: [a.cx + 24, (a.b + b.t) / 2] }
    if (f === 'escalate') {
      const x = colL(b.col) - 26
      return { kind: 'branch', pts: [[a.l, a.cy], [x, a.cy], [x, b.cy], [b.l, b.cy]], at: [(a.l + x) / 2 + 6, a.cy - 10] }
    }
    if (t === 'escalate') {
      // leo thang từ cột khác: xuống khe trái của cột nguồn, chạy ngang trên hàng nhánh phụ, vào đỉnh H9
      const k = lane.esc++
      const xl = colL(a.col) - 14 - k * 5
      const yE = b.t - 12 - k * 4
      const xe = b.cx + 20 + k * 8
      return { kind: 'escalate', pts: [[a.l, a.cy + 14], [xl, a.cy + 14], [xl, yE], [xe, yE], [xe, b.t]], at: [xl, (a.cy + yE) / 2] }
    }
    // quay lại trong cùng cột: lề trái
    if (a.col === b.col) {
      const k = (lane.left[a.col] = (lane.left[a.col] ?? 0) + 1)
      const x = colL(a.col) - 8 - k * 6
      return { kind: 'back', pts: [[a.l, a.cy + 6], [x, a.cy + 6], [x, b.cy + 6], [b.l, b.cy + 6]], at: [x, (a.cy + b.cy) / 2] }
    }
    // quay về cột trước: khe trái cột nguồn, lên kênh trên cùng, sang khe phải cột đích, vào cạnh phải khối đích
    const kl = (lane.left[a.col] = (lane.left[a.col] ?? 0) + 1)
    const kr = (lane.right[b.col] = (lane.right[b.col] ?? 0) + 1)
    const kt = lane.top++
    const xl = colL(a.col) - 8 - kl * 6
    const xr = colR(b.col) + 6 + kr * 6
    const yt = TOP - 10 - (kt % 6) * 4
    return { kind: 'back', pts: [[a.l, a.cy - 8], [xl, a.cy - 8], [xl, yt], [xr, yt], [xr, b.cy - 8], [b.r, b.cy - 8]], at: [(xl + xr) / 2, yt - 7] }
  }

  const COLORS: Record<EdgeKind, string> = { main: 'var(--wfx-main)', branch: 'var(--wfx-branch)', back: 'var(--wfx-back)', escalate: 'var(--wfx-back)' }
  const edges: Edge<RouteData>[] = pairs.filter((p) => box[p.f] && box[p.t]).map((p, i) => {
    const { pts, kind, at } = route(p.f, p.t)
    const lit = !!active && (p.f === active || p.t === active)
    const dim = !!active && !lit
    const done = kind === 'main' && blockState(p.f) === 'done' && blockState(p.t) !== 'pending'
    const color = lit ? 'var(--wfx-lit)' : done ? 'var(--ok)' : COLORS[kind]
    return {
      id: `e${i}`, source: p.f, target: p.t, type: 'route', zIndex: lit ? 10 : kind === 'main' ? 2 : 1,
      className: done ? 'wfx-done' : undefined,
      hidden: kind === 'escalate' && !lit,
      markerEnd: { type: MarkerType.ArrowClosed, width: 14, height: 14, color },
      data: { points: pts, label: p.label, kind, lit, dim, labelAt: at },
    }
  })

  // hai điểm neo vô hình để fitView chừa chỗ cho đường đi ở lề trái và đáy
  const pad = (id: string, x: number, y: number): Node => ({ id, position: { x, y }, data: {}, style: { width: 1, height: 1, opacity: 0, pointerEvents: 'none' }, draggable: false, selectable: false, focusable: false })
  const nodes: Node[] = [
    pad('pad-l', -56, TOP), pad('pad-b', 0, TOP + SIDE_ROW * RH + SIDE_DY + BH + 26),
    ...TASK_PHASES.map((p, i): Node<PhaseData> => {
      const ids = p.blocks.filter((b) => blocks[b])
      return {
        id: p.id, type: 'phase', position: { x: colL(i), y: 0 }, draggable: false, selectable: false, focusable: false,
        style: { width: BW }, data: { num: i + 1, label: p.label, total: ids.length, done: ids.filter((b) => blockState(b) === 'done').length, state: stateOf(ids) },
      }
    }),
    ...Object.entries(blocks).map(([id, b]): Node<BlockData> => {
      const st = blockState(id)
      const debate = b.members.length === 1 && b.kind === 'debate' ? b.members[0] : undefined
      const gate = b.members.length === 1 && b.kind === 'gate' ? b.members[0] : undefined
      const minutes = debate && run?.debates?.find((d) => d.nodeId === debate.id)
      const running = b.members.find((m) => nodeState(m.id) === 'running')
      const waitingGate = b.members.find((m) => nodeState(m.id) === 'waiting')
      const whoName = waitingGate && run?.waitingFor ? (names?.[run.waitingFor] ?? run.waitingFor) : undefined
      const side = SIDE_BLOCKS.find((s) => s.id === id)
      const sub = debate
        ? st === 'running' ? `đang debate${stepProgress(run, debate.id) ? ' · ' + stepProgress(run, debate.id) : ''}`
          : minutes ? `${OUTCOME[minutes.outcome] ?? minutes.outcome}${minutes.confidence != null ? ` · ${minutes.confidence.toFixed(2)}` : ''}`
          : `${debate.panel?.filter((p) => !p.reserve).length ?? 0} agent + trọng tài`
        : running ? `${STATE_WORD.running}${stepProgress(run, running.id) ? ' · ' + stepProgress(run, running.id) : ''}`
        : side ? side.hint
        : gate ? (gate.gateMode === 'escalation' ? 'chỉ khi debate không chốt' : gate.gateMode === 'trigger' ? 'người bấm Run' : 'luôn cần người')
        : undefined
      return {
        id, type: 'block', className: 'nopan', position: { x: box[id].x, y: box[id].y }, draggable: false, connectable: false,
        style: { width: BW, height: BH },
        data: {
          label: b.label, kind: b.kind, state: st, members: b.members.map((m) => ({ id: m.id, label: m.label, state: nodeState(m.id) })),
          sub, who: whoName ? `${waitingGate?.gateMode === 'trigger' ? 'chờ bấm Run' : 'cần xác nhận'} · ${whoName}` : undefined,
          lit: active === id, selected: !!debate && selected === debate.id, pickable: !!debate && !!onSelect,
          onPick: () => {
            setPinned((cur) => (cur === id ? undefined : id))
            if (debate && onSelect) onSelect(debate.id)
          },
        },
      }
    }),
  ]

  const width = TASK_PHASES.length * CW - GAP
  const height = TOP + SIDE_ROW * RH + SIDE_DY + BH + 24
  const info = active && blocks[active]
  const outs = active ? pairs.filter((p) => p.f === active) : []
  const ins = active ? pairs.filter((p) => p.t === active) : []
  const name = (id: string) => (blocks[id]?.label ?? id).replace(/^⚖\s*/, '')

  return (
    <div className="wfx">
      <div className="wfx-canvas" style={{ aspectRatio: `${width + 80} / ${height + 40}` }}>
        <ReactFlow
          nodes={nodes} edges={edges} nodeTypes={nodeTypes} edgeTypes={edgeTypes}
          fitView fitViewOptions={{ padding: 0.03 }} minZoom={0.3} maxZoom={2}
          nodesDraggable={false} nodesConnectable={false} elementsSelectable={false}
          zoomOnScroll={false} preventScrolling={false} panOnDrag zoomOnPinch
          onNodeMouseEnter={(_, n) => n.type === 'block' && setHover(n.id)}
          onNodeMouseLeave={() => setHover(undefined)}
          onPaneClick={() => setPinned(undefined)}
        >
          <Controls showInteractive={false} position="bottom-right" />
        </ReactFlow>
      </div>
      <div className="wfx-info" aria-live="polite">
        {info ? (
          <>
            <strong>{info.label}</strong>
            <span className="muted"> · {info.members.map((m) => `${m.label} (${STATE_WORD[nodeState(m.id)].toLowerCase()})`).join(', ')}</span>
            {ins.length > 0 && <div>Vào từ: {ins.map((p) => `${name(p.f)}${p.label ? ` (${p.label})` : ''}`).join(', ')}</div>}
            {outs.length > 0 && <div>Đi tiếp: {outs.map((p) => `${name(p.t)}${p.label ? ` (${p.label})` : ''}`).join(', ')}</div>}
          </>
        ) : (
          <span className="muted">Rê chuột hoặc bấm vào một khối để làm sáng các đường đi vào và đi ra của khối đó.</span>
        )}
      </div>
    </div>
  )
}
