import type { EngineWorkflowExport, GateMode, GateRole, NodeKind, Status, WorkflowDef, WorkflowNode } from './types'

/**
 * Bản sao phía UI của workflows/task.yaml (khớp node id với engine, thread agent/skill).
 * Khi server có GET /api/workflows/task, UI dùng dữ liệu đó (qua fromEngineExport); bản này chỉ còn cho mock.
 * pos = [cột, hàng]: hàng 0 là luồng Dev, hàng 2 là luồng Review → Test → Done.
 */
export const TASK_WORKFLOW: WorkflowDef = {
  id: 'task',
  name: 'Graph Task',
  nodes: [
    { id: 'dev_run', label: 'H3 · Dev bấm Run', kind: 'gate', gateMode: 'trigger', gateRole: 'dev', status: 'In progress', pos: [0, 0] },
    { id: 'propose_solution', label: 'A5 Solution Agent', kind: 'agent', agent: 'solution', status: 'In progress', pos: [1, 0] },
    { id: 'g_solution_review', label: 'H4 · Lead duyệt hướng', kind: 'gate', gateMode: 'approval', gateRole: 'lead', status: 'In progress', pos: [2, 0] },
    { id: 'write_tests', label: 'Test Writer', kind: 'agent', agent: 'test_writer', status: 'In progress', pos: [3, 0] },
    { id: 'implement', label: 'Dev Agent', kind: 'agent', agent: 'dev', status: 'In progress', pos: [4, 0] },
    { id: 'open_pr', label: 'Mở MR · assign dev', kind: 'worker', agent: 'github_sync', status: 'In review', pos: [5, 0] },
    { id: 'g2_dev_accept', label: 'H5 · Dev duyệt MR', kind: 'gate', gateMode: 'approval', gateRole: 'dev', status: 'In review', pos: [6, 0] },
    { id: 'design_tests', label: 'QA Designer', kind: 'agent', agent: 'qa_designer', pos: [4, 1] },
    { id: 'escalate', label: 'H9 · Lead xử lý', kind: 'gate', gateMode: 'approval', gateRole: 'lead', pos: [1, 1] },
    { id: 'blocked', label: 'Blocked', kind: 'end', pos: [2, 1] },
    { id: 'review_ai', label: 'Review Agent', kind: 'agent', agent: 'reviewer', status: 'In review', pos: [0, 2] },
    { id: 'request_review', label: 'Add reviewer vào MR', kind: 'worker', agent: 'github_sync', status: 'In review', pos: [1, 2] },
    { id: 'g3_peer_review', label: 'H6 · Reviewer duyệt + merge', kind: 'gate', gateMode: 'approval', gateRole: 'reviewer', status: 'In review', pos: [2, 2] },
    { id: 'merge', label: 'Merge · assign tester', kind: 'worker', agent: 'github_sync', status: 'Need test', pos: [3, 2] },
    { id: 'tester_run', label: 'H7 · Tester bấm Run', kind: 'gate', gateMode: 'trigger', gateRole: 'tester', status: 'Testing', pos: [4, 2] },
    { id: 'run_tests', label: 'QA Runner', kind: 'agent', agent: 'qa_runner', status: 'Testing', pos: [5, 2] },
    { id: 'g4_test_signoff', label: 'H8 · Tester xác nhận', kind: 'gate', gateMode: 'approval', gateRole: 'tester', status: 'Testing', pos: [6, 2] },
    { id: 'close', label: 'Đóng issue', kind: 'worker', agent: 'github_sync', status: 'Done', pos: [7, 2] },
    { id: 'done', label: 'Done', kind: 'end', status: 'Done', pos: [7, 3] },
    { id: 'log_bugs', label: 'Log Bug issue', kind: 'worker', agent: 'github_sync', status: 'In progress', pos: [6, 3] },
  ],
  edges: [
    { from: 'dev_run', to: 'propose_solution' },
    { from: 'propose_solution', to: 'g_solution_review' },
    { from: 'g_solution_review', to: 'write_tests', label: 'ok' },
    { from: 'g_solution_review', to: 'propose_solution', label: 'đổi hướng' },
    { from: 'write_tests', to: 'implement' },
    { from: 'implement', to: 'open_pr' },
    { from: 'open_pr', to: 'g2_dev_accept' },
    { from: 'g2_dev_accept', to: 'implement', label: 'sửa' },
    { from: 'g2_dev_accept', to: 'review_ai', label: 'ok' },
    { from: 'review_ai', to: 'request_review', label: 'đạt' },
    { from: 'review_ai', to: 'implement', label: 'chưa đạt' },
    { from: 'request_review', to: 'g3_peer_review' },
    { from: 'g3_peer_review', to: 'merge', label: 'ok' },
    { from: 'g3_peer_review', to: 'implement', label: 'changes' },
    { from: 'g3_peer_review', to: 'escalate', label: '> 3 lần' },
    { from: 'escalate', to: 'implement', label: 'tiếp' },
    { from: 'escalate', to: 'blocked', label: 'dừng' },
    { from: 'merge', to: 'tester_run' },
    { from: 'design_tests', to: 'run_tests', label: 'test case' },
    { from: 'tester_run', to: 'run_tests' },
    { from: 'run_tests', to: 'g4_test_signoff' },
    { from: 'g4_test_signoff', to: 'close', label: 'pass' },
    { from: 'g4_test_signoff', to: 'log_bugs', label: 'bug' },
    { from: 'log_bugs', to: 'dev_run' },
    { from: 'close', to: 'done' },
  ],
}

/** Model mặc định theo agent (nhóm suy luận / thực thi / verifier). Engine export sẽ ghi đè bằng field model. */
export const AGENT_MODELS: Record<string, string> = {
  qa_designer: 'worker',
  solution: 'reasoning',
  test_writer: 'worker',
  dev: 'worker',
  reviewer: 'verifier',
  qa_runner: 'verifier',
}

const STATUS_MAP: Record<string, Status> = {
  todo: 'Todo',
  in_progress: 'In progress',
  in_review: 'In review',
  need_test: 'Need test',
  ready_for_test: 'Need test',
  testing: 'Testing',
  done: 'Done',
}

const GATE_MODES: GateMode[] = ['trigger', 'approval', 'checkpoint', 'escalation']

/** Nhãn cho node mới của flow tự động (debate, bằng chứng); node cũ lấy nhãn từ TASK_WORKFLOW. */
const EXTRA_LABELS: Record<string, string> = {
  debate_requirements: 'Hội đồng · yêu cầu',
  debate_plan: 'Hội đồng · kế hoạch',
  debate_solution: 'Hội đồng · hướng xử lý',
  debate_code: 'Hội đồng · code review',
  debate_test: 'Hội đồng · kết quả test',
  g_solution_review: 'H4 · Lead chốt (khi cần)',
  g3_peer_review: 'H6 · Reviewer chốt (khi cần)',
  g4_test_signoff: 'H8 · Tester chốt (khi cần)',
  build_evidence: 'Gói bằng chứng',
  g_evidence: 'Verify bằng chứng',
  dev_run: 'H3 · Bắt đầu task',
  tester_run: 'H7 · Bắt đầu test',
}

/** Chuyển JSON export của engine sang WorkflowDef. Node không có toạ độ thì tự xếp theo bậc. */
export function fromEngineExport(x: EngineWorkflowExport, id = 'task'): WorkflowDef {
  const known = Object.fromEntries(TASK_WORKFLOW.nodes.map((n) => [n.id, n]))
  const kindOf = (t?: string): NodeKind => {
    const v = (t ?? '').toLowerCase()
    if (v === 'agent' || v === 'gate' || v === 'end' || v === 'debate') return v
    if (GATE_MODES.includes(v as GateMode)) return 'gate'
    return 'worker'
  }
  const nodes: WorkflowNode[] = x.nodes.map((n) => {
    const kind = kindOf(n.type ?? n.kind)
    const mode = [n.kind, n.type].find((v) => GATE_MODES.includes(v as GateMode)) as GateMode | undefined
    return {
      id: n.id,
      label: n.label ?? EXTRA_LABELS[n.id] ?? known[n.id]?.label ?? n.id,
      kind,
      agent: n.agent ?? undefined,
      skill: n.skill ?? undefined,
      model: n.model ?? undefined,
      gateMode: kind === 'gate' ? (mode ?? 'approval') : undefined,
      gateRole: (n.actor ?? n.role ?? undefined) as GateRole | undefined,
      status: n.sets_status ? STATUS_MAP[n.sets_status] : undefined,
      pos: known[n.id]?.pos,
      panel: n.panel ?? undefined,
      judge: n.judge ?? undefined,
    }
  })
  const edges = x.edges.map((e) => ({ from: e.from, to: e.to, label: e.label ?? undefined }))
  if (nodes.some((n) => !n.pos)) autoLayout(nodes, edges)
  return { id: x.id ?? id, name: x.name ?? `Graph ${id}`, nodes, edges }
}

/** Xếp bậc theo đường dài nhất (bỏ cạnh quay lại), gói 8 cột mỗi dải. */
function autoLayout(nodes: WorkflowNode[], edges: { from: string; to: string }[]) {
  const out = new Map<string, string[]>()
  edges.forEach((e) => out.set(e.from, [...(out.get(e.from) ?? []), e.to]))
  const order = new Map(nodes.map((n, k) => [n.id, k]))
  const rank = new Map<string, number>()
  const indeg = new Map(nodes.map((n) => [n.id, 0]))
  // chỉ giữ cạnh đi xuôi theo thứ tự khai báo (đủ để bỏ vòng lặp)
  const fwd = edges.filter((e) => (order.get(e.to) ?? 0) > (order.get(e.from) ?? 0))
  fwd.forEach((e) => indeg.set(e.to, (indeg.get(e.to) ?? 0) + 1))
  const q = nodes.filter((n) => !indeg.get(n.id)).map((n) => n.id)
  q.forEach((id) => rank.set(id, 0))
  while (q.length) {
    const id = q.shift()!
    for (const e of fwd.filter((f) => f.from === id)) {
      rank.set(e.to, Math.max(rank.get(e.to) ?? 0, (rank.get(id) ?? 0) + 1))
      indeg.set(e.to, (indeg.get(e.to) ?? 1) - 1)
      if (!indeg.get(e.to)) q.push(e.to)
    }
  }
  const used = new Set<string>()
  for (const n of nodes) {
    const r = rank.get(n.id) ?? 0
    const band = Math.floor(r / 8)
    let row = band * 3
    while (used.has(`${r % 8},${row}`)) row++
    used.add(`${r % 8},${row}`)
    n.pos = [r % 8, row]
  }
}
