import type { WorkflowDef } from './types'

/**
 * Bản sao phía UI của workflows/task.yaml (plan: Graph Task).
 * Khi backend có endpoint GET /api/workflows/task, mock và http đều trả cùng cấu trúc này.
 */
export const TASK_WORKFLOW: WorkflowDef = {
  id: 'task',
  name: 'Graph Task',
  nodes: [
    { id: 'qa_design', label: 'QA Designer', kind: 'agent', agent: 'qa_designer', status: 'Todo', pos: [0, 0] },
    { id: 'dev', label: 'Dev Agent', kind: 'agent', agent: 'dev', status: 'In progress', pos: [0, 1] },
    { id: 'g2_dev_accept', label: 'G2 · Dev duyệt code', kind: 'gate', gateRole: 'dev', status: 'In progress', pos: [1, 1] },
    { id: 'review_ai', label: 'Review Agent', kind: 'agent', agent: 'review', status: 'In review', pos: [2, 1] },
    { id: 'g3_peer_review', label: 'G3 · Peer review', kind: 'gate', gateRole: 'reviewer', status: 'In review', pos: [3, 1] },
    { id: 'merge', label: 'GitHub Sync · Merge', kind: 'worker', status: 'Ready for test', pos: [4, 1] },
    { id: 'qa_run', label: 'QA Runner', kind: 'agent', agent: 'qa_runner', status: 'Testing', pos: [5, 1] },
    { id: 'g4_test_signoff', label: 'G4 · Tester xác nhận', kind: 'gate', gateRole: 'tester', status: 'Testing', pos: [6, 1] },
    { id: 'end', label: 'Done', kind: 'end', status: 'Done', pos: [7, 1] },
    { id: 'log_bug', label: 'Log Bug issue', kind: 'worker', status: 'In progress', pos: [6, 2] },
  ],
  edges: [
    { from: 'qa_design', to: 'qa_run', label: 'test case' },
    { from: 'dev', to: 'g2_dev_accept' },
    { from: 'g2_dev_accept', to: 'review_ai', label: 'accept' },
    { from: 'g2_dev_accept', to: 'dev', label: 'sửa thêm' },
    { from: 'review_ai', to: 'g3_peer_review' },
    { from: 'g3_peer_review', to: 'merge', label: 'approved' },
    { from: 'g3_peer_review', to: 'dev', label: 'changes' },
    { from: 'merge', to: 'qa_run' },
    { from: 'qa_run', to: 'g4_test_signoff' },
    { from: 'g4_test_signoff', to: 'end', label: 'pass' },
    { from: 'g4_test_signoff', to: 'log_bug', label: 'bug' },
    { from: 'log_bug', to: 'dev' },
  ],
}

/** Model mặc định theo agent (plan: nhóm suy luận / nhóm thực thi). */
export const AGENT_MODELS: Record<string, string> = {
  qa_designer: 'gemini-flash (worker)',
  dev: 'claude-sonnet (worker)',
  review: 'claude-opus (reasoning)',
  qa_runner: 'gemini-flash (worker)',
}
