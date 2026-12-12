import type { GateDecision } from './types'

/** Cổng duyệt bằng Check: agent viết nhận xét, người đọc rồi Submit. */
export const CHECK_GATES = ['g_solution_review', 'g2_dev_accept', 'g3_peer_review']

const APPROVE = /^\s*(approve[d]?|lgtm|duyệt|đồng ý)\b/i
const CHANGE = /^\s*(change[s]?[\s_-]*request(ed)?|request(ed)?[\s_-]*change[s]?|changes?\s+requested|đổi hướng|yêu cầu sửa|cần sửa)\b/i

/** Đọc từ khoá ở dòng đầu: Approve → đi tiếp, Change request → quay lại. */
export function parseDecision(text: string): GateDecision | undefined {
  const first = text.split('\n').find((l) => l.trim()) ?? ''
  const head = first.replace(/^[#>*\s[\]✓✗-]+/, '').replace(/^(quyết định|decision)\s*:\s*/i, '')
  if (CHANGE.test(head)) return 'reject'
  if (APPROVE.test(head)) return 'approve'
  return undefined
}

/** Phần nhận xét sau dòng quyết định (gửi kèm làm comment). */
export const decisionBody = (text: string) => {
  const lines = text.split('\n')
  const k = lines.findIndex((l) => l.trim())
  return lines.slice(k + 1).join('\n').trim()
}
