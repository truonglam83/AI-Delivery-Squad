import type { RunState, WorkflowDef, WorkflowNode } from '../api'

/**
 * Vẽ sơ đồ workflow từ định nghĩa (workflows/task.yaml) và tô màu theo RunState.
 *  xanh lá = xong, xanh dương nhấp nháy = agent đang chạy, vàng = đang chờ người, xám = chưa tới.
 */
const COL_W = 172
const ROW_H = 96
const BOX_W = 132
const BOX_H = 50
const PAD_X = 44
const PAD_Y = 76

type Box = { x: number; y: number; cx: number; cy: number; n: WorkflowNode }

export function WorkflowDiagram({ def, run, names }: { def: WorkflowDef; run?: RunState; names?: Record<string, string> }) {
  const boxes: Record<string, Box> = {}
  def.nodes.forEach((n, k) => {
    const [c, r] = n.pos ?? [k, 1]
    const x = PAD_X + c * COL_W
    const y = PAD_Y + r * ROW_H
    boxes[n.id] = { x, y, cx: x + BOX_W / 2, cy: y + BOX_H / 2, n }
  })
  const cols = Math.max(...Object.values(boxes).map((b) => b.x)) + BOX_W + 16
  const rows = Math.max(...Object.values(boxes).map((b) => b.y)) + BOX_H + 30

  const stateOf = (id: string) => {
    const s = run?.nodeStates[id] ?? 'pending'
    if (run?.currentNode === id && run.status === 'waiting') return 'waiting'
    return s
  }

  const subCount = (id: string) => [...(run?.steps ?? [])].reverse().find((s) => s.nodeId === id && s.status === 'running')?.subagents?.length ?? 0

  let backLane = 0
  let gutter = 0
  const edges = def.edges.map((e, k) => {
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
    const forward = b.x > a.x || (b.x === a.x && b.y > a.y)
    const active = forward && stateOf(e.from) === 'done' && ['done', 'running', 'waiting'].includes(stateOf(e.to))
    return (
      <g key={k} className={`wf-edge ${active ? 'active' : ''}`}>
        <path d={d} markerEnd="url(#arrow)" />
        {e.label && (
          <text x={lx} y={ly} textAnchor="middle">
            {e.label}
          </text>
        )}
      </g>
    )
  })

  return (
    <div className="wf-wrap">
      <svg viewBox={`0 0 ${cols} ${rows}`} width="100%" style={{ maxWidth: cols, minWidth: 900 }} className="wf" role="img" aria-label={`Sơ đồ ${def.name}`}>
        <defs>
          <marker id="arrow" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
            <path d="M0,0 L10,5 L0,10 z" className="wf-arrow" />
          </marker>
        </defs>
        {edges}
        {Object.values(boxes).map(({ x, y, n }) => {
          const st = stateOf(n.id)
          const who = st === 'waiting' && run?.waitingFor ? (names?.[run.waitingFor] ?? run.waitingFor) : undefined
          return (
            <g key={n.id} className={`wf-node kind-${n.kind} s-${st}`} transform={`translate(${x},${y})`}>
              <title>
                {n.label}
                {n.agent ? ` · agents/${n.agent}.yaml` : ''}
                {n.panel ? ` · hội đồng: ${n.panel.map((p) => `${p.agent}${p.reserve ? ' (dự bị)' : ''}`).join(', ')} · trọng tài ${n.judge}` : ''} · {st}
              </title>
              <rect width={BOX_W} height={BOX_H} rx={n.kind === 'end' ? 25 : n.kind === 'gate' ? 4 : 10} />
              {n.kind === 'debate' && <rect className="wf-debate-inner" x={4} y={4} width={BOX_W - 8} height={BOX_H - 8} rx={7} />}
              <text x={BOX_W / 2} y={n.kind === 'agent' || n.kind === 'gate' || n.kind === 'debate' ? 21 : 30} textAnchor="middle" className="wf-label">
                {n.label}
              </text>
              {n.kind === 'debate' && (
                <text x={BOX_W / 2} y={38} textAnchor="middle" className="wf-sub">
                  {st === 'running' ? '● đang debate' : `⚖ ${n.panel?.filter((p) => !p.reserve).length ?? 0} agent + trọng tài`}
                </text>
              )}
              {(n.kind === 'agent' || n.kind === 'gate') && (
                <text x={BOX_W / 2} y={38} textAnchor="middle" className="wf-sub">
                  {n.kind === 'agent'
                    ? st === 'running'
                      ? `● đang chạy${subCount(n.id) ? ` · ${subCount(n.id)} sub-agent` : ''}`
                      : 'AI agent'
                    : st === 'waiting'
                      ? n.gateMode === 'trigger' ? 'chờ bấm Run' : n.gateMode === 'escalation' ? 'chờ người chốt' : 'chờ người duyệt'
                      : n.gateMode === 'trigger'
                        ? 'người bấm Run'
                        : n.gateMode === 'checkpoint'
                          ? 'checkpoint'
                          : n.gateMode === 'escalation'
                            ? 'người chốt khi cần'
                            : 'người duyệt'}
                </text>
              )}
              {who && (
                <text x={BOX_W / 2} y={BOX_H + 14} textAnchor="middle" className="wf-who">
                  ⏸ chờ {who}
                </text>
              )}
            </g>
          )
        })}
      </svg>
      <div className="wf-legend">
        <span><i className="lg s-done" /> Xong</span>
        <span><i className="lg s-running" /> Agent đang chạy</span>
        <span><i className="lg s-waiting" /> Chờ người</span>
        <span><i className="lg s-pending" /> Chưa tới</span>
      </div>
    </div>
  )
}
