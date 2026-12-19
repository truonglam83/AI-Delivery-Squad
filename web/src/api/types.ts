/**
 * Hợp đồng dữ liệu giữa UI (web/) và backend (server/ FastAPI + LangGraph).
 * Hệ thống chạy một dự án một lúc (một repo); có dự án mới thì kết thúc dự án cũ và dùng lại nguyên workflow.
 *
 * Mọi kiểu ở đây khớp với plan "Flow và plan agent (bản chốt)":
 *  - Trạng thái issue lưu bằng label `status: <tên>` trên GitHub.
 *  - Loại issue lưu bằng label `type: task` / `type: bug`.
 *  - Workflow khai báo trong `workflows/*.yaml`, UI đọc cùng định nghĩa để vẽ sơ đồ.
 *
 * Bản thật cài `SystemApi` và `ProjectApi` trong src/api/httpClient.ts, bản demo trong src/api/mock/.
 * Xem docs/project-api.md cho danh sách endpoint.
 */

export type Role = 'pm' | 'ba' | 'lead' | 'dev' | 'tester'

export const STATUSES = ['Todo', 'In progress', 'In review', 'Need test', 'Testing', 'Done'] as const
export type Status = (typeof STATUSES)[number]

export type IssueType = 'task' | 'bug'

export interface Member {
  login: string
  name: string
  roles: Role[]
}

export interface ProjectConfig {
  /** id dự án */
  id: string
  name: string
  /** "owner/name" */
  repo: string
  /** URL SSH của repo, ví dụ git@github.com:owner/name.git */
  repoUrl: string
  /** Gốc link web (https://github.com/owner/name) để mở issue, PR. */
  webBase?: string
  defaultBranch: string
  members: Member[]
  /** Lệnh chạy thử project từ một branch/worktree, lấy từ project.yaml (preview.command). */
  preview: { install?: string; command: string; port: number }
  loopLimit: number
  /** true: dev phải bấm Bắt đầu task (H3). Mặc định false: task tự chạy. */
  manualTaskStart?: boolean
  /** true: tester phải bấm Bắt đầu test (H7). Mặc định false: QA Runner tự chạy sau merge. */
  manualTestStart?: boolean
}

export interface Issue {
  number: number
  title: string
  type: IssueType
  status: Status
  labels: string[]
  /** Dev được giao (người code). */
  assignee?: string
  /** Reviewer người (G3), luôn khác assignee. */
  reviewer?: string
  /** Tester được Assigner chia sẵn; chỉ được assign trên GitHub khi merge xong (Need test). */
  tester?: string
  testerAssigned?: boolean
  points: number
  milestone?: string
  /** Với bug: issue gốc. */
  parent?: number
  branch?: string
  prNumber?: number
  createdAt: string
  /** Lần cuối đổi label status, dùng để tính "bị kẹt". */
  statusChangedAt: string
  doneAt?: string
  reviewRound: number
  bugRound: number
  needsLead: boolean
  /** Label need: confirm: task đang dừng chờ người chốt. Không có thì agent tự chạy. */
  needsConfirm?: boolean
  description?: string
}

/* ---------- Workflow ---------- */

/** debate = hội đồng agent tranh luận, trọng tài độc lập chấm; đồng thuận thì tự đi tiếp. */
export type NodeKind = 'agent' | 'gate' | 'worker' | 'end' | 'debate'
export type GateRole = 'dev' | 'reviewer' | 'tester' | 'lead' | 'pm'
/** trigger = người bấm Run; approval = người duyệt; checkpoint = tự qua theo điều kiện, nếu không thì chờ người;
 *  escalation = chỉ hỏi người khi hội đồng debate trước đó không tự chốt được. */
export type GateMode = 'trigger' | 'approval' | 'checkpoint' | 'escalation'

export interface WorkflowNode {
  id: string
  label: string
  kind: NodeKind
  /** id file agents/<agent>.yaml */
  agent?: string
  gateRole?: GateRole
  gateMode?: GateMode
  skill?: string
  model?: string
  /** Trạng thái issue khi workflow đang ở node này. */
  status?: Status
  /** Toạ độ lưới (cột, hàng) để vẽ sơ đồ. Backend có thể bỏ trống, UI tự xếp. */
  pos?: [number, number]
  /** Node debate: thành viên hội đồng và trọng tài. */
  panel?: { agent: string; lens: string; reserve?: boolean; when?: unknown }[]
  judge?: string
}

export interface WorkflowEdge {
  from: string
  to: string
  label?: string
  /** Luôn hiện nhãn, kể cả cạnh quay lại (ví dụ Bug → MR mới). */
  keepLabel?: boolean
}

export interface WorkflowDef {
  id: string
  name: string
  nodes: WorkflowNode[]
  edges: WorkflowEdge[]
}

export type NodeState = 'pending' | 'running' | 'waiting' | 'done' | 'failed'
export type RunStatus = 'idle' | 'running' | 'waiting' | 'done' | 'failed'

/** Sub-agent do một agent sinh ra để làm song song (ví dụ Dev Agent tách backend, frontend, migration). */
export interface SubAgent {
  id: string
  name: string
  status: 'running' | 'done' | 'failed'
  summary?: string
}

export interface RunStep {
  subagents?: SubAgent[]
  id: string
  nodeId: string
  label: string
  agent?: string
  model?: string
  startedAt: string
  /** Thời gian dự kiến của bước (ms), để hiện % khi đang chạy. Không có thì chỉ hiện thời gian đã chạy. */
  expectedMs?: number
  endedAt?: string
  tokens?: number
  summary?: string
  status: 'running' | 'done' | 'failed'
}

export type ArtifactKind = 'spec' | 'test_cases' | 'code' | 'pr' | 'review' | 'test_result' | 'bug'

export interface Artifact {
  kind: ArtifactKind
  title: string
  url?: string
  body?: string
  createdAt: string
}

export interface LogLine {
  ts: string
  nodeId: string
  text: string
}

export interface RunState {
  /** Bản thật: lỗi của lần agent chạy nền trước đó (run giữ nguyên chỗ cũ, bấm lại được). */
  error?: string | null
  issueNumber: number
  workflowId: string
  status: RunStatus
  currentNode?: string
  nodeStates: Record<string, NodeState>
  /** Login người cần hành động tiếp theo (duyệt cổng hoặc bấm Run). */
  waitingFor?: string
  /** Mô tả ngắn việc đang chờ, ví dụ "Chờ dev duyệt code (G2)". */
  waitingNote?: string
  steps: RunStep[]
  artifacts: Artifact[]
  logs: LogLine[]
  /** Chỉ có khi task dừng chờ người chốt (label need: confirm). Không có thì agent tự chạy tiếp. */
  confirm?: ConfirmInfo
  /** Biên bản các hội đồng debate đã chạy (hướng xử lý, code, kết quả test). */
  debates?: DebateMinutes[]
}

export interface DebatePointView {
  id: string
  severity: string
  target: string
  claim: string
  suggestion: string
}

/** Một lượt nói của một agent trong hội đồng. */
export interface DebateSpeechView {
  agent: string
  lens: string
  stance: 'agree' | 'object'
  note: string
  points: DebatePointView[]
  resolved?: string[]
  rebuttals?: { ref?: string; reason: string }[]
}

export interface DebateRoundView {
  round: number
  cycle?: number
  speeches: DebateSpeechView[]
  judgement?: { outcome?: string; confidence?: number; risk?: string; summary: string } | null
}

/** Biên bản một hội đồng debate: câu hỏi, từng vòng, kết luận trọng tài, điểm còn mở. */
export interface DebateMinutes {
  nodeId: string
  question: string
  outcome: 'consensus' | 'revise' | 'escalate'
  confidence?: number
  risk?: string
  summary: string
  escalation?: string[]
  rounds: DebateRoundView[]
  unresolved: DebatePointView[]
}

/** Một điểm hội đồng agent chưa tự chốt, kèm đề xuất của agent. */
export interface ConfirmPoint {
  id: string
  target: string
  claim: string
  severity: string
  suggestion: string
}

/** Khối "Agent cần bạn chốt" ở Task Detail. */
export interface ConfirmInfo {
  gate: string
  /** Câu hỏi của hội đồng, ví dụ "Hướng xử lý này đủ tốt để code chưa?" */
  question: string
  /** Vì sao không tự chạy tiếp được (luật leo thang, bằng chứng thiếu, vượt số vòng). */
  reasons: string[]
  points: ConfirmPoint[]
  summary?: string
  recommendation?: 'approve' | 'change_request' | null
  /** Nhận xét agent soạn sẵn; người sửa rồi gửi kèm quyết định. */
  draft?: string
  /** Cổng duyệt evidence: link evidence đã đẩy lên git. */
  evidenceUrl?: string
}

export type GateDecision = 'approve' | 'reject'

/** Sự kiện stream qua SSE: GET /api/issues/:n/run/events */
export type RunEvent =
  | { type: 'snapshot'; run: RunState; issue: Issue }
  | { type: 'log'; line: LogLine }

/**
 * Định dạng JSON do engine xuất ra: `python -m src.registry export task`.
 * UI chuyển sang WorkflowDef bằng fromEngineExport() (src/api/workflow.ts).
 */
export interface EngineWorkflowExport {
  id?: string
  name?: string
  nodes: {
    id: string
    type?: string
    kind?: string
    agent?: string | null
    skill?: string | null
    model?: string | null
    access?: string | null
    role?: string | null
    actor?: string | null
    auto_when?: string | null
    sets_status?: string | null
    max_visits?: number | null
    label?: string
    judge?: string | null
    question?: string | null
    panel?: { agent: string; lens: string; reserve?: boolean; when?: unknown }[] | null
  }[]
  edges: { from: string; to: string; label?: string | null }[]
}

/* ---------- Chạy thử project ---------- */

export interface PreviewSession {
  issueNumber: number
  branch: string
  status: 'starting' | 'running' | 'stopped' | 'failed'
  url?: string
  logs: string[]
  startedAt: string
}

/* ---------- Tầng dự án (PM/BA) ---------- */

export interface ProjectRun {
  id: string
  /** Bản thật: agent đang chạy bước này (Claude thật có thể mất vài phút), hoặc lỗi của lần chạy trước. */
  running?: boolean
  error?: string | null
  document: string
  stage: 'ingest' | 'debate' | 'g1' | 'tech_lead' | 'plan_debate' | 'g1b' | 'issues_created'
  debateRound: number
  waitingFor?: string
  updatedAt: string
  /** Các field dưới chỉ có khi chạy với server/ (engine thật). */
  gate?: string
  /** Role được duyệt cổng đang chờ (pm ở H1, lead ở H2). */
  waitingRole?: Role
  options?: ('approve' | 'change_request' | 'reject')[]
  /** Bản review A8 soạn sẵn, người sửa rồi Submit. */
  draft?: string
  /** Tên kết quả cổng này cho xem, đọc bằng getProjectData. */
  shows?: string[]
  /** Vì sao hội đồng agent không tự chốt được, phải gọi người (cổng escalation). */
  escalation?: string[]
  spent?: number
  budget?: number
}

/* ---------- Dự án đang chạy (đúng một, gắn với một repo git) ---------- */

export interface ProjectInfo {
  id: string
  name: string
  repo: string // owner/name
  repoUrl: string // SSH URL
  host: string // github.com
  webBase?: string
  defaultBranch: string
  createdAt: string
  /** Người mở dự án: chỉ người này sửa role và kết thúc dự án. */
  createdBy: string
  members: Member[]
  stats?: { total: number; open: number; waiting: number; running: number }
}

/** Một repo người đăng nhập có quyền, để chọn khi mở dự án. */
export interface RepoEntry {
  fullName: string // owner/name
  sshUrl: string
  webUrl?: string
  description?: string
  defaultBranch: string
  private: boolean
  /** Có quyền ghi thì mới mở dự án được (agent push bằng token của người mở). */
  canWrite: boolean
  language?: string | null
  stars?: number
  updatedAt?: string
  ownerAvatar?: string
  fork?: boolean
  archived?: boolean
}

export interface NewProjectInput {
  fullName: string
  name?: string
  members: Member[]
  preview: ProjectConfig['preview']
}

/**
 * API cấp hệ thống: đọc dự án đang chạy, mở dự án mới từ một repo, sửa role, kết thúc dự án.
 * Chỉ có một dự án một lúc; mở dự án mới = cùng workflow, đổi repo, thành viên và tài liệu.
 */
export interface SystemApi {
  /** Dự án đang chạy; undefined khi chưa mở dự án nào. */
  getProject(): Promise<ProjectInfo | undefined>
  /** Repo người này có quyền, để chọn khi mở dự án. */
  listRepos(login: string, refresh?: boolean): Promise<RepoEntry[]>
  /** Collaborator của repo, để gán role khi mở dự án. */
  listCollaborators(fullName: string): Promise<string[]>
  /** Mở dự án. Lỗi nếu đang có dự án chạy. Người mở là PM (createdBy). */
  openProject(input: NewProjectInput, actor: string): Promise<ProjectInfo>
  /** Đổi role thành viên. Chỉ người mở dự án được sửa. */
  updateMembers(members: Member[], actor: string): Promise<ProjectInfo>
  /** Kết thúc dự án để mở dự án mới. Chỉ người mở dự án. */
  closeProject(actor: string): Promise<void>
  /** Thành viên dự án (bản demo: để chọn người đăng nhập thử). */
  listPeople(): Promise<Member[]>
  /** API của dự án đang chạy: issue, run, preview. */
  project(): ProjectApi
  reset?(): void
}

/* ---------- Interface API ---------- */

export interface ProjectApi {
  getProject(): Promise<ProjectConfig>
  listIssues(): Promise<Issue[]>
  getIssue(n: number): Promise<Issue | undefined>
  getWorkflow(id: string): Promise<WorkflowDef>
  getRun(n: number): Promise<RunState>
  listActiveRuns(): Promise<RunState[]>
  listProjectRuns(): Promise<ProjectRun[]>
  /** Đọc một kết quả của run dự án (requirements, spec, tasks...). Chỉ có ở server thật. */
  getProjectData?(runId: string, key: string): Promise<unknown>
  /** PM tải tài liệu lên để chạy flow dự án (chỉ bản thật). */
  startProject?(files: File[], actor: string): Promise<{ runId: string }>
  /** PM duyệt H1, Lead duyệt H2 (và cổng chạm trần chi phí, skill lỗi). Chỉ có ở server thật. */
  decideProjectGate?(runId: string, gate: string, decision: 'approve' | 'change_request' | 'reject', actor: string, comment?: string): Promise<void>
  /** Bấm Run: dev chạy Dev Agent (Todo/In progress), tester chạy QA Runner (Need test). */
  startRun(n: number, actor: string): Promise<void>
  decideGate(n: number, nodeId: string, decision: GateDecision, actor: string, comment?: string): Promise<void>
  /** Dev được giao đổi reviewer (Assigner gợi ý trước, luôn khác người code). */
  setReviewer(n: number, reviewer: string, actor: string): Promise<void>
  /** Trả về hàm huỷ đăng ký. */
  subscribeRun(n: number, cb: (e: RunEvent) => void): () => void
  /** Gọi khi danh sách issue đổi (để My Tasks/Overview tự cập nhật). */
  subscribeIssues(cb: () => void): () => void
  startPreview(n: number): Promise<PreviewSession>
  stopPreview(n: number): Promise<void>
  getPreview(n: number): Promise<PreviewSession | undefined>
  subscribePreview(n: number, cb: (p: PreviewSession) => void): () => void
  /** Chỉ có ở mock. */
  reset?(): void
}
