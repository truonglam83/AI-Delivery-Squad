import type {
  Artifact,
  GateDecision,
  Issue,
  LogLine,
  NodeState,
  PreviewSession,
  ProjectRun,
  RunEvent,
  RunState,
  Status,
  WorkspaceApi,
} from '../types'
import { AGENT_MODELS, TASK_WORKFLOW } from '../workflow'
import { PROJECT, SEED_ISSUES, SEED_PROJECT_RUNS, type SeedIssue } from './data'

/**
 * Mock backend chạy hoàn toàn trong trình duyệt.
 * Mô phỏng LangGraph: chạy từng node, dừng ở cổng người (interrupt), phát sự kiện như SSE.
 * Trạng thái lưu localStorage để reload không mất. Gọi reset() để về dữ liệu mẫu.
 */

const STORAGE_KEY = 'ads-workspace-mock-v1'
const HOUR = 3600_000

interface DB {
  issues: Issue[]
  runs: Record<number, RunState>
  previews: Record<number, PreviewSession>
  projectRuns: ProjectRun[]
  nextNumber: number
}

/* ---------- Kịch bản cho từng node ---------- */

interface NodeScript {
  durationMs: number
  logs: (i: Issue, r: RunState) => string[]
  summary: (i: Issue, r: RunState) => string
  tokens?: number
  artifacts?: (i: Issue, r: RunState) => Omit<Artifact, 'createdAt'>[]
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

const SCRIPTS: Record<string, NodeScript> = {
  qa_design: {
    durationMs: 3000,
    tokens: 4200,
    logs: (i) => [
      `Đọc issue #${i.number} và acceptance criteria`,
      'Nạp rules: testing_standards',
      'Sinh test case happy path',
      'Sinh test case biên (BVA 3 điểm)',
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
  dev: {
    durationMs: 9000,
    tokens: 18500,
    logs: (i, r) => {
      const fb = r.logs.filter((l) => l.nodeId === '_feedback').slice(-1)[0]
      return [
        `Đọc issue #${i.number}: ${i.title}`,
        ...(fb ? [`Áp dụng góp ý: ${fb.text}`] : []),
        'Nạp rules: coding_standards, database_standards',
        'Nạp knowledge: architecture, common_errors',
        `git worktree add .worktrees/${i.number} -b ${branchOf(i)}`,
        'Lập kế hoạch thay đổi: 3 file',
        'Sinh code: app/services/tax_service.py',
        'Sinh code: app/api/routes.py',
        'Viết unit test: tests/test_tax_service.py',
        'Chạy pytest: 14 passed in 1.82s',
        'Chạy ruff: không có lỗi',
        `git commit -m "${i.type === 'bug' ? 'fix' : 'feat'}: ${i.title}"`,
      ]
    },
    summary: () => '3 file thay đổi, 14 test pass',
    artifacts: (i) => [
      {
        kind: 'code',
        title: `Thay đổi trên ${branchOf(i)}`,
        body: 'M app/services/tax_service.py (+86 −12)\nM app/api/routes.py (+24 −3)\nA tests/test_tax_service.py (+112)',
      },
    ],
  },
  review_ai: {
    durationMs: 6000,
    tokens: 11200,
    logs: (i) => [
      `Đọc diff PR #${i.prNumber ?? '?'}`,
      'Nạp rules: review_checklist, coding_standards',
      'Đối chiếu với spec và test case',
      'Kiểm tra bảo mật: SQL injection, validate input',
      'Kiểm tra độ chính xác số: dùng Decimal thay float',
      'Chấm điểm theo thang 100',
      `Comment lên PR #${i.prNumber ?? '?'}`,
    ],
    summary: () => '92/100 · 0 BLOCKER · 2 NIT',
    artifacts: (i) => [
      {
        kind: 'review',
        title: 'Bản chấm Review Agent: 92/100',
        url: `https://github.com/${PROJECT.repo}/pull/${i.prNumber}`,
        body: '[NIT] Đặt tên hằng số TAX_BRACKETS viết hoa\n[NIT] Thêm docstring cho calculate_progressive()',
      },
    ],
  },
  merge: {
    durationMs: 2000,
    logs: (i) => [
      `PR #${i.prNumber} được ${i.reviewer} approve`,
      'Squash merge vào main',
      `Đổi label: status: Ready for test`,
      `Thông báo tester ${i.tester}`,
    ],
    summary: (i) => `Merge PR #${i.prNumber} vào main`,
  },
  qa_run: {
    durationMs: 8000,
    tokens: 9800,
    logs: () => [
      'Checkout main mới nhất, cài dependency',
      'Khởi động app ở chế độ test',
      'TC-01 happy path ............ PASS',
      'TC-02 happy path (nhiều) .... PASS',
      'TC-03 biên dưới ............. PASS',
      'TC-04 biên trên ............. PASS',
      'TC-05 biên +1 ............... PASS',
      'TC-06 đầu vào không hợp lệ .. PASS',
      'Tổng hợp kết quả, chờ tester xác nhận',
    ],
    summary: () => '6/6 test case pass',
    artifacts: (i) => [{ kind: 'test_result', title: `Kết quả test #${i.number}: 6/6 pass`, body: 'TC-01..TC-06 PASS' }],
  },
}

/* ---------- Tiện ích ---------- */

const iso = (t: number) => new Date(t).toISOString()

function freshRun(n: number): RunState {
  const nodeStates: Record<string, NodeState> = {}
  for (const node of TASK_WORKFLOW.nodes) nodeStates[node.id] = 'pending'
  return { issueNumber: n, workflowId: TASK_WORKFLOW.id, status: 'idle', nodeStates, steps: [], artifacts: [], logs: [] }
}

const nodeLabel = (id: string) => TASK_WORKFLOW.nodes.find((x) => x.id === id)?.label ?? id
const nodeAgent = (id: string) => TASK_WORKFLOW.nodes.find((x) => x.id === id)?.agent

/* ---------- Engine ---------- */

class MockEngine implements WorkspaceApi {
  private db: DB
  private runListeners = new Map<number, Set<(e: RunEvent) => void>>()
  private issueListeners = new Set<() => void>()
  private previewListeners = new Map<number, Set<(p: PreviewSession) => void>>()
  private timers = new Set<ReturnType<typeof setTimeout>>()
  /** Đồng hồ ảo khi seed (instant mode); undefined = thời gian thật. */
  private vclock?: number

  constructor() {
    const raw = typeof localStorage !== 'undefined' ? localStorage.getItem(STORAGE_KEY) : null
    this.db = raw ? (JSON.parse(raw) as DB) : this.seed()
    this.resumeLive()
  }

  /* ----- seed ----- */

  private seed(): DB {
    const now = Date.now()
    this.db = {
      issues: [],
      runs: {},
      previews: {},
      projectRuns: SEED_PROJECT_RUNS.map((p, k) => ({ ...p, updatedAt: iso(now - (k ? 20 : 300) * HOUR) })),
      nextNumber: Math.max(...SEED_ISSUES.map((s) => s.number)) + 1,
    }
    for (const s of SEED_ISSUES) this.seedIssue(s, now)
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
    // Phát lại workflow ở chế độ tức thì, đồng hồ ảo đi từ lúc tạo tới lúc đổi trạng thái cuối.
    const order = ['todo', 'dev_running', 'g2', 'g3', 'ready', 'qa_running', 'g4', 'done']
    const target = s.phase === 'bug_wait' ? 'g4' : s.phase
    const steps = order.indexOf(target)
    const span = Math.max(changed - created, HOUR)
    const tick = span / (steps + 2)
    this.vclock = created
    const adv = () => (this.vclock! += tick)

    this.runNodeInstant(s.number, 'qa_design')
    if (steps >= 1) {
      adv()
      if (s.phase === 'dev_running') {
        // Để node ở trạng thái running; resumeLive() sẽ phát log thật khi mở trang.
        this.vclock = changed
        this.beginNode(s.number, 'dev')
      } else this.startRunInternal(s.number, false)
    }
    for (let k = 0; k < (s.reviewRound ?? 0) && steps >= 3; k++) {
      adv(); this.gate(s.number, 'g2_dev_accept', 'approve', s.assignee)
      adv(); this.gate(s.number, 'g3_peer_review', 'reject', s.reviewer, 'Thiếu test cho trường hợp thu nhập = 0')
      adv(); this.startRunInternal(s.number, false)
    }
    if (steps >= 3) { adv(); this.gate(s.number, 'g2_dev_accept', 'approve', s.assignee) }
    if (steps >= 4) { adv(); this.gate(s.number, 'g3_peer_review', 'approve', s.reviewer) }
    if (steps >= 5) {
      adv()
      if (s.phase === 'qa_running') {
        this.vclock = changed
        this.beginNode(s.number, 'qa_run')
      } else this.startRunInternal(s.number, false)
    }
    if (s.phase === 'done') { this.vclock = changed; this.gate(s.number, 'g4_test_signoff', 'approve', s.tester) }
    if (s.phase === 'bug_wait') {
      this.vclock = changed
      const bug = SEED_ISSUES.find((b) => b.parent === s.number && b.phase !== 'done')
      this.markBugWait(issue, bug?.number ?? 0, 'Không nhận dấu chấm phân cách nghìn')
    }
    // Ép mốc đổi trạng thái theo seed (để Overview có task "bị kẹt").
    issue.statusChangedAt = iso(changed)
    if (issue.status === 'Done') issue.doneAt = iso(changed)
    this.vclock = undefined
  }

  /** Khởi động lại các node đang chạy dở sau khi reload trang. */
  private resumeLive() {
    for (const run of Object.values(this.db.runs)) {
      if (run.status === 'running' && run.currentNode) this.runNodeLive(run.issueNumber, run.currentNode, true)
    }
  }

  /* ----- lưu & phát sự kiện ----- */

  private now() {
    return this.vclock ?? Date.now()
  }

  private save() {
    if (typeof localStorage !== 'undefined') localStorage.setItem(STORAGE_KEY, JSON.stringify(this.db))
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
    if (TASK_WORKFLOW.nodes.find((x) => x.id === nodeId)?.kind === 'gate') run.nodeStates[nodeId] = 'waiting'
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
    const st = TASK_WORKFLOW.nodes.find((x) => x.id === nodeId)?.status
    if (st && nodeId !== 'qa_design') this.setStatus(i, st)
    this.syncLabels(i)
    const agent = nodeAgent(nodeId)
    run.steps.push({
      id: `${nodeId}-${run.steps.length}`,
      nodeId,
      label: nodeLabel(nodeId),
      agent,
      model: agent ? AGENT_MODELS[agent] : undefined,
      startedAt: iso(this.now()),
      status: 'running',
    })
    this.log(n, nodeId, `▶ ${nodeLabel(nodeId)} bắt đầu`)
  }

  private finishNode(n: number, nodeId: string) {
    const run = this.db.runs[n]
    const i = this.issue(n)
    const sc = SCRIPTS[nodeId]
    const step = [...run.steps].reverse().find((s) => s.nodeId === nodeId && s.status === 'running')
    if (step) {
      step.status = 'done'
      step.endedAt = iso(this.now())
      step.summary = sc?.summary(i, run)
      step.tokens = sc?.tokens ? Math.round(sc.tokens * (0.85 + Math.random() * 0.3)) : undefined
    }
    for (const a of sc?.artifacts?.(i, run) ?? []) run.artifacts.push({ ...a, createdAt: iso(this.now()) })
    run.nodeStates[nodeId] = 'done'
    this.log(n, nodeId, `✔ ${nodeLabel(nodeId)}: ${step?.summary ?? 'xong'}`)
    this.afterNode(i, nodeId)
  }

  /** Cạnh đi ra sau khi một node tự động xong. */
  private afterNode(i: Issue, nodeId: string) {
    const n = i.number
    const run = this.db.runs[n]
    switch (nodeId) {
      case 'qa_design':
        if (run.status === 'running' && run.currentNode === 'qa_design') {
          run.status = 'idle'
          run.currentNode = undefined
        }
        if (i.status === 'Todo') this.wait(n, 'dev', i.assignee, 'Chờ dev bấm Run Dev Agent')
        break
      case 'dev':
        i.branch = branchOf(i)
        this.wait(n, 'g2_dev_accept', i.assignee, 'Chờ dev duyệt code do Dev Agent sinh (G2)')
        break
      case 'review_ai':
        this.wait(n, 'g3_peer_review', i.reviewer, 'Chờ reviewer duyệt PR (G3)')
        break
      case 'merge':
        this.wait(n, 'qa_run', i.tester, 'Chờ tester bấm Run QA Runner')
        break
      case 'qa_run':
        this.wait(n, 'g4_test_signoff', i.tester, 'Chờ tester xác nhận kết quả (G4)')
        break
    }
    this.syncLabels(i)
  }

  private runNodeInstant(n: number, nodeId: string) {
    this.beginNode(n, nodeId)
    const sc = SCRIPTS[nodeId]
    for (const l of sc?.logs(this.issue(n), this.db.runs[n]) ?? []) this.log(n, nodeId, l)
    // Khi seed, cho đồng hồ ảo trôi bằng thời lượng node để timeline có thời gian hợp lý.
    if (this.vclock !== undefined) this.vclock += (sc?.durationMs ?? 2000) * 20
    this.finishNode(n, nodeId)
  }

  private runNodeLive(n: number, nodeId: string, resumed = false) {
    if (this.vclock !== undefined) return this.runNodeInstant(n, nodeId)
    if (!resumed) this.beginNode(n, nodeId)
    else this.log(n, nodeId, '↻ Tiếp tục sau khi khởi động lại (checkpoint)')
    this.emit(n)
    const sc = SCRIPTS[nodeId]
    const lines = sc?.logs(this.issue(n), this.db.runs[n]) ?? []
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
      this.finishNode(n, nodeId)
      this.emit(n)
    }, sc?.durationMs ?? 2000)
    this.timers.add(t)
  }

  private startRunInternal(n: number, live: boolean) {
    const i = this.issue(n)
    const run = this.db.runs[n]
    if (run.status === 'running') throw new Error('Workflow đang chạy')
    const openBugs = this.db.issues.filter((b) => b.parent === n && b.status !== 'Done')
    if (openBugs.length && i.type === 'task' && i.status !== 'Ready for test')
      throw new Error(`Đang chờ bug ${openBugs.map((b) => '#' + b.number).join(', ')} Done`)
    let node: string
    if (i.status === 'Todo' || (i.status === 'In progress' && run.currentNode === 'dev')) node = 'dev'
    else if (i.status === 'Ready for test') node = 'qa_run'
    else throw new Error(`Không thể Run ở trạng thái "${i.status}" (bước hiện tại: ${nodeLabel(run.currentNode ?? '')})`)
    if (node === 'dev') {
      // Chạy lại từ Dev: các node phía sau về pending (log_bug giữ nguyên làm lịch sử).
      for (const id of ['dev', 'g2_dev_accept', 'review_ai', 'g3_peer_review', 'merge', 'qa_run', 'g4_test_signoff', 'end'])
        run.nodeStates[id] = 'pending'
    }
    if (live) this.runNodeLive(n, node)
    else this.runNodeInstant(n, node)
  }

  private markBugWait(i: Issue, bugNumber: number, reason: string) {
    const run = this.db.runs[i.number]
    i.bugRound += 1
    run.nodeStates['g4_test_signoff'] = 'done'
    run.nodeStates['log_bug'] = 'done'
    run.artifacts.push({ kind: 'bug', title: `Bug #${bugNumber}: ${reason}`, url: `https://github.com/${PROJECT.repo}/issues/${bugNumber}`, createdAt: iso(this.now()) })
    this.log(i.number, 'log_bug', `Tạo Bug issue #${bugNumber}, giao ${i.assignee}`)
    this.setStatus(i, 'In progress')
    this.wait(i.number, 'dev', i.assignee, `Chờ bug #${bugNumber} Done rồi test lại`)
    if (i.bugRound > PROJECT.loopLimit) i.needsLead = true
    this.syncLabels(i)
  }

  private gate(n: number, nodeId: string, decision: GateDecision, actor: string, comment?: string) {
    const i = this.issue(n)
    const run = this.db.runs[n]
    if (run.currentNode !== nodeId || run.status !== 'waiting') throw new Error('Cổng này không còn chờ duyệt')
    const step = (label: string, summary: string) =>
      run.steps.push({ id: `${nodeId}-${run.steps.length}`, nodeId, label, startedAt: iso(this.now()), endedAt: iso(this.now()), status: 'done', summary: `${actor}: ${summary}` })
    const live = this.vclock === undefined
    const go = (node: string) => (live ? this.runNodeLive(n, node) : this.runNodeInstant(n, node))

    if (nodeId === 'g2_dev_accept') {
      if (decision === 'approve') {
        step(nodeLabel(nodeId), 'Accept code')
        run.nodeStates[nodeId] = 'done'
        if (!i.prNumber) i.prNumber = 200 + (n % 100)
        run.artifacts.push({ kind: 'pr', title: `PR #${i.prNumber} · ${i.branch}`, url: `https://github.com/${PROJECT.repo}/pull/${i.prNumber}`, createdAt: iso(this.now()) })
        this.log(n, nodeId, `${actor} accept code, mở PR #${i.prNumber} (Closes #${n})`)
        go('review_ai')
      } else {
        step(nodeLabel(nodeId), `Yêu cầu sửa: ${comment ?? ''}`)
        run.nodeStates[nodeId] = 'pending'
        this.log(n, '_feedback', comment || 'Sửa lại theo góp ý')
        go('dev')
      }
    } else if (nodeId === 'g3_peer_review') {
      if (decision === 'approve') {
        step(nodeLabel(nodeId), 'Approve PR')
        run.nodeStates[nodeId] = 'done'
        go('merge')
      } else {
        step(nodeLabel(nodeId), `Request changes: ${comment ?? ''}`)
        i.reviewRound += 1
        if (i.reviewRound > PROJECT.loopLimit) i.needsLead = true
        for (const id of ['dev', 'g2_dev_accept', 'review_ai', 'g3_peer_review']) run.nodeStates[id] = 'pending'
        this.log(n, '_feedback', comment || 'Reviewer yêu cầu sửa')
        this.setStatus(i, 'In progress')
        this.wait(n, 'dev', i.assignee, `Reviewer yêu cầu sửa (lần ${i.reviewRound}). Bấm Run để Dev Agent sửa`)
        this.syncLabels(i)
      }
    } else if (nodeId === 'g4_test_signoff') {
      if (decision === 'approve') {
        step(nodeLabel(nodeId), 'Pass hết test case')
        run.nodeStates[nodeId] = 'done'
        run.nodeStates['end'] = 'done'
        run.status = 'done'
        run.currentNode = 'end'
        run.waitingFor = undefined
        run.waitingNote = undefined
        this.setStatus(i, 'Done')
        this.syncLabels(i)
        this.log(n, nodeId, `${actor} xác nhận pass. Đóng issue #${n}`)
        if (i.parent) this.onBugDone(i.parent)
      } else {
        step(nodeLabel(nodeId), `Xác nhận bug: ${comment ?? ''}`)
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
    this.runNodeInstant(n, 'qa_design')
    if (this.vclock === undefined) this.emit(n)
    return bug
  }

  /** Bug con Done: nếu không còn bug mở, issue gốc quay về Ready for test để tester chạy lại toàn bộ. */
  private onBugDone(parentNumber: number) {
    const p = this.db.issues.find((x) => x.number === parentNumber)
    if (!p || p.status === 'Done') return
    const open = this.db.issues.filter((b) => b.parent === parentNumber && b.status !== 'Done')
    if (open.length) return
    const run = this.db.runs[parentNumber]
    for (const id of ['qa_run', 'g4_test_signoff', 'log_bug']) run.nodeStates[id] = 'pending'
    this.setStatus(p, 'Ready for test')
    this.log(parentNumber, 'log_bug', 'Mọi bug con đã Done, chuyển Ready for test để test lại')
    this.wait(parentNumber, 'qa_run', p.tester, 'Bug đã sửa xong. Chờ tester chạy lại toàn bộ test case')
    this.syncLabels(p)
    this.emit(parentNumber)
  }

  /* ---------- WorkspaceApi ---------- */

  async getProject() {
    return PROJECT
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
    const i = this.issue(n)
    const allowed = i.status === 'Ready for test' ? i.tester : i.assignee
    if (actor !== allowed) throw new Error(`Chỉ ${allowed} được bấm Run ở bước này`)
    this.startRunInternal(n, true)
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
    const branch = i.status === 'Ready for test' || i.status === 'Testing' || i.status === 'Done' ? 'main' : (i.branch ?? branchOf(i))
    const port = PROJECT.preview.port + (n % 100)
    const p: PreviewSession = { issueNumber: n, branch, status: 'starting', logs: [], startedAt: iso(Date.now()) }
    this.db.previews[n] = p
    const cmd = PROJECT.preview.command.replace(String(PROJECT.preview.port), String(port))
    const lines = [
      `$ git fetch origin ${branch}`,
      `$ git worktree add .preview/${n} origin/${branch}`,
      `$ cd .preview/${n}`,
      ...(PROJECT.preview.install ? [`$ ${PROJECT.preview.install}`, 'Successfully installed 23 packages'] : []),
      `$ ${cmd}`,
      'INFO:     Started reloader process',
      'INFO:     Application startup complete.',
      `INFO:     Uvicorn running on http://127.0.0.1:${port}`,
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

  reset() {
    this.timers.forEach((t) => clearTimeout(t))
    this.timers.clear()
    localStorage.removeItem(STORAGE_KEY)
    this.db = this.seed()
    this.resumeLive()
    this.issueListeners.forEach((cb) => cb())
    for (const n of this.runListeners.keys()) if (this.db.runs[n]) this.emit(n)
  }
}

export const createMockApi = (): WorkspaceApi => new MockEngine()
