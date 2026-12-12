import type {
  Artifact,
  CreateWorkspaceInput,
  GateDecision,
  GeneratedKey,
  Issue,
  LogLine,
  NodeState,
  PreviewSession,
  ProjectConfig,
  ProjectRun,
  RepoCheck,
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
import { PROJECT, PROJECT_HR, SEED_ISSUES, SEED_ISSUES_HR, SEED_PROJECT_RUNS, type SeedIssue } from './data'

/**
 * Mock backend chạy hoàn toàn trong trình duyệt.
 * Mô phỏng LangGraph theo workflows/task.yaml của engine: chạy node, tự đi qua node tự động,
 * dừng ở cổng người (trigger / approval / checkpoint), phát sự kiện như SSE.
 * Mỗi workspace có kho dữ liệu riêng (localStorage), nên vào workspace nào chỉ thấy issue của repo đó.
 */

const VERSION = 'v2'
const HOUR = 3600_000

interface DB {
  issues: Issue[]
  runs: Record<number, RunState>
  previews: Record<number, PreviewSession>
  projectRuns: ProjectRun[]
  nextNumber: number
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

const branchOf = (i: Issue) => `${i.type === 'bug' ? 'fix' : 'feat'}/${i.number}-${slug(i.title.replace(/^Bug:\s*/, ''))}`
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
  plan_change: {
    durationMs: 3500,
    tokens: 6100,
    logs: (i, r, p) => {
      const fb = r.logs.filter((l) => l.nodeId === '_feedback').slice(-1)[0]
      return [
        `git clone ${p.repoUrl} (SSH key của workspace)`,
        `Đọc issue #${i.number}: ${i.title}`,
        ...(fb ? [`Góp ý cần xử lý: ${fb.text}`] : []),
        'Đọc code liên quan (chỉ đọc)',
        'Lập kế hoạch: 3 file, impact thấp',
      ]
    },
    summary: () => 'Kế hoạch 3 file, impact thấp',
    artifacts: () => [{ kind: 'spec', title: 'Kế hoạch thay đổi', body: 'app/services/*.py\napp/api/routes.py\ntests/*\nImpact: low' }],
  },
  plan_checkpoint: {
    durationMs: 600,
    logs: () => ['Impact thấp: tự qua checkpoint, không cần reviewer'],
    summary: () => 'Tự qua (impact thấp)',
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
  open_pr: {
    durationMs: 1500,
    logs: (i, _r, p) => [`git push origin ${i.branch} (SSH key của workspace)`, `Mở PR vào ${p.defaultBranch}: Closes #${i.number}`, 'Đổi label: status: In review'],
    summary: (i) => `PR #${i.prNumber}`,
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
  merge: {
    durationMs: 1500,
    logs: (i, _r, p) => [`PR #${i.prNumber} được ${i.reviewer} approve`, `Squash merge vào ${p.defaultBranch}`, 'Đổi label: status: Ready for test', `Thông báo tester ${i.tester}`],
    summary: (i) => `Merge PR #${i.prNumber}`,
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
const DEV_CHAIN = ['dev_run', 'plan_change', 'plan_checkpoint', 'write_tests', 'implement', 'g2_dev_accept', 'open_pr', 'review_ai', 'g3_peer_review', 'merge', 'tester_run', 'run_tests', 'g4_test_signoff', 'close', 'done']
const TEST_CHAIN = ['tester_run', 'run_tests', 'g4_test_signoff', 'close', 'done']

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
  /** Đồng hồ ảo khi seed (instant mode); undefined = thời gian thật. */
  private vclock?: number
  private key: string
  private project: ProjectConfig
  private seeds: SeedIssue[]
  private seedRuns: ProjectRun[]

  constructor(project: ProjectConfig, seeds: SeedIssue[], seedRuns: ProjectRun[]) {
    this.project = project
    this.seeds = seeds
    this.seedRuns = seedRuns
    this.key = `ads-ws-${VERSION}-${project.id}`
    const raw = store.get(this.key)
    this.db = raw ? (JSON.parse(raw) as DB) : this.seed()
    this.resumeLive()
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
    for (const s of this.seeds) this.seedIssue(s, now)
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
      description: s.description,
    }
    this.db.issues.push(issue)
    this.db.runs[s.number] = freshRun(s.number)
    this.syncLabels(issue)
    const order = ['todo', 'dev_running', 'g2', 'g3', 'ready', 'qa_running', 'g4', 'done']
    const steps = order.indexOf(s.phase === 'bug_wait' ? 'g4' : s.phase)
    const tick = Math.max(changed - created, HOUR) / (steps + 2)
    this.vclock = created
    const adv = () => (this.vclock! += tick)
    const n = s.number

    this.chain(n, 'design_tests', false)
    if (steps >= 1) {
      adv()
      if (s.phase === 'dev_running') {
        this.vclock = changed - 5 * 60_000
        this.trigger(n, 'dev_run', false, 'implement')
      } else this.trigger(n, 'dev_run', false)
    }
    for (let k = 0; k < (s.reviewRound ?? 0) && steps >= 3; k++) {
      adv(); this.gate(n, 'g2_dev_accept', 'approve', s.assignee)
      adv(); this.gate(n, 'g3_peer_review', 'reject', s.reviewer, 'Thiếu test cho trường hợp thu nhập = 0')
      adv(); this.trigger(n, 'dev_run', false)
    }
    if (steps >= 3) { adv(); this.gate(n, 'g2_dev_accept', 'approve', s.assignee) }
    if (steps >= 4) { adv(); this.gate(n, 'g3_peer_review', 'approve', s.reviewer) }
    if (steps >= 5) {
      adv()
      if (s.phase === 'qa_running') {
        this.vclock = changed
        this.trigger(n, 'tester_run', false, 'run_tests')
      } else this.trigger(n, 'tester_run', false)
    }
    if (s.phase === 'done') { this.vclock = changed; this.gate(n, 'g4_test_signoff', 'approve', s.tester) }
    if (s.phase === 'bug_wait') {
      this.vclock = changed
      const bug = this.seeds.find((b) => b.parent === n && b.phase !== 'done')
      this.markBugWait(issue, bug?.number ?? 0, 'Không nhận dấu chấm phân cách nghìn')
    }
    issue.statusChangedAt = iso(changed)
    if (issue.status === 'Done') issue.doneAt = iso(changed)
    this.vclock = undefined
  }

  private resumeLive() {
    for (const run of Object.values(this.db.runs)) {
      if (run.status === 'running' && run.currentNode) this.runLive(run.issueNumber, run.currentNode, true)
    }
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
    this.save()
    const run = this.db.runs[n]
    const issue = this.issue(n)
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
    i.labels = [`status: ${i.status}`, `type: ${i.type}`, ...(i.needsLead ? ['needs: lead'] : [])]
  }

  private wait(n: number, nodeId: string, who: string | undefined, note: string) {
    const run = this.db.runs[n]
    run.status = 'waiting'
    run.currentNode = nodeId
    run.waitingFor = who
    run.waitingNote = note
    if (node(nodeId)?.kind === 'gate') run.nodeStates[nodeId] = 'waiting'
  }

  private gateStep(n: number, nodeId: string, actor: string, summary: string) {
    const run = this.db.runs[n]
    run.steps.push({ id: `${nodeId}-${run.steps.length}`, nodeId, label: nodeLabel(nodeId), startedAt: iso(this.now()), endedAt: iso(this.now()), status: 'done', summary: `${actor}: ${summary}` })
    run.nodeStates[nodeId] = 'done'
  }

  /* ----- chạy node ----- */

  private beginNode(n: number, nodeId: string) {
    const run = this.db.runs[n]
    const i = this.issue(n)
    run.status = 'running'
    run.currentNode = nodeId
    run.waitingFor = undefined
    run.waitingNote = undefined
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
        if (i.status === 'Todo') this.wait(n, 'dev_run', i.assignee, 'Chờ dev bấm Run Dev Agent')
        return
      case 'plan_change':
        return 'plan_checkpoint'
      case 'plan_checkpoint':
        return 'write_tests'
      case 'write_tests':
        return 'implement'
      case 'implement':
        this.wait(n, 'g2_dev_accept', i.assignee, 'Chờ dev duyệt code do Dev Agent sinh (G2)')
        return
      case 'open_pr':
        return 'review_ai'
      case 'review_ai':
        this.wait(n, 'g3_peer_review', i.reviewer, 'Chờ reviewer duyệt PR (G3)')
        return
      case 'merge':
        this.wait(n, 'tester_run', i.tester, 'Chờ tester bấm Run QA Runner')
        return
      case 'run_tests':
        this.wait(n, 'g4_test_signoff', i.tester, 'Chờ tester xác nhận kết quả (G4)')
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
    if (nodeId === 'open_pr') this.ensurePr(this.issue(n))
    if (!resumed) this.beginNode(n, nodeId)
    else this.log(n, nodeId, '↻ Tiếp tục từ checkpoint sau khi khởi động lại')
    this.emit(n)
    const sc = SCRIPTS[nodeId]
    const lines = sc?.logs(this.issue(n), this.db.runs[n], this.project) ?? []
    const gap = (sc?.durationMs ?? 2000) / (lines.length + 1)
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
      if (next) this.runLive(n, next)
      else this.emit(n)
    }, sc?.durationMs ?? 2000)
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
    const actor = nodeId === 'dev_run' ? i.assignee : i.tester
    this.gateStep(n, nodeId, actor ?? '?', nodeId === 'dev_run' ? 'Run Dev Agent' : 'Run QA Runner')
    this.setStatus(i, nodeId === 'dev_run' ? 'In progress' : 'Testing')
    this.chain(n, nodeId === 'dev_run' ? 'plan_change' : 'run_tests', live, stopAt)
  }

  private markBugWait(i: Issue, bugNumber: number, reason: string) {
    const run = this.db.runs[i.number]
    i.bugRound += 1
    run.nodeStates['g4_test_signoff'] = 'done'
    run.nodeStates['log_bugs'] = 'done'
    run.artifacts.push({ kind: 'bug', title: `Bug #${bugNumber}: ${reason}`, url: web(this.project, `issues/${bugNumber}`), createdAt: iso(this.now()) })
    this.log(i.number, 'log_bugs', `Tạo Bug issue #${bugNumber}, giao ${i.assignee}`)
    this.setStatus(i, 'In progress')
    if (i.bugRound > this.project.loopLimit) {
      i.needsLead = true
      this.wait(i.number, 'escalate', this.lead, `Bug lặp quá ${this.project.loopLimit} lần, chờ Lead quyết định`)
    } else this.wait(i.number, 'dev_run', i.assignee, `Chờ bug #${bugNumber} Done rồi test lại`)
    this.syncLabels(i)
  }

  private gate(n: number, nodeId: string, decision: GateDecision, actor: string, comment?: string) {
    const i = this.issue(n)
    const run = this.db.runs[n]
    if (run.currentNode !== nodeId || run.status !== 'waiting') throw new Error('Cổng này không còn chờ duyệt')
    const live = this.vclock === undefined

    if (nodeId === 'g2_dev_accept') {
      if (decision === 'approve') {
        this.gateStep(n, nodeId, actor, 'Accept code')
        this.chain(n, 'open_pr', live)
      } else {
        this.gateStep(n, nodeId, actor, `Yêu cầu sửa: ${comment ?? ''}`)
        run.nodeStates[nodeId] = 'pending'
        this.log(n, '_feedback', comment || 'Sửa lại theo góp ý')
        this.chain(n, 'implement', live)
      }
    } else if (nodeId === 'g3_peer_review') {
      if (decision === 'approve') {
        this.gateStep(n, nodeId, actor, 'Approve PR')
        this.chain(n, 'merge', live)
      } else {
        this.gateStep(n, nodeId, actor, `Request changes: ${comment ?? ''}`)
        i.reviewRound += 1
        this.log(n, '_feedback', comment || 'Reviewer yêu cầu sửa')
        this.setStatus(i, 'In progress')
        if (i.reviewRound > this.project.loopLimit) {
          i.needsLead = true
          this.wait(n, 'escalate', this.lead, `Review lặp quá ${this.project.loopLimit} lần, chờ Lead quyết định`)
        } else this.wait(n, 'dev_run', i.assignee, `Reviewer yêu cầu sửa (lần ${i.reviewRound}). Bấm Run để Dev Agent sửa`)
        this.syncLabels(i)
      }
    } else if (nodeId === 'escalate') {
      if (decision === 'approve') {
        this.gateStep(n, nodeId, actor, `Cho chạy tiếp${comment ? ': ' + comment : ''}`)
        i.needsLead = false
        this.wait(n, 'dev_run', i.assignee, 'Lead cho chạy tiếp. Bấm Run để Dev Agent sửa')
      } else {
        this.gateStep(n, nodeId, actor, `Dừng: ${comment ?? ''}`)
        run.nodeStates['blocked'] = 'done'
        run.status = 'failed'
        run.currentNode = 'blocked'
        run.waitingFor = undefined
        run.waitingNote = 'Lead đã dừng issue này'
      }
      this.syncLabels(i)
    } else if (nodeId === 'g4_test_signoff') {
      if (decision === 'approve') {
        this.gateStep(n, nodeId, actor, 'Pass hết test case')
        this.chain(n, 'close', live)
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
      description: `Phát hiện khi test #${parent.number}. ${reason}`,
    }
    this.db.issues.push(bug)
    this.db.runs[n] = freshRun(n)
    this.syncLabels(bug)
    const saved = this.vclock
    this.vclock = saved ?? Date.now()
    this.chain(n, 'design_tests', false)
    this.vclock = saved
    if (this.vclock === undefined) this.emit(n)
    return bug
  }

  /** Bug con Done: nếu không còn bug mở, issue gốc về Ready for test để tester chạy lại toàn bộ. */
  private onBugDone(parentNumber: number) {
    const p = this.db.issues.find((x) => x.number === parentNumber)
    if (!p || p.status === 'Done') return
    if (this.db.issues.some((b) => b.parent === parentNumber && b.status !== 'Done')) return
    const run = this.db.runs[parentNumber]
    for (const id of TEST_CHAIN) run.nodeStates[id] = 'pending'
    this.setStatus(p, 'Ready for test')
    this.log(parentNumber, 'log_bugs', 'Mọi bug con đã Done, chuyển Ready for test để test lại')
    this.wait(parentNumber, 'tester_run', p.tester, 'Bug đã sửa xong. Chờ tester chạy lại toàn bộ test case')
    this.syncLabels(p)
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
  async startRun(n: number, actor: string) {
    const run = this.db.runs[n]
    if (run.status === 'waiting' && run.waitingFor && run.waitingFor !== actor) throw new Error(`Chỉ ${run.waitingFor} được bấm Run ở bước này`)
    const nodeId = run.currentNode === 'tester_run' ? 'tester_run' : 'dev_run'
    this.trigger(n, nodeId, true)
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
    const merged = ['Ready for test', 'Testing', 'Done'].includes(i.status)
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

/* ---------- Danh sách workspace ---------- */

const REG_KEY = `ads-workspaces-${VERSION}`

interface StoredWorkspace {
  ws: Workspace
  project: ProjectConfig
  sample?: 'tax' | 'hr'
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

function sampleWorkspaces(): StoredWorkspace[] {
  const mk = (p: ProjectConfig, sample: 'tax' | 'hr', daysAgo: number): StoredWorkspace => {
    const k = fakeKey(p.id)
    const parsed = parseRepoUrl(p.repoUrl)!
    const at = iso(Date.now() - daysAgo * 24 * HOUR)
    return {
      sample,
      project: p,
      ws: {
        id: p.id,
        name: p.name,
        repo: p.repo,
        repoUrl: p.repoUrl,
        host: parsed.host,
        webBase: p.webBase,
        defaultBranch: p.defaultBranch,
        sshKey: { type: k.type, fingerprint: k.fingerprint, publicKey: k.publicKey, source: 'generated', addedAt: at },
        createdAt: at,
        createdBy: 'tom',
        members: p.members,
      },
    }
  }
  return [mk(PROJECT, 'tax', 15), mk(PROJECT_HR, 'hr', 7)]
}

class MockRegistry implements WorkspaceRegistry {
  private list: StoredWorkspace[]
  private engines = new Map<string, MockEngine>()
  private keys = new Map<string, GeneratedKey>()

  constructor() {
    const raw = store.get(REG_KEY)
    this.list = raw ? (JSON.parse(raw) as StoredWorkspace[]) : sampleWorkspaces()
    this.save()
  }

  private save() {
    store.set(REG_KEY, JSON.stringify(this.list))
  }

  private engine(id: string) {
    let e = this.engines.get(id)
    if (!e) {
      const s = this.list.find((x) => x.ws.id === id)
      if (!s) throw new Error(`Không có workspace "${id}"`)
      const seeds = s.sample === 'tax' ? SEED_ISSUES : s.sample === 'hr' ? SEED_ISSUES_HR : []
      const runs = s.sample === 'tax' ? SEED_PROJECT_RUNS : []
      e = new MockEngine(s.project, seeds, runs)
      this.engines.set(id, e)
    }
    return e
  }

  async listWorkspaces() {
    return this.list.map((s) => ({ ...s.ws, stats: this.engine(s.ws.id).stats() }))
  }
  async getWorkspace(id: string) {
    const s = this.list.find((x) => x.ws.id === id)
    return s && { ...s.ws, stats: this.engine(id).stats() }
  }
  async generateKey() {
    const k = fakeKey(String(Date.now()))
    this.keys.set(k.keyId, k)
    return k
  }
  async checkRepo(repoUrl: string, key: { keyId?: string; sshPrivateKey?: string }): Promise<RepoCheck> {
    await new Promise((r) => setTimeout(r, 700))
    const parsed = parseRepoUrl(repoUrl)
    if (!parsed) return { ok: false, message: 'URL phải là dạng SSH, ví dụ git@github.com:owner/repo.git' }
    if (!key.keyId && !key.sshPrivateKey) return { ok: false, message: 'Cần SSH key để kết nối repo' }
    if (key.sshPrivateKey && !looksLikePrivateKey(key.sshPrivateKey)) return { ok: false, message: 'Private key không đúng định dạng OpenSSH/PEM' }
    if (this.list.some((s) => s.ws.repoUrl === repoUrl.trim())) return { ok: false, message: 'Repo này đã có workspace' }
    return { ok: true, message: `Kết nối được ${parsed.host}:${parsed.path}, có quyền ghi (mô phỏng git ls-remote)`, defaultBranch: 'main', canWrite: true }
  }
  async createWorkspace(input: CreateWorkspaceInput) {
    if (!input.name.trim()) throw new Error('Cần tên workspace')
    const check = await this.checkRepo(input.repoUrl, input)
    if (!check.ok) throw new Error(check.message)
    const parsed = parseRepoUrl(input.repoUrl)!
    let id = slug(input.name) || slug(parsed.path.split('/').pop() ?? '') || 'workspace'
    while (this.list.some((s) => s.ws.id === id)) id += '-2'
    const gen = input.keyId ? this.keys.get(input.keyId) : undefined
    const k = gen ?? fakeKey(input.repoUrl)
    const project: ProjectConfig = {
      id,
      name: input.name.trim(),
      repo: parsed.path,
      repoUrl: input.repoUrl.trim(),
      webBase: parsed.webBase,
      defaultBranch: input.defaultBranch.trim() || 'main',
      loopLimit: 3,
      preview: input.preview,
      members: input.members,
    }
    const ws: Workspace = {
      id,
      name: project.name,
      repo: project.repo,
      repoUrl: project.repoUrl,
      host: parsed.host,
      webBase: parsed.webBase,
      defaultBranch: project.defaultBranch,
      sshKey: { type: k.type, fingerprint: k.fingerprint, publicKey: k.publicKey, source: gen ? 'generated' : 'uploaded', addedAt: iso(Date.now()) },
      createdAt: iso(Date.now()),
      createdBy: input.members.find((m) => m.roles.includes('lead'))?.login ?? input.members[0]?.login ?? '',
      members: input.members,
    }
    this.list.push({ ws, project })
    this.save()
    return ws
  }
  async deleteWorkspace(id: string) {
    this.engines.get(id)?.dispose()
    this.engines.delete(id)
    store.del(`ads-ws-${VERSION}-${id}`)
    this.list = this.list.filter((s) => s.ws.id !== id)
    this.save()
  }
  open(id: string): WorkspaceApi {
    return this.engine(id)
  }
  reset() {
    this.engines.forEach((e) => e.dispose())
    this.engines.clear()
    for (const s of this.list) store.del(`ads-ws-${VERSION}-${s.ws.id}`)
    this.list = sampleWorkspaces()
    this.save()
  }
}

export const createMockRegistry = (): WorkspaceRegistry => new MockRegistry()
