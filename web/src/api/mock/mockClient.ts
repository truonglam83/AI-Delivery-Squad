import type {
  Artifact,
  ConfirmInfo,
  DebateMinutes,
  DebatePointView,
  DebateSpeechView,
  ConnectInput,
  EnableRepoInput,
  GateDecision,
  GitConnection,
  Member,
  RepoEntry,
  SshKeyInfo,
  GeneratedKey,
  Issue,
  LogLine,
  NodeState,
  PreviewSession,
  ProjectConfig,
  ProjectRun,
  RunEvent,
  RunState,
  Status,
  Workspace,
  WorkspaceApi,
  WorkspaceRegistry,
} from '../types'
import { looksLikePrivateKey, parseRepoUrl } from '../repoUrl'
import { AGENT_MODELS, TASK_WORKFLOW } from '../workflow'
import { store } from '../../state/store'
import { PROJECT, PROJECT_HR, TEAM, SEED_ISSUES, SEED_ISSUES_HR, SEED_PROJECT_RUNS, type SeedIssue } from './data'

/**
 * Mock backend chạy hoàn toàn trong trình duyệt.
 * Mô phỏng LangGraph theo workflows/task.yaml v2 của engine: chạy node, tự đi qua node tự động và hội đồng debate,
 * cổng escalation tự qua khi hội đồng đồng thuận, chỉ dừng chờ người khi leo thang. Phát sự kiện như SSE.
 * Task và test tự chạy như mặc định của engine (manual_task_start / manual_test_start = false): không có nút bấm Run.
 * Luật leo thang của mock: task từ 5 point coi là rủi ro cao, hội đồng hướng xử lý gọi Lead chốt (H4) một lần;
 * seed có thể ép một cổng leo thang (DB.forced) để có sẵn việc chờ người.
 * Mỗi workspace có kho dữ liệu riêng (localStorage), nên vào workspace nào chỉ thấy issue của repo đó.
 */

const VERSION = 'v11'
const HOUR = 3600_000
/** Bản demo chạy chậm lại để xem được từng bước. */
const SLOW = 2
/** Số task agent chạy cùng lúc; task khác xếp hàng rồi chạy lần lượt. */
const MAX_LIVE = 2

interface DB {
  issues: Issue[]
  runs: Record<number, RunState>
  previews: Record<number, PreviewSession>
  projectRuns: ProjectRun[]
  nextNumber: number
  /** Cổng bị ép leo thang theo issue (seed); xoá khi người Approve cổng đó. */
  forced?: Record<number, string[]>
  /** Task đang xếp hàng chờ tới lượt agent chạy tiếp ở node này. */
  queued?: Record<number, string>
}

/* ---------- Kịch bản cho từng node tự động ---------- */

interface NodeScript {
  /** Sub-agent chạy song song trong node: [tên, tóm tắt khi xong] */
  subagents?: [string, string][]
  durationMs: number
  logs: (i: Issue, r: RunState, p: ProjectConfig) => string[]
  summary: (i: Issue, r: RunState) => string
  tokens?: number
  artifacts?: (i: Issue, r: RunState, p: ProjectConfig) => Omit<Artifact, 'createdAt'>[]
}

const slug = (s: string) =>
  s
    .normalize('NFD')
    .replace(/[̀-ͯ]/g, '')
    .replace(/đ/g, 'd')
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-|-$/g, '')
    .slice(0, 32)

const branchOf = (i: Issue) => `${i.type === 'bug' ? 'bug' : 'feat'}/${i.number}-${slug(i.title.replace(/^Bug:\s*/, ''))}`
const web = (p: ProjectConfig, path: string) => (p.webBase ? `${p.webBase}/${path}` : undefined)

const SCRIPTS: Record<string, NodeScript> = {
  design_tests: {
    durationMs: 3000,
    tokens: 4200,
    logs: (i) => [
      `Đọc issue #${i.number} và acceptance criteria`,
      'Skill: thiết kế test case (BVA 3 điểm, happy, edge)',
      'Sinh test case happy path',
      'Sinh test case biên',
      'Sinh test case lỗi đầu vào',
      `Gắn 6 test case vào issue #${i.number}`,
    ],
    summary: () => '6 test case (2 happy, 3 biên, 1 lỗi)',
    artifacts: (i) => [
      {
        kind: 'test_cases',
        title: `Test case cho #${i.number}`,
        body: 'TC-01 happy path\nTC-02 happy path (nhiều dữ liệu)\nTC-03 biên dưới\nTC-04 biên trên\nTC-05 biên +1\nTC-06 đầu vào không hợp lệ',
      },
    ],
  },
  propose_solution: {
    durationMs: 3500,
    tokens: 6100,
    logs: (i, r, p) => {
      const fb = r.logs.filter((l) => l.nodeId === '_feedback').slice(-1)[0]
      return [
        `git clone ${p.repoUrl} (SSH key của workspace)`,
        `Đọc issue #${i.number}: ${i.title}`,
        ...(fb ? [`Góp ý của Lead cần xử lý: ${fb.text}`] : []),
        'Đọc code liên quan (chỉ đọc)',
        'Đề xuất hướng xử lý: 3 file, impact thấp, 2 phương án, chọn phương án A',
      ]
    },
    summary: () => 'SolutionProposal: 3 file, impact thấp',
    artifacts: () => [{ kind: 'spec', title: 'Đề xuất hướng xử lý (SolutionProposal)', body: 'Phương án A (chọn): sửa service + route, thêm test\nPhương án B: tách module mới (tốn hơn)\nFile: app/services/*.py, app/api/routes.py, tests/*\nImpact: low · Rủi ro: thấp' }],
  },
  debate_solution: {
    durationMs: 5000,
    tokens: 7400,
    logs: (i) => [
      'Hội đồng: Tech Lead (kiến trúc), QA Designer (test phủ AC), A5 bảo vệ hướng xử lý' + (i.points >= 5 ? ', Review Agent (bảo mật, impact cao)' : ''),
      'Vòng 1 · Tech Lead: đồng ý, gợi ý gom hằng số vào config (minor)',
      'Vòng 1 · QA Designer: đồng ý, 6 test case phủ đủ AC',
      'Vòng 1 · A5: nhận góp ý minor, giữ phương án A',
      i.points >= 5 ? 'Trọng tài: đồng thuận nhưng rủi ro cao (≥ 5 point) → cần Lead chốt' : 'Trọng tài: đồng thuận, tin cậy 0.86, rủi ro thấp',
    ],
    summary: (i) => (i.points >= 5 ? 'Đồng thuận, rủi ro cao: leo thang Lead' : 'Đồng thuận sau 1 vòng · tin cậy 0.86'),
    artifacts: () => [{ kind: 'review', title: 'Biên bản hội đồng · hướng xử lý', body: 'P1-01 [minor] gom hằng số vào config: A5 nhận\nKết luận: approve' }],
  },
  design_regression: {
    durationMs: 2000,
    tokens: 2600,
    logs: () => ['Tìm tính năng dùng chung file sẽ sửa', 'Thêm 2 case regression'],
    summary: () => '2 case regression',
  },
  write_tests: {
    durationMs: 3500,
    tokens: 5200,
    logs: () => ['Skill: viết test trước (TDD)', 'Viết tests/test_service.py: 8 test', 'Chạy pytest: 8 failed (đúng mong đợi, chưa có code)'],
    summary: () => '8 test viết trước',
  },
  implement: {
    subagents: [
      ['dev:backend', 'service + API, 9 test pass'],
      ['dev:frontend', 'màn hình + form, 3 test pass'],
      ['dev:migration', 'migration V/U, 2 test pass'],
    ],
    durationMs: 7000,
    tokens: 16500,
    logs: (i) => [
      'Nạp skill: coding_standards, database_standards',
      `git worktree add .worktrees/${i.number} -b ${branchOf(i)}`,
      'Sinh code: app/services/service.py',
      'Sinh code: app/api/routes.py',
      'Chạy pytest: 14 passed in 1.82s',
      'Chạy ruff: không có lỗi',
      `git commit -m "${i.type === 'bug' ? 'fix' : 'feat'}: ${i.title}"`,
    ],
    summary: () => '3 file thay đổi, 14 test pass',
    artifacts: (i) => [
      {
        kind: 'code',
        title: `Thay đổi trên ${branchOf(i)}`,
        body: 'M app/services/service.py (+86 −12)\nM app/api/routes.py (+24 −3)\nA tests/test_service.py (+112)',
      },
    ],
  },
  self_review: {
    durationMs: 1500,
    tokens: 2100,
    logs: () => ['Dev Agent tự đọc lại diff', 'Dọn 1 import thừa'],
    summary: () => 'Tự review: sửa 1 lỗi nhỏ',
  },
  review_security: {
    durationMs: 1500,
    tokens: 2400,
    logs: () => ['Kiểm tra phân quyền, dữ liệu nhạy cảm, SQL injection'],
    summary: () => 'Không có lỗ hổng',
  },
  review_tests: {
    durationMs: 1500,
    tokens: 2200,
    logs: () => ['Đối chiếu test với AC và test case'],
    summary: () => 'Test phủ đủ AC',
  },
  open_pr: {
    durationMs: 1500,
    logs: (i, _r, p) => [
      `git push origin ${i.branch} (SSH key của workspace)`,
      i.parent ? `Mở MR mới vào ${p.defaultBranch}: Sửa bug #${i.number} · Issue gốc #${i.parent}` : `Mở MR vào ${p.defaultBranch}: Refs #${i.number}`,
      ...(i.parent ? [`Comment link MR lên bug #${i.number} và issue gốc #${i.parent}`] : []),
      `Assign dev ${i.assignee}, add reviewer ${i.reviewer} vào MR`,
      'Đổi label: status: In review',
    ],
    summary: (i) => i.parent ? `MR mới #${i.prNumber} sửa bug #${i.number}, link issue gốc #${i.parent}` : `MR #${i.prNumber}, assign ${i.assignee}, reviewer ${i.reviewer}`,
    artifacts: (i, _r, p) => [{ kind: 'pr', title: `PR #${i.prNumber} · ${i.branch}`, url: web(p, `pull/${i.prNumber}`) }],
  },
  review_ai: {
    subagents: [
      ['review:correctness', 'đúng spec, 1 NIT'],
      ['review:security', 'không có lỗ hổng'],
      ['review:tests', 'đủ test biên, 1 NIT'],
    ],
    durationMs: 5000,
    tokens: 11200,
    logs: (i) => [
      `Đọc diff PR #${i.prNumber}`,
      'Model verifier (khác model của Dev Agent)',
      'Skill: review_checklist',
      'Đối chiếu với kế hoạch và test case',
      'Kiểm tra bảo mật, độ chính xác số',
      `Comment lên PR #${i.prNumber}`,
    ],
    summary: () => '92/100 · 0 BLOCKER · 2 NIT',
    artifacts: (i, _r, p) => [
      {
        kind: 'review',
        title: 'Bản chấm Review Agent: 92/100',
        url: web(p, `pull/${i.prNumber}`),
        body: '[NIT] Đặt tên hằng số viết hoa\n[NIT] Thêm docstring cho hàm tính',
      },
    ],
  },
  debate_code: {
    durationMs: 5000,
    tokens: 8300,
    logs: (i) => [
      `Hội đồng đọc diff MR #${i.prNumber}: Tech Lead, Review Agent, Dev Agent bảo vệ code`,
      'Vòng 1 · Tech Lead: đúng hướng đã chốt',
      'Vòng 1 · Review Agent: 2 NIT, không có blocker',
      'Vòng 1 · Dev Agent: nhận 2 NIT, sửa ở commit sau',
      'Trọng tài: đồng thuận, tin cậy 0.9',
      `Post biên bản lên MR #${i.prNumber}`,
    ],
    summary: () => 'Đồng thuận sau 1 vòng · tin cậy 0.9',
    artifacts: (i, _r, p) => [{ kind: 'review', title: 'Biên bản hội đồng · code review', url: web(p, `pull/${i.prNumber}`), body: 'P1-01 [nit] tên hằng số\nP1-02 [nit] docstring\nKết luận: approve' }],
  },
  merge: {
    durationMs: 1500,
    logs: (i, _r, p) => [`MR #${i.prNumber} qua cổng G3`, `Chờ CI trên commit cuối của MR #${i.prNumber}: xanh (CI đỏ thì không merge, Dev Agent sửa)`, `Squash merge vào ${p.defaultBranch}`, 'Đổi label: status: Need test', `Assign tester ${i.tester} trên GitHub`],
    summary: (i) => `Merge MR #${i.prNumber}, assign tester ${i.tester}`,
  },
  run_tests: {
    subagents: [
      ['qa:api', 'TC-01..TC-03 pass'],
      ['qa:ui', 'TC-04..TC-06 pass'],
    ],
    durationMs: 7000,
    tokens: 9800,
    logs: (_i, _r, p) => [
      `Checkout ${p.defaultBranch} mới nhất, cài dependency`,
      'Model verifier, chạy 6 test case',
      'TC-01 happy path ............ PASS',
      'TC-02 happy path (nhiều) .... PASS',
      'TC-03 biên dưới ............. PASS',
      'TC-04 biên trên ............. PASS',
      'TC-05 biên +1 ............... PASS',
      'TC-06 đầu vào không hợp lệ .. PASS',
    ],
    summary: () => '6/6 test case pass',
    artifacts: (i) => [{ kind: 'test_result', title: `Kết quả test #${i.number}: 6/6 pass`, body: 'TC-01..TC-06 PASS' }],
  },
  verify_fixes: {
    durationMs: 1500,
    logs: () => ['Chạy lại case của bug đã sửa'],
    summary: () => 'Không có bug cần verify lại',
  },
  debate_test: {
    durationMs: 4000,
    tokens: 5200,
    logs: () => ['Hội đồng: QA Runner (bằng chứng từng case)', 'Vòng 1 · QA Runner: 6/6 case có ảnh và kết quả khớp mong đợi', 'Trọng tài: đồng thuận, tin cậy 0.92'],
    summary: () => 'Đồng thuận: pass · tin cậy 0.92',
  },
  export_report: {
    durationMs: 1500,
    logs: (i) => [`Xuất file Excel kết quả test #${i.number}`],
    summary: () => 'Báo cáo test (xlsx)',
  },
  build_evidence: {
    durationMs: 1500,
    logs: (i) => [`Gom bằng chứng #${i.number}: MR, diff, test case pass, ảnh, json kết quả, biên bản debate`, `Ghi artifacts/test-evidence/TASK-${i.number}/evidence.json`],
    summary: () => 'Gói bằng chứng đủ',
    artifacts: (i) => [{ kind: 'test_result', title: `Gói bằng chứng #${i.number}`, body: 'src: MR + diff\ntest: 6/6 pass, ảnh từng case\njson: kết quả chạy\ndebate: 3 biên bản\nThiếu: không' }],
  },
  close: {
    durationMs: 800,
    logs: (i) => [`Đóng issue #${i.number}`, 'Đổi label: status: Done'],
    summary: () => 'Đã đóng issue',
  },
}

/* ---------- Tiện ích ---------- */

const iso = (t: number) => new Date(t).toISOString()
const node = (id: string) => TASK_WORKFLOW.nodes.find((x) => x.id === id)
const nodeLabel = (id: string) => node(id)?.label ?? id
const TEST_CHAIN = ['tester_run', 'run_tests', 'verify_fixes', 'debate_test', 'g4_test_signoff', 'export_report', 'build_evidence', 'g_evidence', 'close', 'done']
const FIX_CHAIN = ['implement', 'self_review', 'review_security', 'review_tests', 'review_ai', 'open_pr', 'debate_code', 'g3_peer_review']
const DEV_CHAIN = ['dev_run', 'propose_solution', 'debate_solution', 'g_solution_review', 'design_regression', 'write_tests', ...FIX_CHAIN, 'merge', ...TEST_CHAIN]
/** Câu hỏi agent đưa cho người khi dừng ở cổng (khối "Agent cần bạn chốt"), theo cổng. */
function confirmFor(gate: string, i: Issue, note: string, webBase?: string): ConfirmInfo {
  const high = i.points >= 5
  switch (gate) {
    case 'g_evidence':
      return {
        gate,
        question: 'Evidence đủ để Done chưa?',
        reasons: ['Đầu ra cuối là người: Lead review evidence rồi approve thì task mới Done'],
        points: [],
        summary: 'Gói evidence: MR và commit, 6/6 test case pass kèm ảnh, file xlsx, JSON biên bản 3 hội đồng debate.',
        recommendation: 'approve',
        draft: 'Evidence đủ: source, test tự động xanh, 6/6 case pass có ảnh.',
        evidenceUrl: webBase ? `${webBase}/tree/evidence/TASK-${i.number}/evidence/TASK-${i.number}` : undefined,
      }
    case 'g_solution_review':
      return {
        gate,
        question: 'Hướng xử lý này đủ tốt để viết test và code chưa?',
        reasons: high ? [`Rủi ro cao: task ${i.points} point, dự án đặt rủi ro cao luôn cần người chốt`] : ['Hết 3 vòng debate vẫn còn 1 điểm chặn chưa thống nhất'],
        points: [{ id: 'P2-01', target: 'app/services/report.py', claim: 'Sửa hàm dùng chung với báo cáo tháng, chưa có case hồi quy', severity: high ? 'major' : 'blocker', suggestion: 'Thêm 2 case hồi quy cho báo cáo tháng trước khi sửa' }],
        summary: 'Hội đồng đồng ý phương án A (sửa service + route). Tech Lead lo ảnh hưởng tới báo cáo tháng.',
        recommendation: 'approve',
        draft: `Dear @${i.assignee},\n\nĐồng ý phương án A. Thêm 2 case hồi quy cho báo cáo tháng (P2-01) trước khi sửa hàm dùng chung.\n\nThanks,`,
      }
    case 'g3_peer_review':
      return {
        gate,
        question: `MR #${i.prNumber ?? ''} merge được chưa?`,
        reasons: ['Review Agent vẫn phản đối ở vòng cuối, dự án đặt còn agent phản đối thì gọi người'],
        points: [{ id: 'P2-01', target: 'app/pdf/form.py:42', claim: 'Font tiếng Việt chưa nhúng vào PDF, máy không có font sẽ lỗi dấu', severity: 'blocker', suggestion: 'Nhúng font DejaVu Sans vào file PDF' }],
        summary: 'Dev Agent cho rằng máy chủ luôn có font; Review Agent không đồng ý.',
        recommendation: 'change_request',
        draft: `Dear @${i.assignee},\n\nNhờ nhúng font vào PDF (P2-01) để không phụ thuộc máy in.\n\nThanks,`,
      }
    case 'g4_test_signoff':
      return {
        gate,
        question: 'Kết quả test có đạt không?',
        reasons: ['TC-04 fail: hội đồng chưa thống nhất là bug thật hay test case sai'],
        points: [{ id: 'P1-01', target: 'TC-04', claim: 'Nhập 15.000.000 bị báo không hợp lệ', severity: 'major', suggestion: 'Log bug: form không nhận dấu chấm phân cách nghìn' }],
        summary: 'QA Runner coi là bug, Dev Agent cho rằng test case nhập sai định dạng.',
        recommendation: 'change_request',
        draft: 'Form không nhận dấu chấm phân cách nghìn',
      }
    default:
      return { gate, question: 'Cho task chạy tiếp hay dừng?', reasons: [note], points: [] }
  }
}

const DEBATE_GATE: Record<string, string> = { debate_solution: 'g_solution_review', debate_code: 'g3_peer_review', debate_test: 'g4_test_signoff' }
const AGENT_NAME: Record<string, string> = {
  tech_lead: 'Tech Lead', qa_designer: 'QA Designer', reviewer: 'Review Agent', solution: 'A5 Solution', dev: 'Dev Agent', qa_runner: 'QA Runner',
}

/** Biên bản hội đồng mẫu: ai nói gì, trọng tài kết luận ra sao. escalated = hội đồng không tự chốt, gọi người. */
function debateFor(nodeId: string, i: Issue, escalated: boolean): DebateMinutes {
  const sp = (agent: string, stance: 'agree' | 'object', note: string, points: DebatePointView[] = [], rebuttals?: { ref?: string; reason: string }[]): DebateSpeechView => ({
    agent: AGENT_NAME[agent] ?? agent, lens: node(nodeId)?.panel?.find((p) => p.agent === agent)?.lens ?? '', stance, note, points, rebuttals,
  })
  const pt = (id: string, severity: string, target: string, claim: string, suggestion: string): DebatePointView => ({ id, severity, target, claim, suggestion })
  if (nodeId === 'debate_solution') {
    const risk = pt('P1-02', 'major', 'app/services/report.py', 'Sửa hàm dùng chung với báo cáo tháng, chưa có case hồi quy', 'Thêm 2 case hồi quy cho báo cáo tháng trước khi sửa')
    const speeches = [
      sp('tech_lead', 'agree', 'Phương án A đơn giản nhất, đúng kiến trúc service + route.', [pt('P1-01', 'minor', 'app/services/tax.py', 'Hằng số bậc thuế đang viết cứng', 'Gom hằng số vào config')]),
      sp('qa_designer', 'agree', '6 test case phủ đủ AC, có case biên.'),
      ...(i.points >= 5 ? [sp('reviewer', 'object', 'Impact cao: đụng phần dùng chung.', [risk])] : []),
      sp('solution', 'agree', 'Nhận P1-01, giữ phương án A.', [], i.points >= 5 ? [{ ref: 'P1-02', reason: 'Báo cáo tháng chỉ đọc kết quả, không gọi hàm đã sửa' }] : undefined),
    ]
    return {
      nodeId, question: 'Hướng xử lý này đủ tốt để viết test và code chưa?', outcome: escalated ? 'escalate' : 'consensus',
      confidence: escalated ? 0.62 : 0.86, risk: i.points >= 5 ? 'high' : 'low',
      summary: escalated ? 'Hội đồng đồng ý phương án A nhưng Review Agent lo ảnh hưởng báo cáo tháng; task rủi ro cao nên gọi Lead chốt.' : 'Đồng thuận phương án A sau 1 vòng, A5 đã nhận góp ý gom hằng số.',
      escalation: escalated ? ['Rủi ro cao (≥ 5 point): dự án đặt luôn cần người chốt'] : [],
      rounds: [{ round: 1, speeches, judgement: { outcome: escalated ? 'escalate' : 'consensus', confidence: escalated ? 0.62 : 0.86, summary: escalated ? 'Còn P1-02 chưa thống nhất.' : 'Không còn điểm chặn.' } }],
      unresolved: escalated && i.points >= 5 ? [risk] : [],
    }
  }
  if (nodeId === 'debate_code') {
    const font = pt('P2-01', 'blocker', 'app/pdf/form.py:42', 'Font tiếng Việt chưa nhúng vào PDF, máy không có font sẽ lỗi dấu', 'Nhúng font DejaVu Sans vào file PDF')
    const r1 = [
      sp('tech_lead', 'agree', 'Code đúng hướng đã chốt ở H4.'),
      sp('reviewer', 'agree', 'Logic đúng, chỉ còn nit.', [pt('P1-01', 'nit', 'app/services/tax.py:18', 'Tên hằng số chưa rõ nghĩa', 'Đổi BRACKETS thành TAX_BRACKETS')]),
      sp('dev', 'agree', 'Đã đổi tên hằng số theo P1-01.'),
    ]
    const r2 = [sp('reviewer', 'object', 'Còn lỗi font khi xuất PDF.', [font]), sp('dev', 'object', 'Máy chủ luôn cài sẵn font.', [], [{ ref: 'P2-01', reason: 'Docker image đã có fonts-dejavu' }])]
    return {
      nodeId, question: `MR #${i.prNumber ?? ''} merge được chưa?`, outcome: escalated ? 'escalate' : 'consensus',
      confidence: escalated ? 0.55 : 0.9, risk: escalated ? 'medium' : 'low',
      summary: escalated ? 'Dev Agent và Review Agent không thống nhất về font PDF sau 2 vòng: gọi reviewer chốt.' : 'Đồng thuận merge, nit đã sửa.',
      escalation: escalated ? ['Review Agent vẫn phản đối ở vòng cuối'] : [],
      rounds: [{ round: 1, speeches: r1, judgement: { outcome: escalated ? 'revise' : 'consensus', confidence: 0.9, summary: escalated ? 'Cần xem thêm phần xuất PDF.' : 'Không còn điểm chặn.' } },
        ...(escalated ? [{ round: 2, speeches: r2, judgement: { outcome: 'escalate', confidence: 0.55, summary: 'P2-01 chưa thống nhất.' } }] : [])],
      unresolved: escalated ? [font] : [],
    }
  }
  const bug = pt('P1-01', 'major', 'TC-04', 'Nhập 15.000.000 bị báo không hợp lệ', 'Log bug: form không nhận dấu chấm phân cách nghìn')
  const speeches = escalated
    ? [sp('qa_runner', 'object', 'TC-04 fail, có ảnh chụp lỗi.', [bug]), sp('qa_designer', 'object', 'Case đúng AC-03: phải nhận định dạng tiền VND.'),
       sp('dev', 'object', 'Test nhập sai định dạng.', [], [{ ref: 'P1-01', reason: 'Spec chỉ yêu cầu số nguyên' }])]
    : [sp('qa_runner', 'agree', '6/6 case pass, mỗi case có ảnh chụp.')]
  return {
    nodeId, question: 'Kết quả chạy test có đủ bằng chứng chưa?', outcome: escalated ? 'escalate' : 'consensus',
    confidence: escalated ? 0.5 : 0.93, risk: 'low',
    summary: escalated ? 'QA Runner coi là bug, Dev Agent cho rằng test case nhập sai định dạng: gọi tester chốt.' : 'Pass hết test case, đủ ảnh bằng chứng.',
    escalation: escalated ? ['Hội đồng không thống nhất bug thật hay test sai'] : [],
    rounds: [{ round: 1, speeches, judgement: { outcome: escalated ? 'escalate' : 'consensus', confidence: escalated ? 0.5 : 0.93, summary: escalated ? 'Cần tester chốt TC-04.' : 'Đạt.' } }],
    unresolved: escalated ? [bug] : [],
  }
}

/** Cổng escalation sau mỗi hội đồng: [node chạy tiếp khi đồng thuận, ai chốt, ghi chú khi leo thang]. */
const ESCALATION: Record<string, { next: string; who: 'lead' | 'reviewer' | 'tester'; note: string }> = {
  g_solution_review: { next: 'design_regression', who: 'lead', note: 'Hội đồng chưa tự chốt được hướng xử lý: chờ Lead (H4)' },
  g3_peer_review: { next: 'merge', who: 'reviewer', note: 'Hội đồng code review chưa tự chốt: chờ reviewer (H6)' },
  g4_test_signoff: { next: 'export_report', who: 'tester', note: 'Hội đồng kết quả test chưa tự chốt: chờ tester (H8)' },
}

function freshRun(n: number): RunState {
  const nodeStates: Record<string, NodeState> = {}
  for (const x of TASK_WORKFLOW.nodes) nodeStates[x.id] = 'pending'
  return { issueNumber: n, workflowId: TASK_WORKFLOW.id, status: 'idle', nodeStates, steps: [], artifacts: [], logs: [] }
}

/* ---------- Engine cho một workspace ---------- */

class MockEngine implements WorkspaceApi {
  private db: DB
  private runListeners = new Map<number, Set<(e: RunEvent) => void>>()
  private issueListeners = new Set<() => void>()
  private previewListeners = new Map<number, Set<(p: PreviewSession) => void>>()
  private timers = new Set<ReturnType<typeof setTimeout>>()
  /** Task đang có agent chạy live (để xếp hàng, chạy lần lượt từng task). */
  private live = new Set<number>()
  /** Góp ý Lead vừa gửi ở H11 (Change request), để vòng test lại đọc. */
  private leadReview: Record<number, string> = {}
  /** Đồng hồ ảo khi seed (instant mode); undefined = thời gian thật. */
  private vclock?: number
  private key: string
  private project: ProjectConfig
  private seeds: SeedIssue[]
  private seedRuns: ProjectRun[]
  /** Đang dựng dữ liệu mẫu: đi theo kịch bản seed (như bật manual_*_start), xong mới cho task tự chạy. */
  private seeding = false

  constructor(project: ProjectConfig, seeds: SeedIssue[], seedRuns: ProjectRun[]) {
    this.project = project
    this.seeds = seeds
    this.seedRuns = seedRuns
    this.key = `ads-ws-${VERSION}-${project.id}`
    const raw = store.get(this.key)
    this.db = raw ? (JSON.parse(raw) as DB) : this.seed()
    this.resumeLive()
    for (const p of this.db.projectRuns) if (p.running) this.advanceProject(p.id)
    this.kickNext()
  }

  /** Flow mặc định: task và test tự chạy (manual_task_start / manual_test_start = false). */
  private get autoTask() {
    return !this.seeding && !this.project.manualTaskStart
  }
  private get autoTest() {
    return !this.seeding && !this.project.manualTestStart
  }

  /** Một task vừa dừng (chờ người hoặc xong): cho task đang xếp hàng tiếp theo chạy. */
  private kickNext() {
    for (const i of [...this.db.issues].sort((a, b) => a.number - b.number)) {
      if (this.live.size >= MAX_LIVE) return
      this.kick(i.number)
    }
  }

  /** Task đang đứng ở nút bấm Run mà dự án để tự chạy: tự qua cổng và chạy tiếp (không ai phải bấm). */
  private kick(n: number) {
    const run = this.db.runs[n]
    const i = this.issue(n)
    if (run?.status !== 'waiting' || this.vclock !== undefined) return
    if (this.live.size >= MAX_LIVE && !this.live.has(n)) return
    const q = this.db.queued?.[n]
    if (q && run.currentNode === q) {
      delete this.db.queued![n]
      this.runLive(n, q)
      return
    }
    if (run.currentNode === 'dev_run' && this.autoTask) {
      if (this.db.issues.some((b) => b.parent === n && b.status !== 'Done')) return
      // Sau bug: chạy lại từ Bắt đầu như task mới (QA thêm test case cho bug rồi mới tới Checkpoint)
      const restart = run.nodeStates['design_tests'] === 'pending'
      for (const id of DEV_CHAIN) run.nodeStates[id] = 'pending'
      this.setStatus(i, 'In progress')
      if (restart) return this.runLive(n, 'design_tests')
      this.gateStep(n, 'dev_run', 'Tự qua', 'task tự chạy (manual_task_start = false)')
      this.runLive(n, 'propose_solution')
    } else if (run.currentNode === 'tester_run' && this.autoTest) {
      for (const id of TEST_CHAIN) run.nodeStates[id] = 'pending'
      this.gateStep(n, 'tester_run', 'Tự qua', 'QA Runner tự chạy sau merge (manual_test_start = false)')
      this.setStatus(i, 'Testing')
      this.runLive(n, 'run_tests')
    }
  }

  private get lead() {
    return this.project.members.find((m) => m.roles.includes('lead'))?.login
  }

  /* ----- seed ----- */

  private seed(): DB {
    const now = Date.now()
    this.db = {
      issues: [],
      runs: {},
      previews: {},
      projectRuns: this.seedRuns.map((p, k) => ({ ...p, updatedAt: iso(now - (k ? 20 : 300) * HOUR) })),
      nextNumber: this.seeds.length ? Math.max(...this.seeds.map((s) => s.number)) + 1 : 1,
    }
    this.seeding = true
    for (const s of this.seeds) this.seedIssue(s, now)
    this.seeding = false
    this.save()
    return this.db
  }

  private seedIssue(s: SeedIssue, now: number) {
    const created = now - s.createdDaysAgo * 24 * HOUR
    const changed = now - s.statusHoursAgo * HOUR
    const issue: Issue = {
      number: s.number,
      title: s.title,
      type: s.type,
      status: 'Todo',
      labels: [],
      assignee: s.assignee,
      reviewer: s.reviewer,
      tester: s.tester,
      points: s.points,
      milestone: s.milestone,
      parent: s.parent,
      createdAt: iso(created),
      statusChangedAt: iso(created),
      reviewRound: 0,
      bugRound: 0,
      needsLead: false,
      testerAssigned: false,
      description: s.description,
    }
    this.db.issues.push(issue)
    this.db.runs[s.number] = freshRun(s.number)
    this.syncLabels(issue)
    const order = ['todo', 'dev_running', 'g2', 'g3', 'ready', 'qa_running', 'g4', 'evidence', 'done']
    const steps = s.phase === 'solution' ? 1 : order.indexOf(s.phase === 'bug_wait' ? 'g4' : s.phase)
    // Seed ép leo thang để có sẵn việc chờ người: H4 (solution), H6 (g3), H8 (bug_wait: tester xác nhận bug)
    const force = { solution: 'g_solution_review', g3: 'g3_peer_review', bug_wait: 'g4_test_signoff' }[s.phase as string]
    if (force) this.db.forced = { ...this.db.forced, [s.number]: [force] }
    const tick = Math.max(changed - created, HOUR) / (steps + 2)
    this.vclock = created
    const adv = () => (this.vclock! += tick)
    const n = s.number

    this.chain(n, 'design_tests', false)
    if (steps >= 1) {
      adv()
      // dev_running dừng giữa lúc Dev Agent code, g2 dừng giữa lúc hội đồng code review đang debate
      const stopAt = s.phase === 'dev_running' ? 'implement' : s.phase === 'g2' ? 'debate_code' : undefined
      if (stopAt) this.vclock = changed - 8 * 60_000
      if (s.phase === 'solution') this.vclock = changed
      this.trigger(n, 'dev_run', false, stopAt)
      if (s.phase !== 'solution') { adv(); this.passIfWaiting(n, 'g_solution_review', this.lead ?? s.assignee, stopAt) }
    }
    for (let k = 0; k < (s.reviewRound ?? 0) && steps >= 3; k++) {
      adv(); this.gate(n, 'g3_peer_review', 'reject', s.reviewer, 'Thiếu test cho trường hợp thu nhập = 0')
    }
    if (steps >= 4) { adv(); this.passIfWaiting(n, 'g3_peer_review', s.reviewer) }
    if (steps >= 5) {
      adv()
      if (s.phase === 'qa_running') {
        this.vclock = changed
        this.trigger(n, 'tester_run', false, 'run_tests')
      } else this.trigger(n, 'tester_run', false)
    }
    if (s.phase === 'done' || s.phase === 'evidence') {
      this.vclock = changed
      this.passIfWaiting(n, 'g4_test_signoff', s.tester)
      // evidence: dừng ở H11 chờ Lead duyệt (trang Duyệt evidence có sẵn việc)
      if (s.phase === 'done') this.passIfWaiting(n, 'g_evidence', this.lead ?? s.reviewer)
    }
    if (s.phase === 'bug_wait') {
      this.vclock = changed
      const bug = this.seeds.find((b) => b.parent === n && b.phase !== 'done')
      this.markBugWait(issue, bug?.number ?? 0, 'Không nhận dấu chấm phân cách nghìn')
    }
    issue.statusChangedAt = iso(changed)
    if (issue.status === 'Done') issue.doneAt = iso(changed)
    this.syncLabels(issue)
    this.vclock = undefined
  }

  /** Mở lại trang: chỉ một task chạy tiếp ngay, task khác xếp hàng ở đúng node đang dở. */
  private resumeLive() {
    const running = Object.values(this.db.runs).filter((r) => r.status === 'running' && r.currentNode).sort((a, b) => a.issueNumber - b.issueNumber)
    for (const run of running) {
      if (this.live.size < MAX_LIVE) this.runLive(run.issueNumber, run.currentNode!, true)
      else this.queue(run.issueNumber, run.currentNode!)
    }
  }

  private queue(n: number, nodeId: string) {
    const run = this.db.runs[n]
    run.status = 'waiting'
    run.waitingFor = undefined
    run.waitingNote = `Xếp hàng: agent chạy tiếp ${nodeLabel(nodeId)} khi tới lượt`
    run.nodeStates[nodeId] = 'pending'
    this.db.queued = { ...this.db.queued, [n]: nodeId }
  }


  /* ----- lưu & phát sự kiện ----- */

  private now() {
    return this.vclock ?? Date.now()
  }

  private save() {
    store.set(this.key, JSON.stringify(this.db))
  }

  private issue(n: number) {
    const i = this.db.issues.find((x) => x.number === n)
    if (!i) throw new Error(`Không có issue #${n}`)
    return i
  }

  private emit(n: number) {
    if (this.vclock !== undefined) return
    const run = this.db.runs[n]
    const issue = this.issue(n)
    this.syncLabels(issue)
    this.save()
    this.runListeners.get(n)?.forEach((cb) => cb({ type: 'snapshot', run: structuredClone(run), issue: { ...issue } }))
    this.issueListeners.forEach((cb) => cb())
  }

  private log(n: number, nodeId: string, text: string) {
    const line: LogLine = { ts: iso(this.now()), nodeId, text }
    const run = this.db.runs[n]
    run.logs.push(line)
    if (run.logs.length > 400) run.logs.splice(0, run.logs.length - 400)
    if (this.vclock === undefined) this.runListeners.get(n)?.forEach((cb) => cb({ type: 'log', line }))
  }

  private setStatus(i: Issue, s: Status) {
    if (i.status === s) return
    i.status = s
    i.statusChangedAt = iso(this.now())
    if (s === 'Done') i.doneAt = i.statusChangedAt
    else delete i.doneAt
  }

  private syncLabels(i: Issue) {
    const run = this.db.runs[i.number]
    i.needsConfirm = !!run && run.status === 'waiting' && !!run.confirm
    i.labels = [`status: ${i.status}`, `type: ${i.type}`, ...(i.needsConfirm ? ['need: confirm'] : []), ...(i.needsLead ? ['blocked'] : [])]
  }

  private wait(n: number, nodeId: string, who: string | undefined, note: string) {
    const run = this.db.runs[n]
    run.status = 'waiting'
    run.currentNode = nodeId
    run.waitingFor = who
    run.waitingNote = note
    if (node(nodeId)?.kind === 'gate') run.nodeStates[nodeId] = 'waiting'
    // Dừng chờ người chốt (không phải nút bấm Run): gắn need: confirm và câu hỏi của agent
    if (node(nodeId)?.gateMode !== 'trigger') {
      run.confirm = confirmFor(nodeId, this.issue(n), note, this.project.webBase)
      if (who) this.log(n, nodeId, `Mention @${who} trên GitHub issue #${n}: cần bạn chốt (need: confirm)`)
    }
    else delete run.confirm
  }

  private gateStep(n: number, nodeId: string, actor: string, summary: string) {
    const run = this.db.runs[n]
    run.steps.push({ id: `${nodeId}-${run.steps.length}`, nodeId, label: nodeLabel(nodeId), startedAt: iso(this.now()), endedAt: iso(this.now()), status: 'done', summary: actor === 'Tự qua' ? `Tự qua: ${summary}` : `${actor}: ${summary}` })
    run.nodeStates[nodeId] = 'done'
  }

  /** Seed: người chốt cổng nếu cổng đang chờ (hội đồng leo thang); cổng đã tự qua thì bỏ qua. */
  private passIfWaiting(n: number, nodeId: string, actor: string, stopAt?: string) {
    const run = this.db.runs[n]
    if (run.status === 'waiting' && run.currentNode === nodeId) this.gate(n, nodeId, 'approve', actor, undefined, stopAt)
  }

  /** Luật leo thang của mock (thay cho AutonomyPolicy): seed ép, hoặc task ≥ 5 point ở H4 khi người chưa chốt lần nào. */
  private escalates(i: Issue, gate: string) {
    if (this.db.forced?.[i.number]?.includes(gate)) return true
    const decided = this.db.runs[i.number].steps.some((s) => s.nodeId === gate && !s.summary?.startsWith('Tự qua'))
    return gate === 'g_solution_review' && i.points >= 5 && !decided
  }

  /** Sau hội đồng debate: đồng thuận thì cổng escalation tự qua, không thì chờ người chốt. */
  private afterDebate(i: Issue, gate: string): string | undefined {
    const e = ESCALATION[gate]
    if (this.escalates(i, gate)) {
      const who = e.who === 'lead' ? this.lead : e.who === 'reviewer' ? i.reviewer : i.tester
      this.wait(i.number, gate, who, e.note)
      return
    }
    this.gateStep(i.number, gate, 'Tự qua', 'hội đồng đồng thuận, không cần người chốt')
    return e.next
  }

  /* ----- chạy node ----- */

  private beginNode(n: number, nodeId: string) {
    const run = this.db.runs[n]
    const i = this.issue(n)
    run.status = 'running'
    run.currentNode = nodeId
    run.waitingFor = undefined
    run.waitingNote = undefined
    delete run.confirm
    run.nodeStates[nodeId] = 'running'
    const st = node(nodeId)?.status
    if (st) this.setStatus(i, st)
    this.syncLabels(i)
    const agent = node(nodeId)?.agent
    run.steps.push({
      id: `${nodeId}-${run.steps.length}`,
      nodeId,
      label: nodeLabel(nodeId),
      agent,
      model: agent ? AGENT_MODELS[agent] : undefined,
      startedAt: iso(this.now()),
      expectedMs: (SCRIPTS[nodeId]?.durationMs ?? 2000) * SLOW,
      status: 'running',
      subagents: SCRIPTS[nodeId]?.subagents?.map(([name], k) => ({ id: `${nodeId}-${k}`, name, status: 'running' as const })),
    })
    this.log(n, nodeId, `▶ ${nodeLabel(nodeId)} bắt đầu`)
    const subs = SCRIPTS[nodeId]?.subagents
    if (subs) this.log(n, nodeId, `Tách ${subs.length} sub-agent chạy song song: ${subs.map((x) => x[0]).join(', ')}`)
  }

  /** Kết thúc node, trả về node tự động kế tiếp (nếu có). */
  private finishNode(n: number, nodeId: string): string | undefined {
    const run = this.db.runs[n]
    const i = this.issue(n)
    const sc = SCRIPTS[nodeId]
    const step = [...run.steps].reverse().find((s) => s.nodeId === nodeId && s.status === 'running')
    if (step) {
      step.status = 'done'
      step.endedAt = iso(this.now())
      step.summary = sc?.summary(i, run)
      step.tokens = sc?.tokens ? Math.round(sc.tokens * (0.85 + Math.random() * 0.3)) : undefined
      step.subagents = step.subagents?.map((x, k) => ({ ...x, status: 'done', summary: sc?.subagents?.[k]?.[1] }))
    }
    for (const a of sc?.artifacts?.(i, run, this.project) ?? []) run.artifacts.push({ ...a, createdAt: iso(this.now()) })
    run.nodeStates[nodeId] = 'done'
    if (DEBATE_GATE[nodeId]) {
      const minutes = debateFor(nodeId, i, this.escalates(i, DEBATE_GATE[nodeId]))
      run.debates = [...(run.debates ?? []).filter((d) => d.nodeId !== nodeId), minutes]
    }
    this.log(n, nodeId, `✔ ${nodeLabel(nodeId)}: ${step?.summary ?? 'xong'}`)
    const next = this.afterNode(i, nodeId)
    this.syncLabels(i)
    return next
  }

  /** Cạnh đi ra sau một node tự động (theo workflows/task.yaml). */
  private afterNode(i: Issue, nodeId: string): string | undefined {
    const n = i.number
    const run = this.db.runs[n]
    switch (nodeId) {
      case 'design_tests':
        if (run.currentNode === 'design_tests') {
          run.status = 'idle'
          run.currentNode = undefined
        }
        if (i.status !== 'Todo' && i.bugRound > 0) {
          this.gateStep(n, 'dev_run', 'Tự qua', 'bug đã có issue và MR mới: chạy lại từ đầu')
          return 'propose_solution'
        }
        if (i.status === 'Todo')
          this.wait(n, 'dev_run', this.project.manualTaskStart ? i.assignee : undefined, this.project.manualTaskStart ? 'Chờ dev bấm Bắt đầu task (H3)' : 'Xếp hàng, task sẽ tự chạy khi tới lượt')
        return
      case 'propose_solution':
        return 'debate_solution'
      case 'debate_solution':
        return this.afterDebate(i, 'g_solution_review')
      case 'design_regression':
        return 'write_tests'
      case 'write_tests':
        return 'implement'
      case 'implement':
        return 'self_review'
      case 'self_review':
        return 'review_security'
      case 'review_security':
        return 'review_tests'
      case 'review_tests':
        return 'review_ai'
      case 'review_ai':
        return 'open_pr'
      case 'open_pr':
        return 'debate_code'
      case 'debate_code':
        return this.afterDebate(i, 'g3_peer_review')
      case 'merge':
        i.testerAssigned = true
        if (this.autoTest && this.vclock === undefined) {
          this.gateStep(n, 'tester_run', 'Tự qua', 'QA Runner tự chạy sau merge (manual_test_start = false)')
          this.setStatus(i, 'Testing')
          return 'run_tests'
        }
        this.wait(n, 'tester_run', this.project.manualTestStart ? i.tester : undefined, this.project.manualTestStart ? 'Chờ tester bấm Bắt đầu test (H7)' : 'Xếp hàng, QA Runner sẽ tự chạy khi tới lượt')
        return
      case 'run_tests':
        return 'verify_fixes'
      case 'verify_fixes':
        return 'debate_test'
      case 'debate_test': {
        // Lead vừa yêu cầu sửa ở H11: test lại, hội đồng đọc góp ý của Lead; là bug thật thì log bug và quay về Dev
        const review = this.leadReview[n]
        if (review !== undefined) {
          delete this.leadReview[n]
          const reason = review.replace(/^\s*kết quả\s*:.*$/im, '').replace(/^\s*nội dung\s*:\s*/im, '').trim() || 'Lead phát hiện sai khi review evidence'
          this.log(n, 'debate_test', `Hội đồng đọc góp ý của Lead ở H11 và test lại: đồng thuận đây là bug thật`)
          this.gateStep(n, 'g4_test_signoff', 'Tự qua', 'hội đồng đồng thuận là bug thật, log bug')
          const bug = this.createBug(i, reason.split('\n')[0].slice(0, 80))
          this.markBugWait(i, bug.number, reason.split('\n')[0].slice(0, 80))
          return
        }
        return this.afterDebate(i, 'g4_test_signoff')
      }
      case 'export_report':
        return 'build_evidence'
      case 'build_evidence':
        // Đầu ra cuối là người: evidence đã đẩy lên git, Lead review rồi approve mới Done
        this.wait(n, 'g_evidence', this.lead, 'Evidence đã đẩy lên git: chờ Lead review và approve để Done')
        return
      case 'close':
        run.nodeStates['done'] = 'done'
        run.status = 'done'
        run.currentNode = 'done'
        run.waitingFor = undefined
        run.waitingNote = undefined
        if (i.parent) this.onBugDone(i.parent)
        return
    }
  }

  /** Chạy node và các node tự động phía sau. live=false: chạy tức thì (seed). stopAt: dừng ở trạng thái đang chạy node đó. */
  private chain(n: number, start: string, live: boolean, stopAt?: string) {
    if (live && this.vclock === undefined) return this.runLive(n, start)
    let cur: string | undefined = start
    while (cur) {
      if (cur === 'open_pr') this.ensurePr(this.issue(n))
      if (cur === stopAt) {
        this.beginNode(n, cur)
        return
      }
      this.beginNode(n, cur)
      for (const l of SCRIPTS[cur]?.logs(this.issue(n), this.db.runs[n], this.project) ?? []) this.log(n, cur, l)
      if (this.vclock !== undefined) this.vclock += (SCRIPTS[cur]?.durationMs ?? 2000) * 20
      cur = this.finishNode(n, cur)
    }
  }

  private runLive(n: number, nodeId: string, resumed = false) {
    this.live.add(n)
    if (nodeId === 'open_pr') this.ensurePr(this.issue(n))
    if (!resumed) this.beginNode(n, nodeId)
    else {
      this.log(n, nodeId, '↻ Tiếp tục từ checkpoint sau khi khởi động lại')
      const st = [...this.db.runs[n].steps].reverse().find((x) => x.nodeId === nodeId && x.status === 'running')
      if (st) { st.startedAt = iso(Date.now()); st.expectedMs = (SCRIPTS[nodeId]?.durationMs ?? 2000) * SLOW }
    }
    this.emit(n)
    const sc = SCRIPTS[nodeId]
    const lines = sc?.logs(this.issue(n), this.db.runs[n], this.project) ?? []
    const ms = (sc?.durationMs ?? 2000) * SLOW
    const gap = ms / (lines.length + 1)
    lines.forEach((text, k) => {
      const t = setTimeout(() => {
        this.timers.delete(t)
        this.log(n, nodeId, text)
        this.save()
      }, gap * (k + 1))
      this.timers.add(t)
    })
    const t = setTimeout(() => {
      this.timers.delete(t)
      const next = this.finishNode(n, nodeId)
      if (next) return this.runLive(n, next)
      this.emit(n)
      this.live.delete(n)
      this.kickNext()
    }, ms)
    this.timers.add(t)
  }

  private ensurePr(i: Issue) {
    i.branch = i.branch ?? branchOf(i)
    if (!i.prNumber) i.prNumber = 200 + (i.number % 100)
  }

  /** Cổng trigger: người bấm Run. */
  private trigger(n: number, nodeId: 'dev_run' | 'tester_run', live: boolean, stopAt?: string) {
    const i = this.issue(n)
    const run = this.db.runs[n]
    if (run.status === 'running') throw new Error('Workflow đang chạy')
    if (run.currentNode !== nodeId || run.status !== 'waiting')
      throw new Error(`Chưa tới bước bấm Run (đang ở: ${nodeLabel(run.currentNode ?? '')})`)
    const openBugs = this.db.issues.filter((b) => b.parent === n && b.status !== 'Done')
    if (nodeId === 'dev_run' && openBugs.length) throw new Error(`Đang chờ bug ${openBugs.map((b) => '#' + b.number).join(', ')} Done`)
    for (const id of nodeId === 'dev_run' ? DEV_CHAIN : TEST_CHAIN) run.nodeStates[id] = 'pending'
    const manual = nodeId === 'dev_run' ? this.project.manualTaskStart : this.project.manualTestStart
    const actor = manual ? (nodeId === 'dev_run' ? i.assignee : i.tester) ?? '?' : 'Tự qua'
    const note = manual
      ? (nodeId === 'dev_run' ? 'Bắt đầu task' : 'Bắt đầu test')
      : nodeId === 'dev_run' ? 'task tự chạy (manual_task_start = false)' : 'QA Runner tự chạy sau merge (manual_test_start = false)'
    this.gateStep(n, nodeId, actor, note)
    this.setStatus(i, nodeId === 'dev_run' ? 'In progress' : 'Testing')
    this.chain(n, nodeId === 'dev_run' ? 'propose_solution' : 'run_tests', live, stopAt)
  }

  private markBugWait(i: Issue, bugNumber: number, reason: string) {
    const run = this.db.runs[i.number]
    i.bugRound += 1
    run.nodeStates['g4_test_signoff'] = 'done'
    run.nodeStates['log_bugs'] = 'done'
    run.nodeStates['design_tests'] = 'pending' // bug quay về Bắt đầu
    run.artifacts.push({ kind: 'bug', title: `Bug #${bugNumber}: ${reason}`, url: web(this.project, `issues/${bugNumber}`), createdAt: iso(this.now()) })
    this.log(i.number, 'log_bugs', `Tạo Bug issue #${bugNumber}, giao ${i.assignee}`)
    this.setStatus(i, 'In progress')
    if (i.bugRound > this.project.loopLimit) {
      i.needsLead = true
      this.wait(i.number, 'escalate', this.lead, `Bug lặp quá ${this.project.loopLimit} lần, chờ Lead quyết định`)
    } else this.wait(i.number, 'dev_run', this.project.manualTaskStart ? i.assignee : undefined, `Chờ bug #${bugNumber} Done rồi test lại`)
    this.syncLabels(i)
  }

  private gate(n: number, nodeId: string, decision: GateDecision, actor: string, comment?: string, stopAt?: string) {
    const i = this.issue(n)
    const run = this.db.runs[n]
    if (run.currentNode !== nodeId || run.status !== 'waiting') throw new Error('Cổng này không còn chờ duyệt')
    const live = this.vclock === undefined

    if (decision === 'approve' && this.db.forced?.[n]) this.db.forced[n] = this.db.forced[n].filter((g) => g !== nodeId)
    if (nodeId === 'g_solution_review') {
      this.gateStep(n, nodeId, actor, decision === 'approve' ? 'Chốt hướng xử lý' : `Yêu cầu đổi hướng: ${comment ?? ''}`)
      if (decision !== 'approve') this.log(n, '_feedback', comment || 'Đổi hướng xử lý')
      this.chain(n, decision === 'approve' ? 'design_regression' : 'propose_solution', live, stopAt)
    } else if (nodeId === 'g3_peer_review') {
      if (decision === 'approve') {
        this.gateStep(n, nodeId, actor, 'Chốt merge MR')
        this.chain(n, 'merge', live)
      } else {
        this.gateStep(n, nodeId, actor, `Request changes: ${comment ?? ''}`)
        i.reviewRound += 1
        this.log(n, '_feedback', comment || 'Reviewer yêu cầu sửa')
        this.setStatus(i, 'In progress')
        if (i.reviewRound > this.project.loopLimit) {
          i.needsLead = true
          this.wait(n, 'escalate', this.lead, `Review lặp quá ${this.project.loopLimit} lần, chờ Lead quyết định`)
        } else {
          for (const id of FIX_CHAIN) run.nodeStates[id] = 'pending'
          this.chain(n, 'implement', live)
        }
        this.syncLabels(i)
      }
    } else if (nodeId === 'escalate') {
      if (decision === 'approve') {
        this.gateStep(n, nodeId, actor, `Cho chạy tiếp${comment ? ': ' + comment : ''}`)
        i.needsLead = false
        for (const id of DEV_CHAIN) if (id !== 'dev_run') run.nodeStates[id] = 'pending'
        this.chain(n, 'propose_solution', live)
      } else {
        // Không có node Blocked: Lead đổi hướng thì chạy lại từ Checkpoint theo ghi chú
        this.gateStep(n, nodeId, actor, `Đổi hướng: ${comment ?? ''}`)
        i.needsLead = false
        for (const id of DEV_CHAIN) if (id !== 'dev_run') run.nodeStates[id] = 'pending'
        this.chain(n, 'propose_solution', live)
      }
      this.syncLabels(i)
    } else if (nodeId === 'g_evidence') {
      if (decision === 'approve') {
        this.gateStep(n, nodeId, actor, 'Đã review evidence, approve Done')
        this.chain(n, 'close', live)
      } else {
        this.gateStep(n, nodeId, actor, `Change request: ${comment ?? ''}`)
        this.leadReview[n] = comment ?? ''
        for (const id of TEST_CHAIN.slice(1)) run.nodeStates[id] = 'pending'
        this.chain(n, 'run_tests', live)
      }
    } else if (nodeId === 'g4_test_signoff') {
      if (decision === 'approve') {
        this.gateStep(n, nodeId, actor, 'Chốt pass hết test case')
        this.chain(n, 'export_report', live)
      } else {
        this.gateStep(n, nodeId, actor, `Xác nhận bug: ${comment ?? ''}`)
        const bug = this.createBug(i, comment || 'Kết quả không đúng mong đợi')
        this.markBugWait(i, bug.number, comment || 'Kết quả không đúng mong đợi')
      }
    }
    if (live) this.emit(n)
  }

  private createBug(parent: Issue, reason: string): Issue {
    const n = this.db.nextNumber++
    const bug: Issue = {
      number: n,
      title: `Bug: ${reason}`,
      type: 'bug',
      status: 'Todo',
      labels: [],
      assignee: parent.assignee,
      reviewer: parent.reviewer,
      tester: parent.tester,
      points: 1,
      milestone: parent.milestone,
      parent: parent.number,
      createdAt: iso(this.now()),
      statusChangedAt: iso(this.now()),
      reviewRound: 0,
      bugRound: 0,
      needsLead: false,
      testerAssigned: false,
      description: `Phát hiện khi test #${parent.number}. ${reason}`,
    }
    this.db.issues.push(bug)
    this.db.runs[n] = freshRun(n)
    this.syncLabels(bug)
    const saved = this.vclock
    this.vclock = saved ?? Date.now()
    this.chain(n, 'design_tests', false)
    this.vclock = saved
    if (this.vclock === undefined) {
      this.kick(n)
      this.emit(n)
    }
    return bug
  }

  /** Bug con Done: nếu không còn bug mở, issue gốc về Need test để tester chạy lại toàn bộ. */
  private onBugDone(parentNumber: number) {
    const p = this.db.issues.find((x) => x.number === parentNumber)
    if (!p || p.status === 'Done') return
    if (this.db.issues.some((b) => b.parent === parentNumber && b.status !== 'Done')) return
    const run = this.db.runs[parentNumber]
    for (const id of TEST_CHAIN) run.nodeStates[id] = 'pending'
    this.setStatus(p, 'Need test')
    this.log(parentNumber, 'log_bugs', 'Mọi bug con đã Done, chuyển Need test để test lại')
    this.wait(parentNumber, 'tester_run', this.autoTest ? undefined : p.tester, 'Bug đã sửa xong, chạy lại toàn bộ test case')
    this.syncLabels(p)
    this.kick(parentNumber)
    this.emit(parentNumber)
  }

  /* ---------- WorkspaceApi ---------- */

  async getProject() {
    return this.project
  }
  async listIssues() {
    return this.db.issues.map((i) => ({ ...i }))
  }
  async getIssue(n: number) {
    const i = this.db.issues.find((x) => x.number === n)
    return i && { ...i }
  }
  async getWorkflow() {
    return TASK_WORKFLOW
  }
  async getRun(n: number) {
    return structuredClone(this.db.runs[n] ?? freshRun(n))
  }
  async listActiveRuns() {
    return Object.values(this.db.runs)
      .filter((r) => r.status === 'running' || r.status === 'waiting')
      .map((r) => structuredClone(r))
  }
  async listProjectRuns() {
    return this.db.projectRuns.map((p) => ({ ...p }))
  }
  /** PM tải tài liệu: mô phỏng flow dự án v2 (đọc tài liệu → debate yêu cầu → Tech Lead → debate kế hoạch → tạo issue). */
  async startProject(files: File[], actor: string) {
    if (!this.project.members.find((m) => m.login === actor)?.roles.includes('pm')) throw new Error('Chỉ PM được chạy flow dự án')
    const id = `pr-${Date.now()}`
    this.db.projectRuns.unshift({ id, document: files.map((f) => f.name).join(', ') || 'tai_lieu.docx', stage: 'ingest', debateRound: 0, running: true, updatedAt: iso(Date.now()) })
    this.save()
    this.issueListeners.forEach((cb) => cb())
    this.advanceProject(id)
    return { runId: id }
  }

  /** Mỗi giai đoạn của flow dự án chạy vài giây rồi tự sang giai đoạn sau; hội đồng đồng thuận nên không dừng ở G1, G1b. */
  private advanceProject(id: string) {
    const p = this.db.projectRuns.find((x) => x.id === id)
    if (!p || !p.running) return
    const next: Record<string, () => void> = {
      ingest: () => { p.stage = 'debate'; p.debateRound = 1 },
      debate: () => { if (p.debateRound < 2) p.debateRound += 1; else p.stage = 'tech_lead' },
      tech_lead: () => { p.stage = 'plan_debate' },
      plan_debate: () => { p.stage = 'issues_created'; p.running = false; this.createProjectIssues(p.document) },
    }
    const t = setTimeout(() => {
      this.timers.delete(t)
      next[p.stage]?.()
      p.updatedAt = iso(Date.now())
      this.save()
      this.issueListeners.forEach((cb) => cb())
      this.advanceProject(id)
    }, 5000)
    this.timers.add(t)
  }

  /** Tech Lead chia 3 task từ tài liệu, Assigner giao dev; task tự chạy ngay. Task 5 point (rủi ro cao) sẽ dừng ở H4 hỏi Lead. */
  private createProjectIssues(document: string) {
    const base = document.split(',')[0].replace(/\.[a-z]+$/i, '')
    const devs = this.project.members.filter((m) => m.roles.includes('dev')).map((m) => m.login)
    const testers = this.project.members.filter((m) => m.roles.includes('tester')).map((m) => m.login)
    const plan: [string, number, string][] = [
      ['Model dữ liệu và migration', 2, 'Bảng chính, khoá ngoại, migration lên và xuống.'],
      ['API và xử lý nghiệp vụ', 3, 'Endpoint theo đặc tả, validate đầu vào, mã lỗi.'],
      ['Màn hình và báo cáo', 5, 'Form nhập, danh sách, xuất báo cáo; đụng module báo cáo dùng chung.'],
    ]
    const milestone = 'Sprint mới'
    plan.forEach(([title, points, description], k) => {
      const n = this.db.nextNumber++
      const assignee = devs.at(k % devs.length)
      const reviewer = devs.at((k + 1) % devs.length)
      const now = iso(Date.now())
      const issue: Issue = {
        number: n, title: `${title} (${base})`, type: 'task', status: 'Todo', labels: [], assignee, reviewer,
        tester: testers.at(k % Math.max(testers.length, 1)), points, milestone, createdAt: now, statusChangedAt: now,
        reviewRound: 0, bugRound: 0, needsLead: false, testerAssigned: false, description,
      }
      this.db.issues.push(issue)
      this.db.runs[n] = freshRun(n)
      this.vclock = Date.now()
      this.chain(n, 'design_tests', false)
      this.vclock = undefined
      this.syncLabels(issue)
      this.kick(n)
      this.emit(n)
    })
  }

  /** PM chốt G1, Lead chốt G1b khi hội đồng leo thang: chốt thì chạy tiếp, yêu cầu sửa thì hội đồng debate thêm một vòng. */
  async decideProjectGate(runId: string, gate: string, decision: 'approve' | 'change_request' | 'reject', actor: string) {
    const p = this.db.projectRuns.find((x) => x.id === runId)
    if (!p || p.gate !== gate) throw new Error('Cổng này không còn chờ')
    const roles = this.project.members.find((m) => m.login === actor)?.roles ?? []
    if (p.waitingRole && !roles.includes(p.waitingRole)) throw new Error(`Cần role ${p.waitingRole}`)
    const g1 = gate === 'g1_requirements'
    if (decision === 'approve') p.stage = g1 ? 'tech_lead' : 'plan_debate'
    else if (decision === 'change_request') { p.stage = g1 ? 'debate' : 'tech_lead'; if (g1) p.debateRound += 1 }
    else { p.stage = 'issues_created'; p.running = false }
    if (decision !== 'reject') p.running = true
    for (const k of ['gate', 'waitingRole', 'waitingFor', 'options', 'draft', 'escalation'] as const) delete p[k]
    p.updatedAt = iso(Date.now())
    this.save()
    this.issueListeners.forEach((cb) => cb())
    this.advanceProject(runId)
  }

  async startRun(n: number, actor: string) {
    const run = this.db.runs[n]
    if (run.status === 'waiting' && run.waitingFor && run.waitingFor !== actor) throw new Error(`Chỉ ${run.waitingFor} được bấm Run ở bước này`)
    const nodeId = run.currentNode === 'tester_run' ? 'tester_run' : 'dev_run'
    this.trigger(n, nodeId, true)
  }
  async setReviewer(n: number, reviewer: string, actor: string) {
    const i = this.issue(n)
    if (actor !== i.assignee) throw new Error('Chỉ dev được giao mới đổi reviewer')
    if (reviewer === i.assignee) throw new Error('Reviewer phải khác người code')
    if (this.db.runs[n].nodeStates['g3_peer_review'] === 'done') throw new Error('MR đã được review xong')
    const old = i.reviewer
    i.reviewer = reviewer
    const run = this.db.runs[n]
    if (run.currentNode === 'g3_peer_review' && run.status === 'waiting') {
      run.waitingFor = reviewer
      this.log(n, 'open_pr', `Đổi reviewer ${old} → ${reviewer}, request review lại trên MR`)
    } else this.log(n, 'open_pr', `Dev đổi reviewer dự kiến ${old} → ${reviewer}`)
    this.emit(n)
  }
  async decideGate(n: number, nodeId: string, decision: GateDecision, actor: string, comment?: string) {
    const run = this.db.runs[n]
    if (run.waitingFor && run.waitingFor !== actor) throw new Error(`Chỉ ${run.waitingFor} được duyệt cổng này`)
    this.gate(n, nodeId, decision, actor, comment)
  }
  subscribeRun(n: number, cb: (e: RunEvent) => void) {
    if (!this.runListeners.has(n)) this.runListeners.set(n, new Set())
    this.runListeners.get(n)!.add(cb)
    const i = this.db.issues.find((x) => x.number === n)
    if (i) cb({ type: 'snapshot', run: structuredClone(this.db.runs[n]), issue: { ...i } })
    return () => this.runListeners.get(n)?.delete(cb)
  }
  subscribeIssues(cb: () => void) {
    this.issueListeners.add(cb)
    return () => this.issueListeners.delete(cb)
  }

  /* ----- chạy thử project (preview) ----- */

  private emitPreview(n: number) {
    this.save()
    const p = this.db.previews[n]
    if (p) this.previewListeners.get(n)?.forEach((cb) => cb({ ...p, logs: [...p.logs] }))
  }

  async startPreview(n: number) {
    const i = this.issue(n)
    const merged = ['Need test', 'Testing', 'Done'].includes(i.status)
    const branch = merged ? this.project.defaultBranch : (i.branch ?? branchOf(i))
    const pv = this.project.preview
    const port = pv.port + (n % 100)
    const p: PreviewSession = { issueNumber: n, branch, status: 'starting', logs: [], startedAt: iso(Date.now()) }
    this.db.previews[n] = p
    const cmd = pv.command.replace(String(pv.port), String(port))
    const lines = [
      `$ git fetch origin ${branch}   # SSH key của workspace`,
      `$ git worktree add .preview/${n} origin/${branch}`,
      `$ cd .preview/${n}`,
      ...(pv.install ? [`$ ${pv.install}`, 'Đã cài dependency'] : []),
      `$ ${cmd}`,
      'Server đang khởi động...',
      `Ready on http://127.0.0.1:${port}`,
    ]
    lines.forEach((l, k) => {
      const t = setTimeout(() => {
        this.timers.delete(t)
        const cur = this.db.previews[n]
        if (!cur || cur.status === 'stopped') return
        cur.logs.push(l)
        if (k === lines.length - 1) {
          cur.status = 'running'
          cur.url = `http://127.0.0.1:${port}`
        }
        this.emitPreview(n)
      }, 500 * (k + 1))
      this.timers.add(t)
    })
    this.emitPreview(n)
    return { ...p }
  }
  async stopPreview(n: number) {
    const p = this.db.previews[n]
    if (!p) return
    p.status = 'stopped'
    p.logs.push(`$ git worktree remove .preview/${n}`, 'Đã dừng server')
    p.url = undefined
    this.emitPreview(n)
  }
  async getPreview(n: number) {
    const p = this.db.previews[n]
    return p && { ...p, logs: [...p.logs] }
  }
  subscribePreview(n: number, cb: (p: PreviewSession) => void) {
    if (!this.previewListeners.has(n)) this.previewListeners.set(n, new Set())
    this.previewListeners.get(n)!.add(cb)
    return () => this.previewListeners.get(n)?.delete(cb)
  }

  stats() {
    const open = this.db.issues.filter((i) => i.status !== 'Done')
    const runs = Object.values(this.db.runs)
    return {
      total: this.db.issues.length,
      open: open.length,
      waiting: runs.filter((r) => r.status === 'waiting').length,
      running: runs.filter((r) => r.status === 'running').length,
    }
  }

  dispose() {
    this.timers.forEach((t) => clearTimeout(t))
    this.timers.clear()
  }

  reset() {
    this.dispose()
    store.del(this.key)
    this.db = this.seed()
    this.resumeLive()
    this.issueListeners.forEach((cb) => cb())
    for (const n of this.runListeners.keys()) if (this.db.runs[n]) this.emit(n)
  }
}

/* ---------- Kết nối git + danh sách repo + workspace ---------- */

const REG_KEY = `ads-registry-${VERSION}`

interface StoredWorkspace {
  ws: Workspace
  project: ProjectConfig
  sample?: 'tax' | 'hr'
}

interface RegistryState {
  connection?: GitConnection
  repos: RepoEntry[]
  workspaces: StoredWorkspace[]
}

const fakeKey = (seed: string): GeneratedKey => {
  let h = 0
  for (const c of seed) h = (h * 31 + c.charCodeAt(0)) >>> 0
  const b64 = (n: number) => btoa(String(n).repeat(6)).replace(/=/g, '').slice(0, 43)
  return {
    keyId: `key_${h.toString(36)}`,
    type: 'ssh-ed25519',
    fingerprint: `SHA256:${b64(h)}`,
    publicKey: `ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAI${b64(h ^ 0x5f5f)} ai-delivery-squad`,
  }
}

/** Repo mẫu mà "API" của org demo-org trả về. */
const SAMPLE_REPOS: Omit<RepoEntry, 'sshUrl' | 'webUrl'>[] = [
  { fullName: 'demo-org/tax-calculator', description: 'Tính thuế TNCN', defaultBranch: 'main', private: true, sshAccess: true, canWrite: true, collaborators: TEAM.map((m) => m.login) },
  { fullName: 'demo-org/hr-portal', description: 'Cổng nhân sự', defaultBranch: 'develop', private: true, sshAccess: true, canWrite: true, collaborators: ['tom', 'an', 'chi', 'em'] },
  { fullName: 'demo-org/warehouse', description: 'Quản lý kho', defaultBranch: 'main', private: true, sshAccess: true, canWrite: true, collaborators: ['tom', 'an', 'binh', 'dung'] },
  { fullName: 'demo-org/mobile-app', description: 'App di động', defaultBranch: 'main', private: true, sshAccess: true, canWrite: false, collaborators: ['tom', 'chi', 'em'] },
  { fullName: 'demo-org/legacy-erp', description: 'ERP cũ', defaultBranch: 'master', private: true, sshAccess: false, canWrite: false, collaborators: ['tom', 'binh'] },
  { fullName: 'demo-org/website', description: 'Website công ty', defaultBranch: 'main', private: false, sshAccess: true, canWrite: true, collaborators: ['tom', 'giang'] },
]

function toRepo(r: Omit<RepoEntry, 'sshUrl' | 'webUrl'>, host = 'github.com'): RepoEntry {
  return { ...r, sshUrl: `git@${host}:${r.fullName}.git`, webUrl: `https://${host}/${r.fullName}` }
}

function makeWorkspace(project: ProjectConfig, key: SshKeyInfo, createdBy: string, at: string): Workspace {
  const parsed = parseRepoUrl(project.repoUrl)!
  return {
    id: project.id,
    name: project.name,
    repo: project.repo,
    repoUrl: project.repoUrl,
    host: parsed.host,
    webBase: project.webBase,
    defaultBranch: project.defaultBranch,
    sshKey: key,
    createdAt: at,
    createdBy,
    members: project.members,
  }
}

function sampleState(): RegistryState {
  const at = iso(Date.now() - 15 * 24 * HOUR)
  const k = fakeKey('demo-org')
  const sshKey: SshKeyInfo = { type: k.type, fingerprint: k.fingerprint, publicKey: k.publicKey, source: 'generated', addedAt: at }
  const repos = SAMPLE_REPOS.map((r) => toRepo(r))
  const ws: StoredWorkspace[] = [
    { sample: 'tax', project: PROJECT, ws: makeWorkspace(PROJECT, sshKey, 'tom', at) },
    { sample: 'hr', project: PROJECT_HR, ws: makeWorkspace(PROJECT_HR, sshKey, 'tom', iso(Date.now() - 7 * 24 * HOUR)) },
  ]
  for (const w of ws) {
    const r = repos.find((x) => x.fullName === w.project.repo)
    if (r) r.workspaceId = w.ws.id
  }
  return {
    connection: { provider: 'github', mode: 'app', account: 'demo-org', sshKey, connectedAt: at, connectedBy: 'tom', lastSyncAt: iso(Date.now() - 2 * HOUR) },
    repos,
    workspaces: ws,
  }
}

class MockRegistry implements WorkspaceRegistry {
  private st: RegistryState
  private engines = new Map<string, MockEngine>()
  private keys = new Map<string, GeneratedKey>()

  constructor() {
    const raw = store.get(REG_KEY)
    this.st = raw ? (JSON.parse(raw) as RegistryState) : sampleState()
    this.save()
  }

  private save() {
    store.set(REG_KEY, JSON.stringify(this.st))
  }

  private engine(id: string) {
    let e = this.engines.get(id)
    if (!e) {
      const s = this.st.workspaces.find((x) => x.ws.id === id)
      if (!s) throw new Error(`Không có workspace "${id}"`)
      const seeds = s.sample === 'tax' ? SEED_ISSUES : s.sample === 'hr' ? SEED_ISSUES_HR : []
      const runs = s.sample === 'tax' ? SEED_PROJECT_RUNS : []
      e = new MockEngine(s.project, seeds, runs)
      this.engines.set(id, e)
    }
    return e
  }

  private withStats(w: Workspace): Workspace {
    return { ...w, stats: this.engine(w.id).stats() }
  }

  async getConnection() {
    return this.st.connection && { ...this.st.connection }
  }
  async generateKey() {
    const k = fakeKey(String(Date.now()))
    this.keys.set(k.keyId, k)
    return k
  }
  async connect(input: ConnectInput) {
    await new Promise((r) => setTimeout(r, 800))
    if (!input.account.trim()) throw new Error('Cần tên org hoặc user')
    if (input.mode === 'token' && !(input.token ?? '').trim()) throw new Error('Cần access token để liệt kê repo')
    if (!input.keyId && !input.sshPrivateKey) throw new Error('Cần SSH key để agent clone và push')
    if (input.sshPrivateKey && !looksLikePrivateKey(input.sshPrivateKey)) throw new Error('Private key không đúng định dạng OpenSSH/PEM')
    const k = (input.keyId && this.keys.get(input.keyId)) || fakeKey(input.account)
    const now = iso(Date.now())
    const host = input.provider === 'gitlab' ? 'gitlab.com' : 'github.com'
    this.st.connection = {
      provider: input.provider,
      mode: input.mode,
      account: input.account.trim(),
      tokenHint: input.token ? input.token.trim().slice(-4) : undefined,
      sshKey: { type: k.type, fingerprint: k.fingerprint, publicKey: k.publicKey, source: input.keyId ? 'generated' : 'uploaded', addedAt: now },
      connectedAt: now,
      connectedBy: 'tom',
      lastSyncAt: now,
    }
    // Giữ workspace đã bật; repo lấy lại theo account (mock: đổi owner của repo mẫu)
    const enabled = new Map(this.st.repos.filter((r) => r.workspaceId).map((r) => [r.fullName, r.workspaceId]))
    this.st.repos = SAMPLE_REPOS.map((r) => {
      const fullName = `${input.account.trim()}/${r.fullName.split('/')[1]}`
      return { ...toRepo({ ...r, fullName }, host), workspaceId: enabled.get(fullName) }
    })
    this.save()
    return { ...this.st.connection }
  }
  async syncRepos() {
    await new Promise((r) => setTimeout(r, 600))
    if (this.st.connection) this.st.connection.lastSyncAt = iso(Date.now())
    this.save()
    return this.st.repos.map((r) => ({ ...r }))
  }
  async listRepos(login: string) {
    return this.st.repos.filter((r) => r.collaborators.includes(login)).map((r) => ({ ...r }))
  }
  async listWorkspaces(login: string) {
    return this.st.workspaces
      .filter((s) => this.st.repos.find((r) => r.workspaceId === s.ws.id)?.collaborators.includes(login) ?? s.ws.members.some((m) => m.login === login))
      .map((s) => this.withStats(s.ws))
  }
  async getWorkspace(id: string) {
    const s = this.st.workspaces.find((x) => x.ws.id === id)
    return s && this.withStats(s.ws)
  }
  private isPm(login: string) {
    return TEAM.find((m) => m.login === login)?.roles.includes('pm') ?? false
  }
  private checkMembers(members: Member[], collaborators?: string[]) {
    if (!members.some((m) => m.roles.includes('dev'))) throw new Error('Cần ít nhất một Dev')
    if (!members.some((m) => m.roles.includes('pm'))) throw new Error('Cần ít nhất một PM')
    const bad = collaborators && members.find((m) => !collaborators.includes(m.login))
    if (bad) throw new Error(`${bad.login} không có quyền trên repo`)
  }
  async updateMembers(id: string, members: Member[], actor: string) {
    const s = this.st.workspaces.find((x) => x.ws.id === id)
    if (!s) throw new Error('Không có workspace này')
    if (s.ws.createdBy !== actor) throw new Error('Chỉ PM tạo workspace mới được sửa role')
    const kept = members.filter((m) => m.roles.length > 0)
    this.checkMembers(kept, this.st.repos.find((r) => r.workspaceId === id)?.collaborators)
    s.project.members = kept
    s.ws.members = kept
    this.save()
    return this.withStats(s.ws)
  }
  async enableRepo(input: EnableRepoInput, actor: string) {
    if (!this.isPm(actor)) throw new Error('Chỉ PM được bật workspace')
    const conn = this.st.connection
    if (!conn) throw new Error('Chưa kết nối git')
    const repo = this.st.repos.find((r) => r.fullName === input.fullName)
    if (!repo) throw new Error('Không có repo này trong danh sách')
    if (!repo.sshAccess) throw new Error('SSH key của hệ thống chưa vào được repo này')
    if (repo.workspaceId) throw new Error('Repo đã có workspace')
    this.checkMembers(input.members, repo.collaborators)
    let id = slug(repo.fullName.split('/')[1]) || 'workspace'
    while (this.st.workspaces.some((s) => s.ws.id === id)) id += '-2'
    const project: ProjectConfig = {
      id,
      name: input.name?.trim() || repo.description || repo.fullName,
      repo: repo.fullName,
      repoUrl: repo.sshUrl,
      webBase: repo.webUrl,
      defaultBranch: repo.defaultBranch,
      loopLimit: 3,
      preview: input.preview,
      members: input.members,
    }
    const ws = makeWorkspace(project, conn.sshKey, actor, iso(Date.now()))
    this.st.workspaces.push({ ws, project })
    repo.workspaceId = id
    this.save()
    return this.withStats(ws)
  }
  async disableWorkspace(id: string) {
    this.engines.get(id)?.dispose()
    this.engines.delete(id)
    store.del(`ads-ws-${VERSION}-${id}`)
    this.st.workspaces = this.st.workspaces.filter((s) => s.ws.id !== id)
    for (const r of this.st.repos) if (r.workspaceId === id) delete r.workspaceId
    this.save()
  }
  async listPeople() {
    const all = new Map<string, Member>()
    for (const m of TEAM) all.set(m.login, m)
    for (const s of this.st.workspaces) for (const m of s.ws.members) if (!all.has(m.login)) all.set(m.login, m)
    return [...all.values()]
  }
  open(id: string): WorkspaceApi {
    return this.engine(id)
  }
  reset() {
    this.engines.forEach((e) => e.dispose())
    this.engines.clear()
    for (const s of this.st.workspaces) store.del(`ads-ws-${VERSION}-${s.ws.id}`)
    this.st = sampleState()
    this.save()
  }
}

export const createMockRegistry = (): WorkspaceRegistry => new MockRegistry()
