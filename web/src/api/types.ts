/**
 * Hợp đồng dữ liệu giữa Workspace (web/) và backend (server/ FastAPI + LangGraph).
 *
 * Mọi kiểu ở đây khớp với plan "Flow và plan agent (bản chốt)":
 *  - Trạng thái issue lưu bằng label `status: <tên>` trên GitHub.
 *  - Loại issue lưu bằng label `type: task` / `type: bug`.
 *  - Workflow khai báo trong `workflows/*.yaml`, Workspace đọc cùng định nghĩa để vẽ sơ đồ.
 *
 * Khi backend sẵn sàng, chỉ cần cài `HttpApi` (src/api/httpClient.ts) theo interface `WorkspaceApi`,
 * UI không phải sửa. Xem docs/workspace-api.md cho danh sách endpoint.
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
  /** id workspace */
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
  /** Lead phụ trách task (Assigner chia đều theo point khi team có nhiều Lead): duyệt H4, xử lý H9 */
  lead?: string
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
  description?: string
}

/* ---------- Workflow ---------- */

export type NodeKind = 'agent' | 'gate' | 'worker' | 'end'
export type GateRole = 'dev' | 'reviewer' | 'tester' | 'lead' | 'pm'
/** trigger = người bấm Run; approval = người duyệt; checkpoint = tự qua theo điều kiện, nếu không thì chờ người. */
export type GateMode = 'trigger' | 'approval' | 'checkpoint'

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
}

export interface WorkflowEdge {
  from: string
  to: string
  label?: string
}

export interface WorkflowDef {
  id: string
  name: string
  nodes: WorkflowNode[]
  edges: WorkflowEdge[]
}

export type NodeState = 'pending' | 'running' | 'waiting' | 'done' | 'failed'
export type RunStatus = 'idle' | 'running' | 'waiting' | 'done' | 'failed'

/** Sub-agent do một agent sinh ra để làm song song (ví dụ Dev Agent fullstack tách theo từng AC). */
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
  endedAt?: string
  tokens?: number
  summary?: string
  status: 'running' | 'done' | 'failed'
}

export type ArtifactKind = 'spec' | 'test_cases' | 'code' | 'pr' | 'review' | 'test_result' | 'test_report' | 'bug'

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
  /** Toàn bộ nhận xét của lần Submit gần nhất (GateDecision.comment) */
  lastComment?: { gate: string; actor: string; text: string; /** comment agent đã post lên git khi Submit */ commentUrl?: string }
  /** Nội dung người cần duyệt ở cổng đang chờ (theo `shows:` của node trong workflows/task.yaml). */
  review?: ReviewPacket
}

/* ---------- Nội dung duyệt ở cổng (khớp src/contracts/artifacts.py) ---------- */

export interface ChangedFile {
  path: string
  change: 'add' | 'modify' | 'delete'
  /** Lý do đổi file (SolutionProposal.files[].reason) */
  reason?: string
  additions?: number
  deletions?: number
  /** Unified diff rút gọn để xem nhanh */
  diff?: string
}

export interface ReviewFindingView {
  criterionId: string
  severity: 'blocker' | 'nit'
  file: string
  line?: number
  problem: string
  fix: string
}

/** Test case dạng spec (TestCase của engine), tester xem trước khi Run */
export interface TestCaseView {
  caseId: string
  acIds: string[]
  title: string
  technique: 'happy' | 'boundary' | 'negative' | 'edge' | 'regression'
  steps: string[]
  expected: string
  priority: 'p0' | 'p1' | 'p2'
}

export interface TestExecutionView {
  caseId: string
  title: string
  result: 'pass' | 'fail' | 'blocked'
  expected: string
  actual: string
  evidence: string
  /** Ảnh chụp màn hình đã khoanh chỗ được test (cột Evidence) */
  screenshots?: string[]
  steps?: string[]
}

export interface ReviewPacket {
  gate: string
  /** Một câu: bạn cần kiểm tra gì ở cổng này */
  ask: string
  /** Tóm tắt 2-3 dòng hiện trong workspace; nội dung đầy đủ agent đã post lên git */
  summary?: string[]
  /** Link tới comment / MR trên git nơi có nội dung đầy đủ */
  links?: { label: string; url?: string }[]
  /** H4: SolutionProposal */
  solution?: { approach: string; impact: 'low' | 'high'; impactReasons: string[]; openQuestions: string[] }
  /** H4: file sẽ đổi; H5/H6: file đã đổi kèm diff */
  files?: ChangedFile[]
  /** H5: ImplementationResult */
  implementation?: { summary: string; testCommand: string; testPassed: boolean; testsAdded: string[]; acEvidence: { ac: string; evidence: string }[]; commits: string[] }
  pullRequest?: { number: number; url?: string; branch: string }
  /** H6: kết quả Review Agent: đạt/không đạt từng mục checklist + danh sách lỗi chặn (không chấm điểm) */
  aiReview?: {
    status: 'PASSED' | 'FAILED'
    checklist: { id: string; label: string; pass: boolean; note?: string }[]
    /** Lỗi chặn merge. PASSED khi và chỉ khi mọi mục đạt và không có lỗi chặn */
    blockers: ReviewFindingView[]
    /** Gợi ý không chặn */
    suggestions: ReviewFindingView[]
    summary: string
  }
  /** H7: test case dạng spec để tester xem trước khi Run */
  testSpec?: TestCaseView[]
  /** H8: TestRunResult */
  testRun?: { verdict: 'pass' | 'fail'; executions: TestExecutionView[] }
  /** Lời nhắn của người gửi yêu cầu duyệt (agent viết thay dev): "Dear @người duyệt, ..." */
  request?: { from: string; text: string }
  /** H5: nhận xét Change request của reviewer, Dev Agent sẽ sửa theo */
  feedback?: string
  /** H9: lịch sử vòng lặp */
  loops?: string[]
  /** Những điều người nên tự kiểm tra (agent không chắc) */
  checklist: string[]
}

/** approve đi tiếp, change_request quay lại sửa, reject chỉ ở escalate (dừng task) */
export type GateDecision = 'approve' | 'change_request' | 'reject'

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
  document: string
  stage: 'ingest' | 'debate' | 'g1' | 'tech_lead' | 'g1b' | 'issues_created'
  debateRound: number
  waitingFor?: string
  updatedAt: string
}

/* ---------- Workspace (mỗi workspace gắn đúng một repo git) ---------- */

export interface SshKeyInfo {
  type: string // ssh-ed25519, ssh-rsa...
  fingerprint: string // SHA256:...
  publicKey: string
  /** generated = server tạo cặp key (thêm public key vào tài khoản máy / deploy key); uploaded = dán private key có sẵn */
  source: 'generated' | 'uploaded'
  addedAt: string
}

export interface Workspace {
  id: string
  name: string
  repo: string // owner/name
  repoUrl: string // SSH URL
  host: string // github.com, gitlab.com...
  webBase?: string
  defaultBranch: string
  sshKey: SshKeyInfo
  createdAt: string
  createdBy: string
  members: Member[]
  /** Số liệu nhanh cho màn danh sách. */
  stats?: { total: number; open: number; waiting: number; running: number }
}

/** Kết nối git cấp hệ thống: API (GitHub App hoặc token) để liệt kê repo, SSH key để agent clone/push/mở PR. */
export interface GitConnection {
  provider: 'github' | 'gitlab'
  mode: 'app' | 'token'
  /** org hoặc user được cài App / sở hữu token */
  account: string
  /** 4 ký tự cuối của token, không bao giờ trả token đầy đủ */
  tokenHint?: string
  sshKey: SshKeyInfo
  connectedAt: string
  connectedBy: string
  lastSyncAt: string
}

export interface ConnectInput {
  provider: 'github' | 'gitlab'
  mode: 'app' | 'token'
  account: string
  token?: string
  keyId?: string
  sshPrivateKey?: string
}

/** Một repo lấy từ API của provider. */
export interface RepoEntry {
  fullName: string // owner/name
  sshUrl: string
  webUrl?: string
  description?: string
  defaultBranch: string
  private: boolean
  /** SSH key của hệ thống vào được repo không (git ls-remote) */
  sshAccess: boolean
  canWrite: boolean
  /** GitHub login có quyền trên repo (collaborator / thành viên team) */
  collaborators: string[]
  /** Có giá trị khi repo đã được bật thành workspace */
  workspaceId?: string
}

export interface EnableRepoInput {
  fullName: string
  name?: string
  members: Member[]
  preview: ProjectConfig['preview']
}

export interface GeneratedKey {
  keyId: string
  type: string
  fingerprint: string
  publicKey: string
}

export interface RepoCheck {
  ok: boolean
  message: string
  defaultBranch?: string
  canWrite?: boolean
}

export interface ParsedRepoUrl {
  host: string
  path: string // owner/name
  webBase?: string
}

/**
 * API cấp hệ thống. Không có form tạo workspace: workspace = repo mà SSH key của hệ thống vào được,
 * được Lead bật lên. Mỗi người chỉ thấy workspace của repo mình là collaborator.
 */
export interface WorkspaceRegistry {
  getConnection(): Promise<GitConnection | undefined>
  generateKey(): Promise<GeneratedKey>
  /** Lưu kết nối, lấy danh sách repo qua API rồi kiểm tra từng repo bằng SSH. */
  connect(input: ConnectInput): Promise<GitConnection>
  /** Đồng bộ lại danh sách repo và quyền SSH. */
  syncRepos(): Promise<RepoEntry[]>
  /** Repo người này có quyền (collaborator), kèm trạng thái SSH và workspace. */
  listRepos(login: string): Promise<RepoEntry[]>
  /** Workspace người này thấy được (repo đã bật + là collaborator). */
  listWorkspaces(login: string): Promise<Workspace[]>
  getWorkspace(id: string): Promise<Workspace | undefined>
  /** Chỉ PM được bật repo thành workspace; PM đó là người tạo (createdBy). */
  enableRepo(input: EnableRepoInput, actor: string): Promise<Workspace>
  /** Đổi role thành viên. Chỉ người tạo workspace (PM) được sửa. */
  updateMembers(id: string, members: Member[], actor: string): Promise<Workspace>
  disableWorkspace(id: string): Promise<void>
  /** Mọi người có trong các repo (để chọn người đăng nhập thử ở bản mock). */
  listPeople(): Promise<Member[]>
  /** API cho một workspace: mọi issue, run, preview đều thuộc repo của workspace đó. */
  open(id: string): WorkspaceApi
  reset?(): void
}

/* ---------- Interface API ---------- */

export interface WorkspaceApi {
  getProject(): Promise<ProjectConfig>
  listIssues(): Promise<Issue[]>
  getIssue(n: number): Promise<Issue | undefined>
  getWorkflow(id: string): Promise<WorkflowDef>
  getRun(n: number): Promise<RunState>
  listActiveRuns(): Promise<RunState[]>
  listProjectRuns(): Promise<ProjectRun[]>
  /** Bấm Run: dev chạy Dev Agent (Todo/In progress), tester chạy QA Runner (Need test). */
  startRun(n: number, actor: string): Promise<void>
  /** Submit: gửi nguyên nhận xét (text). Backend đọc từ khoá dòng đầu bằng parse_decision; decision là kết quả UI đã đọc, để đối chiếu. */
  decideGate(n: number, nodeId: string, decision: GateDecision, actor: string, text?: string): Promise<void>
  /** Bấm Check ở cổng duyệt: Review Assistant đọc nội dung cổng và viết nhận xét. Dòng đầu là "Approve" hoặc "Change request". */
  checkGate(n: number, nodeId: string, actor: string): Promise<string>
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
