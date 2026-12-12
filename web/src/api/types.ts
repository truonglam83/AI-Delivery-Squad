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
  repo: string // "owner/name"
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

export interface WorkflowNode {
  id: string
  label: string
  kind: NodeKind
  /** id file agents/<agent>.yaml */
  agent?: string
  gateRole?: GateRole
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

export interface RunStep {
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
