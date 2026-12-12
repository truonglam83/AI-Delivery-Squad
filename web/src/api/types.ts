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

export const STATUSES = ['Todo', 'In progress', 'In review', 'Ready for test', 'Testing', 'Done'] as const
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
  /** Tester được giao (G4). */
  tester?: string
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
  /** generated = server tạo cặp key, người dùng thêm public key làm deploy key; uploaded = người dùng dán private key */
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

export interface CreateWorkspaceInput {
  name: string
  repoUrl: string
  defaultBranch: string
  /** Một trong hai: keyId từ generateKey(), hoặc private key dán vào (chỉ gửi một lần, server mã hoá lưu, không trả lại). */
  keyId?: string
  sshPrivateKey?: string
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

/** API cấp hệ thống: danh sách workspace, tạo workspace, mở một workspace. */
export interface WorkspaceRegistry {
  listWorkspaces(): Promise<Workspace[]>
  getWorkspace(id: string): Promise<Workspace | undefined>
  generateKey(): Promise<GeneratedKey>
  /** Kiểm tra repo truy cập được bằng key (server: git ls-remote, thử push quyền ghi). */
  checkRepo(repoUrl: string, key: { keyId?: string; sshPrivateKey?: string }): Promise<RepoCheck>
  createWorkspace(input: CreateWorkspaceInput): Promise<Workspace>
  deleteWorkspace(id: string): Promise<void>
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
  /** Bấm Run: dev chạy Dev Agent (Todo/In progress), tester chạy QA Runner (Ready for test). */
  startRun(n: number, actor: string): Promise<void>
  decideGate(n: number, nodeId: string, decision: GateDecision, actor: string, comment?: string): Promise<void>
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
