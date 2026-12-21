import type { EngineWorkflowExport, GateMode, GateRole, NodeKind, Status, WorkflowDef, WorkflowNode } from './types'

/**
 * Bản sao phía UI của workflows/task.yaml v2 (flow tự động: hội đồng agent tự debate, người chỉ chốt khi leo thang).
 * Khi server có GET /api/workflows/task, UI dùng dữ liệu đó (qua fromEngineExport); bản này cho mock, nhãn và toạ độ.
 * pos = [cột, hàng]: hàng 0 hướng xử lý → code, hàng 1 review trước MR (đọc phải sang trái) và nhánh phụ,
 * hàng 2 MR → kéo develop → test, hàng 3 chốt test → bằng chứng → Done, hàng 4 nhánh bug.
 */
export const TASK_WORKFLOW: WorkflowDef = {
  id: 'task',
  name: 'Graph Task',
  nodes: [
    { id: 'dev_run', label: 'H3 · Task tự chạy', kind: 'gate', gateMode: 'trigger', gateRole: 'dev', status: 'In progress', pos: [0, 0] },
    { id: 'propose_solution', label: 'A5 Solution Agent', kind: 'agent', agent: 'solution', status: 'In progress', pos: [1, 0] },
    { id: 'debate_solution', label: 'Debate hướng xử lý', kind: 'debate', panel: [
      { agent: 'tech_lead', lens: 'Kiến trúc, đơn giản nhất, rủi ro' }, { agent: 'qa_designer', lens: 'Test phủ đủ AC' },
      { agent: 'reviewer', lens: 'Bảo mật, dữ liệu', reserve: true }, { agent: 'solution', lens: 'Bảo vệ hướng xử lý' },
    ], judge: 'Debate Moderator', status: 'In progress', pos: [2, 0] },
    { id: 'g_solution_review', label: 'H4 · Lead chốt', kind: 'gate', gateMode: 'escalation', gateRole: 'lead', status: 'In progress', pos: [3, 0] },
    { id: 'design_regression', label: 'QA · regression', kind: 'agent', agent: 'qa_designer', status: 'In progress', pos: [4, 0] },
    { id: 'write_tests', label: 'Test Writer', kind: 'agent', agent: 'test_writer', status: 'In progress', pos: [5, 0] },
    { id: 'implement', label: 'Dev Agent', kind: 'agent', agent: 'dev', status: 'In progress', pos: [6, 0] },
    { id: 'design_tests', label: 'QA Designer', kind: 'agent', agent: 'qa_designer', pos: [0, 1] },
    { id: 'analyze_root_cause', label: 'A5 · gốc bug', kind: 'agent', agent: 'solution', status: 'In progress', pos: [1, 1] },
    { id: 'escalate', label: 'H9 · Lead xử lý', kind: 'gate', gateMode: 'approval', gateRole: 'lead', pos: [2, 1] },
    { id: 'review_ai', label: 'Review Agent', kind: 'agent', agent: 'reviewer', status: 'In progress', pos: [5, 1] },
    { id: 'open_pr', label: 'Mở MR · assign dev', kind: 'worker', agent: 'github_sync', status: 'In review', pos: [0, 2] },
    { id: 'debate_code', label: 'Debate code', kind: 'debate', panel: [
      { agent: 'tech_lead', lens: 'Đúng hướng đã chốt' }, { agent: 'reviewer', lens: 'Nghiệp vụ, bảo mật, chất lượng' },
      { agent: 'qa_designer', lens: 'Test chứng minh AC', reserve: true }, { agent: 'dev', lens: 'Bảo vệ code' },
    ], judge: 'Debate Moderator', status: 'In review', pos: [1, 2] },
    { id: 'g3_peer_review', label: 'H6 · Reviewer chốt', kind: 'gate', gateMode: 'escalation', gateRole: 'reviewer', status: 'In review', pos: [2, 2] },
    { id: 'sync_pr', label: 'Kéo develop vào branch', kind: 'worker', agent: 'github_sync', status: 'In review', pos: [4, 1] },
    { id: 'sync_for_test', label: 'Kéo develop · assign tester', kind: 'worker', agent: 'github_sync', status: 'Need test', pos: [3, 2] },
    { id: 'check_before_debate', label: 'Kiểm tụt develop', kind: 'worker', agent: 'github_sync', status: 'Testing', pos: [3, 1] },
    { id: 'check_before_merge', label: 'Kiểm tụt develop', kind: 'worker', agent: 'github_sync', status: 'Testing', pos: [5, 4] },
    { id: 'merge', label: 'Merge (CI xanh)', kind: 'worker', agent: 'github_sync', status: 'Testing', pos: [4, 4] },
    { id: 'tester_run', label: 'H7 · QA tự chạy', kind: 'gate', gateMode: 'trigger', gateRole: 'tester', status: 'Testing', pos: [4, 2] },
    { id: 'run_tests', label: 'QA Runner', kind: 'agent', agent: 'qa_runner', status: 'Testing', pos: [5, 2] },
    { id: 'verify_fixes', label: 'QA · verify bug', kind: 'agent', agent: 'qa_runner', status: 'Testing', pos: [6, 2] },
    { id: 'debate_test', label: 'Debate kết quả test', kind: 'debate', panel: [
      { agent: 'qa_runner', lens: 'Bằng chứng từng case' }, { agent: 'qa_designer', lens: 'Case fail đúng AC?', when: 'test_run.verdict = fail' },
      { agent: 'dev', lens: 'Bảo vệ code', when: 'test_run.verdict = fail' },
    ], judge: 'Debate Moderator', status: 'Testing', pos: [7, 2] },
    { id: 'g4_test_signoff', label: 'H8 · Tester chốt', kind: 'gate', gateMode: 'escalation', gateRole: 'tester', status: 'Testing', pos: [7, 3] },
    { id: 'export_report', label: 'Xuất báo cáo test', kind: 'worker', agent: 'test_reporter', status: 'Testing', pos: [6, 3] },
    { id: 'build_evidence', label: 'Đẩy evidence lên git', kind: 'worker', agent: 'test_reporter', status: 'Testing', pos: [5, 3] },
    { id: 'g_evidence', label: 'H11 · Lead duyệt evidence', kind: 'gate', gateMode: 'approval', gateRole: 'lead', status: 'Testing', pos: [4, 3] },
    { id: 'close', label: 'Đóng issue', kind: 'worker', agent: 'github_sync', status: 'Done', pos: [3, 3] },
    { id: 'done', label: 'Done', kind: 'end', status: 'Done', pos: [2, 3] },
    { id: 'draft_bugs', label: 'QA · soạn bug', kind: 'agent', agent: 'qa_runner', status: 'Testing', pos: [7, 4] },
    { id: 'log_bugs', label: 'Log Bug issue', kind: 'worker', agent: 'github_sync', status: 'In progress', pos: [6, 4] },
  ],
  edges: [
    { from: 'design_tests', to: 'dev_run', label: 'test case' },
    { from: 'dev_run', to: 'propose_solution' },
    { from: 'propose_solution', to: 'debate_solution' },
    { from: 'debate_solution', to: 'g_solution_review' },
    { from: 'debate_solution', to: 'propose_solution', label: 'sửa' },
    { from: 'g_solution_review', to: 'design_regression', label: 'ok' },
    { from: 'g_solution_review', to: 'propose_solution', label: 'đổi hướng' },
    { from: 'g_solution_review', to: 'escalate', label: '> 3 lần' },
    { from: 'design_regression', to: 'write_tests' },
    { from: 'write_tests', to: 'implement' },
    { from: 'implement', to: 'review_ai' },
    { from: 'implement', to: 'escalate', label: '> 4 lần' },
    { from: 'review_ai', to: 'sync_pr', label: 'đạt' },
    { from: 'sync_pr', to: 'open_pr' },
    { from: 'sync_pr', to: 'implement', label: 'xung đột' },
    { from: 'review_ai', to: 'implement', label: 'chưa đạt' },
    { from: 'open_pr', to: 'debate_code' },
    { from: 'debate_code', to: 'g3_peer_review' },
    { from: 'debate_code', to: 'implement', label: 'sửa' },
    { from: 'g3_peer_review', to: 'sync_for_test', label: 'ok' },
    { from: 'g3_peer_review', to: 'implement', label: 'changes' },
    { from: 'g3_peer_review', to: 'escalate', label: '> 5 lần' },
    { from: 'sync_for_test', to: 'tester_run' },
    { from: 'sync_for_test', to: 'implement', label: 'xung đột' },
    { from: 'tester_run', to: 'run_tests' },
    { from: 'run_tests', to: 'verify_fixes' },
    { from: 'verify_fixes', to: 'check_before_debate' },
    { from: 'check_before_debate', to: 'debate_test', label: 'bằng' },
    { from: 'check_before_debate', to: 'sync_pr', label: 'tụt develop' },
    { from: 'debate_test', to: 'g4_test_signoff' },
    { from: 'debate_test', to: 'run_tests', label: 'chạy lại' },
    { from: 'g4_test_signoff', to: 'export_report', label: 'pass' },
    { from: 'g4_test_signoff', to: 'draft_bugs', label: 'bug' },
    { from: 'g4_test_signoff', to: 'escalate', label: '> 4 lần' },
    { from: 'draft_bugs', to: 'log_bugs' },
    { from: 'log_bugs', to: 'analyze_root_cause' },
    { from: 'analyze_root_cause', to: 'design_tests', label: 'bug, cùng MR', keepLabel: true },
    { from: 'export_report', to: 'build_evidence' },
    { from: 'build_evidence', to: 'g_evidence' },
    { from: 'g_evidence', to: 'check_before_merge', label: 'ok' },
    { from: 'check_before_merge', to: 'merge', label: 'bằng' },
    { from: 'check_before_merge', to: 'sync_pr', label: 'tụt develop' },
    { from: 'merge', to: 'close' },
    { from: 'merge', to: 'implement', label: 'CI đỏ' },
    { from: 'g_evidence', to: 'run_tests', label: 'sửa' },
    { from: 'g_evidence', to: 'escalate', label: '> 3 lần' },
    { from: 'close', to: 'done' },
    { from: 'escalate', to: 'propose_solution', label: 'tiếp' },
  ],
}

/**
 * Gom 31 bước của task thành khối để sơ đồ đỡ rối. Mỗi khối 1 đến 3 bước liền nhau; 3 hội đồng debate (⚖) và cổng
 * người (H4, H6, H8, H9, H11) đứng riêng để nhìn là thấy. Hover vào khối thì hiện danh sách bước; bấm khối ⚖ xem biên bản.
 */
export interface WorkflowGroup { id: string; label: string; nodes: string[]; pos: [number, number] }
export const TASK_GROUPS: WorkflowGroup[] = [
  { id: 'b_start', label: 'Bắt đầu', nodes: ['design_tests', 'dev_run'], pos: [0, 0] },
  { id: 'b_checkpoint', label: 'Checkpoint', nodes: ['propose_solution'], pos: [1, 0] },
  { id: 'debate_solution', label: '⚖ Debate hướng xử lý', nodes: ['debate_solution'], pos: [2, 0] },
  { id: 'g_solution_review', label: 'H4 · Lead chốt', nodes: ['g_solution_review'], pos: [3, 0] },
  { id: 'b_tests', label: 'Viết test', nodes: ['design_regression', 'write_tests'], pos: [4, 0] },
  { id: 'b_code', label: 'Code', nodes: ['implement'], pos: [5, 0] },
  { id: 'b_review', label: 'Review AI (1 lượt)', nodes: ['review_ai'], pos: [6, 0] },
  { id: 'b_mr', label: 'Kéo develop · Mở MR', nodes: ['sync_pr', 'open_pr'], pos: [0, 1] },
  { id: 'debate_code', label: '⚖ Debate code', nodes: ['debate_code'], pos: [1, 1] },
  { id: 'g3_peer_review', label: 'H6 · Reviewer chốt', nodes: ['g3_peer_review'], pos: [2, 1] },
  { id: 'b_to_test', label: 'Kéo develop · test', nodes: ['sync_for_test', 'tester_run'], pos: [3, 1] },
  { id: 'b_test', label: 'Chạy test', nodes: ['run_tests', 'verify_fixes', 'check_before_debate'], pos: [4, 1] },
  { id: 'debate_test', label: '⚖ Debate kết quả test', nodes: ['debate_test'], pos: [5, 1] },
  { id: 'g4_test_signoff', label: 'H8 · Tester chốt', nodes: ['g4_test_signoff'], pos: [6, 1] },
  { id: 'escalate', label: 'H9 · Lead xử lý', nodes: ['escalate'], pos: [1, 2] },
  { id: 'b_bug', label: 'Bug', nodes: ['draft_bugs', 'log_bugs', 'analyze_root_cause'], pos: [2, 2] },
  { id: 'b_done', label: 'Done', nodes: ['close', 'done'], pos: [3, 2] },
  { id: 'b_merge', label: 'Merge (CI xanh)', nodes: ['check_before_merge', 'merge'], pos: [4, 2] },
  { id: 'g_evidence', label: 'H11 · Lead duyệt', nodes: ['g_evidence'], pos: [5, 2] },
  { id: 'b_evidence', label: 'Evidence', nodes: ['export_report', 'build_evidence'], pos: [6, 2] },
]

/**
 * Xếp các khối thành 5 chặng đọc từ trái sang phải, mỗi chặng đọc từ trên xuống. Chỉ vẽ đường chính (happy path);
 * các đường quay lại (sửa, đổi hướng, tụt develop…) ghi thành chữ nhỏ "↩ về …" trên khối thay vì vẽ mũi tên.
 * Khối trong SIDE_BLOCKS là nhánh phụ (bug, leo thang), đứng riêng dưới các chặng.
 */
export interface WorkflowPhase { id: string; label: string; blocks: string[] }
export const TASK_PHASES: WorkflowPhase[] = [
  { id: 'p_solution', label: 'Hướng xử lý', blocks: ['b_start', 'b_checkpoint', 'debate_solution', 'g_solution_review'] },
  { id: 'p_code', label: 'Code', blocks: ['b_tests', 'b_code', 'b_review'] },
  { id: 'p_review', label: 'Review MR', blocks: ['b_mr', 'debate_code', 'g3_peer_review'] },
  { id: 'p_test', label: 'Test', blocks: ['b_to_test', 'b_test', 'debate_test', 'g4_test_signoff'] },
  { id: 'p_ship', label: 'Bàn giao', blocks: ['b_evidence', 'g_evidence', 'b_merge', 'b_done'] },
]
export const SIDE_BLOCKS: { id: string; hint: string }[] = [
  { id: 'b_bug', hint: 'H8 thấy bug → soạn bug, tìm gốc → quay lại Code trên cùng MR' },
  { id: 'escalate', hint: 'Một vòng sửa lặp quá số lần → Lead quyết rồi chạy tiếp' },
]

/** Lanes chỉ dùng được khi mọi node của task đều nằm trong một khối có chặng. */
export function lanesFit(def: WorkflowDef): boolean {
  if (def.id !== 'task') return false
  const inGroups = new Set(TASK_GROUPS.flatMap((g) => g.nodes))
  const placed = new Set([...TASK_PHASES.flatMap((p) => p.blocks), ...SIDE_BLOCKS.map((s) => s.id)])
  return def.nodes.every((n) => inGroups.has(n.id)) && TASK_GROUPS.every((g) => placed.has(g.id))
}

/** Model mặc định theo agent (nhóm suy luận / thực thi / verifier). Engine export sẽ ghi đè bằng field model. */
export const AGENT_MODELS: Record<string, string> = {
  qa_designer: 'worker',
  solution: 'reasoning',
  test_writer: 'worker',
  dev: 'worker',
  reviewer: 'verifier',
  qa_runner: 'verifier',
  moderator: 'verifier',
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

/** Nhãn cho node của flow dự án (node task lấy nhãn từ TASK_WORKFLOW). */
const EXTRA_LABELS: Record<string, string> = {
  debate_requirements: 'Debate yêu cầu',
  debate_plan: 'Debate kế hoạch',
  debate_change: 'Debate change request',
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
      label: n.label ?? known[n.id]?.label ?? EXTRA_LABELS[n.id] ?? n.id,
      kind,
      agent: n.agent ?? undefined,
      skill: n.skill ?? undefined,
      model: n.model ?? undefined,
      gateMode: kind === 'gate' ? (mode ?? 'approval') : undefined,
      gateRole: ((n.actor === 'assignee' ? 'dev' : n.actor) ?? n.role ?? undefined) as GateRole | undefined,
      status: n.sets_status ? STATUS_MAP[n.sets_status] : undefined,
      pos: known[n.id]?.pos,
      panel: n.panel ?? undefined,
      judge: n.judge ?? undefined,
    }
  })
  const knownEdge = (f: string, t: string) => TASK_WORKFLOW.edges.find((e) => e.from === f && e.to === t)
  const edges = x.edges.map((e) => ({ from: e.from, to: e.to, label: e.label ?? knownEdge(e.from, e.to)?.label, keepLabel: knownEdge(e.from, e.to)?.keepLabel }))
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
